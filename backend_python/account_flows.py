"""Supabase password recovery, Google code exchange and display names."""
import base64
import hashlib
import secrets
import time
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from starlette.concurrency import run_in_threadpool

from auth import client_key, create_session
from providers import setting

router = APIRouter(prefix="/api/v1/auth", tags=["account"])


class Email(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Callback(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=8, max_length=512)


class Reset(Callback):
    password: SecretStr


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=60)


def auth_url():
    root = setting("SUPABASE_URL").rstrip("/")
    if not root.startswith("https://"):
        raise HTTPException(503,"Account service requires HTTPS.")
    return root + "/auth/v1/"


async def provider(method, path, body=None, token=None, params=None):
    headers = {"apikey":setting("SUPABASE_ANON_KEY")}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.request(method, auth_url()+path, json=body, headers=headers, params=params)
        if res.status_code == 429:
            raise HTTPException(429,"Please wait before trying again.")
        if res.status_code >= 500:
            raise HTTPException(503,"Account service unavailable. Please retry.")
        if not res.is_success:
            raise HTTPException(400,"Account request failed. Check your details or request a new link.")
        data = res.json() if res.content else {}
        if isinstance(data,dict):
            return data
    except (ValueError,httpx.HTTPError):
        pass
    raise HTTPException(502,"Unable to reach the account service.")


async def guard(request):
    accounts = request.app.state.accounts
    accounts.check_write(request)
    if accounts.offline:
        raise HTTPException(503,"Offline demo")
    await run_in_threadpool(accounts.throttle,("auth",client_key(request)),8)
    return accounts


@router.get("/providers")
async def enabled(request:Request):
    accounts = request.app.state.accounts
    if accounts.offline:
        return {"google":False}
    if time.monotonic() >= accounts.settings_until:
        settings = await provider("GET","settings")
        accounts.google_enabled = (settings.get("external") or {}).get("google") is True
        accounts.settings_until = time.monotonic()+300
    return {"google":accounts.google_enabled}


async def begin(request, response, kind):
    accounts = await guard(request)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    response.set_cookie(accounts.cookie+"_flow", kind+"."+verifier, max_age=3600,
                        httponly=True, secure=accounts.secure, samesite="strict",path="/")
    return {"code_challenge":challenge, "code_challenge_method":"s256"}


@router.post("/recover")
async def recover(request:Request,response:Response,form:Email):
    challenge = await begin(request,response,"recover")
    await provider("POST","recover",{"email":form.email,**challenge},
                   params={"redirect_to":request.headers["origin"]+"/"})
    return {"message":"If this email has an account, open the latest reset link in this browser."}


@router.post("/resend")
async def resend(request: Request, form: Email):
    await guard(request)
    try:
        await provider("POST", "resend", {"type": "signup", "email": form.email},
                       params={"redirect_to": request.headers["origin"]+"/"})
    except HTTPException as exc:
        if exc.status_code != 400:
            raise
    return {"message": "If the account is awaiting confirmation, check your inbox for the latest link."}


@router.post("/google")
async def google(request:Request,response:Response):
    params = await begin(request,response,"google")
    if not (await enabled(request))["google"]:
        raise HTTPException(503,"Google sign-in is disabled in Supabase.")
    params.update(provider="google",redirect_to=request.headers["origin"]+"/")
    return {"url":auth_url()+"authorize?"+urlencode(params)}


@router.get("/flow")
async def flow(request:Request):
    value = request.cookies.get(request.app.state.accounts.cookie+"_flow","")
    return {"kind":value.partition(".")[0]}


async def redeem(request, response, kind, code):
    accounts = await guard(request)
    cookie = accounts.cookie+"_flow"
    mode,_,verifier = request.cookies.get(cookie,"").partition(".")
    if mode!=kind or not verifier:
        raise HTTPException(400,"Open the most recent link in the browser where you requested it.")
    data = await provider("POST","token",{"auth_code":code,"code_verifier":verifier},
                          params={"grant_type":"pkce"})
    response.delete_cookie(cookie,secure=accounts.secure,httponly=True,samesite="strict",path="/")
    return data


@router.post("/google/finish")
async def finish_google(request:Request,response:Response,form:Callback):
    data = await redeem(request,response,"google",form.code)
    return await create_session(request,response,data)


@router.post("/reset")
async def reset(request:Request,response:Response,form:Reset):
    password = form.password.get_secret_value()
    if not 12 <= len(password) <= 128:
        raise HTTPException(400,"Use 12 to 128 characters.")
    data = await redeem(request,response,"recover",form.code)
    uid = (data.get("user") or {}).get("id")
    if not uid or not data.get("access_token"):
        raise HTTPException(400,"Invalid password reset link.")
    await provider("PUT","user",{"password":password},token=data["access_token"])
    accounts = request.app.state.accounts
    await run_in_threadpool(accounts.revoke_user, str(uid))
    return {"message":"Password changed. Sign in with your new password."}


@router.post("/profile")
async def profile(request:Request,form:Profile):
    accounts = await guard(request)
    sid, user = await run_in_threadpool(accounts.current, request)
    result = await provider("PUT","user",{"data":{"display_name":form.name}},
                            token=user.token.get_secret_value())
    if str(result.get("id")) != user.user_id:
        raise HTTPException(502,"Could not verify profile update.")
    await run_in_threadpool(accounts.rename_session, sid, form.name)
    return {"name":form.name}
