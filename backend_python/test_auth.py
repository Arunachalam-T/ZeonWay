import httpx
import pytest
from fastapi.testclient import TestClient

import main

HEADERS = {"origin":"http://127.0.0.1:3001","x-zeonway":"1"}
FORM = {"email":"driver@example.test","password":"a-mock-password"}
AUTH = "/api/v1/auth/"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main,"MODE","live")
    monkeypatch.setenv("SUPABASE_URL","https://project.invalid")
    monkeypatch.setenv("SUPABASE_ANON_KEY","dummy")
    monkeypatch.setenv("FRONTEND_URL",HEADERS["origin"])
    async def post(self,url,**kwargs):
        assert url.startswith("https://project.invalid/auth/v1/")
        assert kwargs["headers"]["apikey"]=="dummy"
        if url.endswith("/signup"):
            assert kwargs["params"] == {"redirect_to": HEADERS["origin"]+"/"}
            return httpx.Response(200,json={"id":"1"})
        assert kwargs["params"] == {"grant_type":"password"}
        if kwargs["json"] != FORM:
            return httpx.Response(400,json={"error":"private provider error"})
        return httpx.Response(200,json={"user":{"id":"1","email":FORM["email"]},
            "access_token":"private-token","refresh_token":"private-refresh","expires_in":3600})
    monkeypatch.setattr(httpx.AsyncClient,"post",post)
    with TestClient(main.app) as browser:
        yield browser


def test_protected_routes(client):
    for url in ("vehicles","vehicles/grouped","vehicles/"+main.EV["id"],"stations/nearby",
                "stations/search","places","map"):
        assert client.get("/api/v1/"+url).status_code == 401
    assert client.post("/api/v1/trips/plan",json={}).status_code == 401
    assert client.get(AUTH+"session").status_code == 401


def test_session_cycle(client):
    signup = client.post(AUTH+"signup",json=FORM,headers=HEADERS)
    assert signup.status_code==200 and not signup.cookies
    r=client.post(AUTH+"login",json=FORM,headers=HEADERS)
    assert r.status_code==200 and "private" not in r.text
    assert "HttpOnly" in r.headers["set-cookie"] and "SameSite=strict" in r.headers["set-cookie"]
    assert client.get(AUTH+"session").json()["email"] == FORM["email"]
    assert client.post("/api/v1/trips/plan",json={},headers=HEADERS).status_code==400
    assert client.post("/api/v1/trips/plan",json={}).status_code==403
    old=client.cookies.get("zeon_local")
    assert client.post(AUTH+"logout",headers=HEADERS).status_code==200
    client.cookies.set("zeon_local",old)
    assert client.get(AUTH+"session").status_code==401


def test_failures(client):
    assert client.post(AUTH+"login",json=FORM).status_code==403
    assert client.post(AUTH+"signup",json=FORM,headers={**HEADERS,"origin":"https://other.test"}).status_code==403
    assert client.post(AUTH+"signup",json=dict(FORM,password="short"),headers=HEADERS).status_code==400
    for i in range(8):
        r=client.post(AUTH+"login",json=dict(FORM,password="wrong"),headers=HEADERS)
        assert r.status_code==(401 if i<7 else 429)
        assert "private" not in r.text and not r.cookies


def test_expiration(client):
    client.post(AUTH+"login",json=FORM,headers=HEADERS)
    main.app.state.accounts.sessions[client.cookies.get("zeon_local")].expires=0
    assert client.get("/api/v1/vehicles").status_code==401


def test_saved_trip_scope(client, monkeypatch, tmp_path):
    import bookmarks
    monkeypatch.setattr(bookmarks,"DB",tmp_path/"trips.sqlite3")
    path="/api/v1/saved-trips"
    body=dict(origin=dict(name="Guntur",point=[16.3,80.4]),destination=dict(name="Coimbatore",pin="ABC123"),
              vehicle=main.EV["id"],soc=100,reserve=15)
    assert client.get(path).status_code==401
    client.post(AUTH+"login",json=FORM,headers=HEADERS)
    assert client.post(path,json=body).status_code==403
    assert client.post(path,json=dict(body,owner="other"),headers=HEADERS).status_code==400
    key=client.post(path,json=body,headers=HEADERS).json()["id"]
    assert client.post(path,json=body,headers=HEADERS).json()["id"]==key
    session=main.app.state.accounts.sessions[client.cookies.get("zeon_local")]
    session.user_id="2"
    assert client.get(path).json()==[]
    remove=f"{path}/{key}/remove"
    assert client.post(remove,headers=HEADERS).status_code==404
    session.user_id="1"
    trip,=client.get(path).json()
    assert all(trip[k]==v for k,v in body.items())
    assert client.post(remove,headers=HEADERS).status_code==200
    assert client.get(path).json()==[]


def test_profile_and_recovery(client, monkeypatch):
    import account_flows
    async def fake(method,path,body=None,token=None,params=None):
        if path=="recover":
            assert params["redirect_to"]==HEADERS["origin"]+"/"
            assert body["code_challenge_method"]=="s256"
            return {}
        if path=="token":
            assert params=={"grant_type":"pkce"} and body["code_verifier"]
            return {"access_token":"reset-token","user":{"id":"1"}}
        assert path=="user" and method=="PUT"
        if "password" in body:
            assert token=="reset-token"
        else:
            assert token=="private-token" and body["data"]["display_name"]=="Driver"
        return {"id":"1"}
    monkeypatch.setattr(account_flows,"provider",fake)
    client.post(AUTH+"login",json=FORM,headers=HEADERS)
    assert client.post(AUTH+"profile",json={"name":"Driver"},headers=HEADERS).status_code==200
    assert client.get(AUTH+"session").json()["name"]=="Driver"
    assert client.post(AUTH+"recover",json={"email":FORM["email"]},headers=HEADERS).is_success
    assert client.get(AUTH+"flow").json()["kind"]=="recover"
    assert client.post(AUTH+"google/finish",json={"code":"mockcode"},headers=HEADERS).status_code==400
    reset=dict(code="mockcode",password="a-new-test-password")
    assert client.post(AUTH+"reset",json=dict(reset,password="bad"),headers=HEADERS).status_code==400
    assert client.post(AUTH+"reset",json=reset,headers=HEADERS).is_success
    assert client.get(AUTH+"session").status_code==401
    assert client.post(AUTH+"reset",json=reset,headers=HEADERS).status_code==400


def test_resend_confirmation(client, monkeypatch):
    import account_flows
    async def fake(method, path, body=None, token=None, params=None):
        assert (method, path) == ("POST", "resend")
        assert body == {"type": "signup", "email": FORM["email"]}
        assert params == {"redirect_to": HEADERS["origin"]+"/"}
        return {}
    monkeypatch.setattr(account_flows, "provider", fake)
    assert client.post(AUTH+"resend", json={"email": FORM["email"]}, headers=HEADERS).is_success
    assert client.post(AUTH+"resend", json={"email": FORM["email"]}).status_code == 403


@pytest.mark.parametrize("enabled",[True,False])
def test_google(client,monkeypatch,enabled):
    import account_flows
    async def fake(method,path,body=None,token=None,params=None):
        if path=="settings":
            return {"external":{"google":enabled}}
        assert path=="token" and body["code_verifier"]
        return {"user":{"id":"2","email":FORM["email"]},"expires_in":600,"access_token":"hidden"}
    monkeypatch.setattr(account_flows,"provider",fake)
    res=client.post(AUTH+"google",headers=HEADERS)
    if not enabled:
        assert res.status_code==503
        return
    assert "provider=google" in res.json()["url"]
    result=client.post(AUTH+"google/finish",headers=HEADERS,json={"code":"mockcode"})
    assert result.is_success and "hidden" not in result.text
    assert client.get(AUTH+"session").is_success
