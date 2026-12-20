import os
import secrets
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException, Request
from pydantic import SecretStr

from auth import Session
from shared_sessions import DatabaseAccounts


pytestmark = pytest.mark.skipif(not os.getenv("ZEON_TEST_DB_URL"), reason="requires a disposable PostgreSQL database")


@pytest.fixture
def stores(monkeypatch):
    monkeypatch.setenv("FRONTEND_URL", "https://example.test")
    key = Fernet.generate_key().decode()
    dsn = os.environ["ZEON_TEST_DB_URL"]
    return DatabaseAccounts(dsn, key), DatabaseAccounts(dsn, key)


def request_with_sid(store, sid):
    return Request({"type": "http", "headers": [(b"cookie", f"{store.cookie}={sid}".encode())]})


def test_sessions_survive_instances_and_support_revocation(stores):
    first, second = stores
    first.healthcheck()
    user = "00000000-0000-0000-0000-000000000001"
    sid = secrets.token_urlsafe(32)
    token = "provider-access-token"
    first.save_session(sid, Session("demo@example.test", time.monotonic()+600, user, SecretStr(token), "Driver"))
    _, session = second.current(request_with_sid(second, sid))
    assert session.user_id == user and session.token.get_secret_value() == token
    with first.connection() as db:
        stored_sid, stored_token = db.execute("SELECT sid,token FROM zeon_private.sessions WHERE sid=%s", (first.digest(sid),)).fetchone()
    assert stored_sid != sid and stored_token != token
    second.rename_session(sid, "Updated")
    assert first.current(request_with_sid(first, sid))[1].name == "Updated"
    second.delete_session(sid)
    with pytest.raises(HTTPException) as exc:
        first.current(request_with_sid(first, sid))
    assert exc.value.status_code == 401

    first.save_session(sid, session)
    second.revoke_user(user)
    with pytest.raises(HTTPException):
        first.current(request_with_sid(first, sid))


def test_shared_rate_limit_is_atomic(stores):
    key = ("auth", secrets.token_urlsafe(16))

    def attempt(index):
        try:
            stores[index % 2].throttle(key, 3)
            return 200
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(attempt, range(8)))
    assert outcomes.count(200) == 3
    assert outcomes.count(429) == 5


def test_vercel_entrypoint_uses_bundled_catalog_and_shared_store(stores):
    first, _ = stores
    env = {**os.environ, "FRONTEND_URL": "https://example.test", "VERCEL": "0",
           "ZEONWAY_MODE": "live", "ZEONWAY_REVISION": "test-revision", "SUPABASE_URL": "https://project.invalid",
           "SUPABASE_ANON_KEY": "dummy", "MAPPLS_CLIENT_ID": "dummy", "MAPPLS_CLIENT_SECRET": "dummy",
           "MAPPLS_REST_KEY": "dummy", "ZEON_SESSION_DB_URL": first.dsn,
           "ZEON_SESSION_KEY": Fernet.generate_key().decode()}
    subprocess.run([sys.executable, "-c", """
from fastapi.testclient import TestClient
from vercel_app import app
from shared_sessions import DatabaseAccounts
with TestClient(app) as client:
    assert isinstance(app.state.accounts, DatabaseAccounts)
    assert client.get('/ready').json()['stations'] > 0
    assert client.get('/ready').json()['revision'] == 'test-revision'
    assert client.get('/api/v1/saved-trips').status_code == 401
"""], env=env, check=True)
