"""Shared, revocable sessions and rate limits for serverless deployments."""

import hashlib
import os
import time
from contextlib import contextmanager

import psycopg
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from pydantic import SecretStr
from psycopg.conninfo import conninfo_to_dict

from auth import Accounts, Session


class DatabaseAccounts(Accounts):
    def __init__(self, dsn, encryption_key):
        super().__init__()
        if os.getenv("VERCEL") == "1" and conninfo_to_dict(dsn).get("sslmode") not in ("require", "verify-ca", "verify-full"):
            raise RuntimeError("Use a TLS-protected session database connection")
        self.dsn = dsn
        self.cipher = Fernet(encryption_key.encode())

    @contextmanager
    def connection(self):
        try:
            with psycopg.connect(self.dsn, connect_timeout=5, prepare_threshold=None) as db:
                db.execute("SET LOCAL statement_timeout = '8s'")
                yield db
        except psycopg.Error:
            raise HTTPException(503, "Account storage is temporarily unavailable.") from None

    @staticmethod
    def digest(value):
        return hashlib.sha256(value.encode()).hexdigest()

    def current(self, request):
        sid = request.cookies.get(self.cookie, "")
        if not sid or len(sid) > 128:
            raise HTTPException(401, "Please sign in again.")
        cached = getattr(request.state, "zeon_session", None)
        if cached and cached[0] == sid:
            return cached
        with self.connection() as db:
            row = db.execute("""SELECT email,user_id,token,name,
                extract(epoch FROM (expires_at - now())) FROM zeon_private.sessions
                WHERE sid = %s AND expires_at > now()""", (self.digest(sid),)).fetchone()
        if row is None:
            raise HTTPException(401, "Please sign in again.")
        email, user_id, encrypted_token, name, ttl = row
        try:
            token = self.cipher.decrypt(encrypted_token.encode()).decode()
        except (InvalidToken, UnicodeError):
            raise HTTPException(401, "Please sign in again.") from None
        result = sid, Session(email, time.monotonic()+float(ttl), str(user_id), SecretStr(token), name)
        request.state.zeon_session = result
        return result

    def save_session(self, sid, session):
        ttl = max(1, int(session.expires-time.monotonic()))
        token = self.cipher.encrypt(session.token.get_secret_value().encode()).decode()
        with self.connection() as db:
            db.execute("DELETE FROM zeon_private.sessions WHERE expires_at <= now()")
            db.execute("""INSERT INTO zeon_private.sessions (sid,user_id,email,token,name,expires_at)
                VALUES (%s,%s,%s,%s,%s,now() + %s * interval '1 second')""",
                (self.digest(sid), session.user_id, session.email, token, session.name, ttl))

    def delete_session(self, sid):
        if sid:
            with self.connection() as db:
                db.execute("DELETE FROM zeon_private.sessions WHERE sid = %s", (self.digest(sid),))

    def revoke_user(self, user_id):
        with self.connection() as db:
            db.execute("DELETE FROM zeon_private.sessions WHERE user_id = %s", (user_id,))

    def rename_session(self, sid, name):
        with self.connection() as db:
            db.execute("UPDATE zeon_private.sessions SET name = %s WHERE sid = %s AND expires_at > now()",
                       (name, self.digest(sid)))

    def throttle(self, key, limit):
        bucket = self.digest(":".join(key))
        with self.connection() as db:
            db.execute("DELETE FROM zeon_private.rate_limits WHERE expires_at <= now()")
            row = db.execute("""INSERT INTO zeon_private.rate_limits (bucket,count,expires_at)
                VALUES (%s,1,now() + interval '60 seconds')
                ON CONFLICT (bucket) DO UPDATE SET
                    count = CASE WHEN zeon_private.rate_limits.expires_at <= now() THEN 1
                                 ELSE zeon_private.rate_limits.count+1 END,
                    expires_at = CASE WHEN zeon_private.rate_limits.expires_at <= now()
                                      THEN now() + interval '60 seconds' ELSE zeon_private.rate_limits.expires_at END
                WHERE zeon_private.rate_limits.expires_at <= now() OR zeon_private.rate_limits.count < %s
                RETURNING count""", (bucket, limit)).fetchone()
        if row is None:
            raise HTTPException(429, "Too many requests. Try again in a minute.")

    def healthcheck(self):
        with self.connection() as db:
            db.execute("SELECT sid FROM zeon_private.sessions LIMIT 0")
            db.execute("SELECT bucket FROM zeon_private.rate_limits LIMIT 0")


def account_store(offline):
    if offline:
        return Accounts(offline=True)
    dsn = os.getenv("ZEON_SESSION_DB_URL")
    key = os.getenv("ZEON_SESSION_KEY")
    if dsn and key:
        return DatabaseAccounts(dsn, key)
    if os.getenv("VERCEL") == "1" or dsn or key:
        raise RuntimeError("Configure the shared ZeonWay session database and encryption key")
    return Accounts()
