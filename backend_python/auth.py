"""Supabase email authentication and short-lived, opaque browser sessions."""
import os
import ipaddress
import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from starlette.concurrency import run_in_threadpool

from providers import setting

router = APIRouter(prefix="/api/v1/auth", tags=["account"])


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: SecretStr

    @field_validator("password")
    @classmethod
    def length(cls, value):
        if not 1 <= len(value.get_secret_value()) <= 128:
            raise ValueError("Invalid password length")
        return value


@dataclass
class Session:
    email: str
    expires: float
    user_id: str
    token: SecretStr
    name: str


class Accounts:
    def __init__(self, offline=False):
        self.offline = offline
        origin = os.getenv("FRONTEND_URL") or "http://127.0.0.1:3001"
        parsed = urlsplit(origin)
        self.secure = parsed.scheme == "https"
        if not self.secure and (parsed.scheme != "http" or parsed.hostname not in ("localhost", "127.0.0.1")):
            raise RuntimeError("Use an HTTPS frontend origin outside local development")
        self.origins = [origin] if self.secure else list(dict.fromkeys(
            [origin, "http://localhost:3001", "http://127.0.0.1:3001"]))
        self.cookie = "__Host-zeon" if self.secure else "zeon_local"
        self.sessions: OrderedDict[str, Session] = OrderedDict()
        self.buckets = OrderedDict()
        self.google_enabled = False
        self.settings_until = 0

    def throttle(self, key, limit):
        now = time.monotonic()
        start, count = self.buckets.get(key, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        if count >= limit:
            raise HTTPException(429, "Too many requests. Try again in a minute.")
        self.buckets[key] = (start, count+1)
        if len(self.buckets) > 4096:
            self.buckets.popitem(last=False)

    def current(self, request):
        sid = request.cookies.get(self.cookie, "")
        session = self.sessions.get(sid)
        if not session or session.expires <= time.monotonic():
            self.sessions.pop(sid, None)
            raise HTTPException(401, "Please sign in again.")
        return sid, session

    def check_write(self, request):
        if request.headers.get("origin") not in self.origins or request.headers.get("x-zeonway") != "1":
            raise HTTPException(403, "Open the planner from its configured website.")

    def save_session(self, sid, session):
        self.sessions[sid] = session
        if len(self.sessions)>2048:
            self.sessions.popitem(last=False)

    def delete_session(self, sid):
        self.sessions.pop(sid, None)

    def revoke_user(self, user_id):
        for sid, session in list(self.sessions.items()):
            if session.user_id == user_id:
                self.delete_session(sid)

    def rename_session(self, sid, name):
        if sid in self.sessions:
            self.sessions[sid].name = name

    def healthcheck(self):
        return None


def client_key(request):
    if os.getenv("VERCEL") == "1":
        try:
            return str(ipaddress.ip_address(request.headers.get("x-vercel-forwarded-for", "")))
        except ValueError:
            pass
    return request.client.host if request.client else "unknown"


async def require_session(request: Request):
    accounts = request.app.state.accounts
    if accounts.offline:
        return
    sid, _ = await run_in_threadpool(accounts.current, request)
    if request.method == "POST":
        accounts.check_write(request)
    await run_in_threadpool(accounts.throttle, ("planner",sid), 60)


async def exchange(request: Request, form: Credentials, signup: bool):
    accounts = request.app.state.accounts
    accounts.check_write(request)
    if accounts.offline:
        raise HTTPException(503,"Accounts are unavailable in the offline demo.")
    await run_in_threadpool(accounts.throttle, ("auth", client_key(request)), 8)
    password = form.password.get_secret_value()
    if signup and len(password) < 12:
        raise HTTPException(400,"Use at least 12 characters for your password.")
    base = setting("SUPABASE_URL").rstrip("/")
    if not base.startswith("https://"):
        raise HTTPException(503, "Authentication requires HTTPS.")
    url = base + "/auth/v1/" + ("signup" if signup else "token")
    params = {"redirect_to":request.headers["origin"]+"/"} if signup else {"grant_type":"password"}
    try:
        # Isolate provider cookies and never automatically repeat a credential submission.
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.post(url, params=params, headers={"apikey":setting("SUPABASE_ANON_KEY")},
                                    json={"email":form.email,"password":password})
    except httpx.HTTPError:
        raise HTTPException(503, "Account service unavailable. Please retry.")
    if res.status_code == 429:
        raise HTTPException(429, "Please wait before trying again.")
    if res.status_code >= 500:
        raise HTTPException(503, "Account service unavailable. Please retry.")
    if not res.is_success:
        if signup:
            raise HTTPException(400, "Could not register. Check your email and password or sign in.")
        raise HTTPException(401, "Check your email and password and confirm your email first.")
    try:
        data = res.json()
    except ValueError:
        raise HTTPException(502, "Invalid account response.")
    if not isinstance(data, dict):
        raise HTTPException(502, "Invalid account response.")
    return data


@router.post("/signup")
async def signup(request: Request, form: Credentials):
    await exchange(request, form, True)
    return {"message":"If a confirmation is required, check your inbox. If you already have an account, sign in or reset your password."}


@router.post("/login")
async def login(request: Request, response: Response, form: Credentials):
    data = await exchange(request, form, False)
    return await create_session(request, response, data)


async def create_session(request, response, data):
    user = data.get("user")
    ttl = data.get("expires_in")
    if (not isinstance(user, dict) or not user.get("id") or not user.get("email")
            or not data.get("access_token") or not isinstance(ttl, int) or ttl < 1):
        raise HTTPException(502, "Invalid account response.")
    accounts = request.app.state.accounts
    ttl = min(3600, ttl)
    sid = secrets.token_urlsafe(32)
    await run_in_threadpool(accounts.delete_session, request.cookies.get(accounts.cookie))
    metadata = user.get("user_metadata") or {}
    name = metadata.get("display_name") or metadata.get("full_name")
    await run_in_threadpool(accounts.save_session, sid, Session(user["email"],time.monotonic()+ttl, str(user["id"]),
                                    SecretStr(data["access_token"]), name[:60] if isinstance(name,str) else ""))
    response.set_cookie(accounts.cookie,sid,max_age=ttl,httponly=True,secure=accounts.secure,
                        samesite="strict",path="/")
    return {"email":user["email"], "expiresIn":ttl}


@router.get("/session")
async def session(request: Request):
    _, current = await run_in_threadpool(request.app.state.accounts.current, request)
    return {"email":current.email, "name":current.name, "expiresIn":max(1,int(current.expires-time.monotonic()))}


@router.post("/logout")
async def logout(request: Request, response: Response):
    accounts = request.app.state.accounts
    accounts.check_write(request)
    await run_in_threadpool(accounts.delete_session, request.cookies.get(accounts.cookie))
    response.delete_cookie(accounts.cookie,path="/",secure=accounts.secure,httponly=True,samesite="strict")
    return {"signedOut":True}
