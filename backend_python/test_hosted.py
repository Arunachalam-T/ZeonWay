import importlib.util
import io
import urllib.error
from pathlib import Path

import httpx
import pytest

import hosted
from test_auth import AUTH, FORM, HEADERS, client


def test_config():
    cfg=dict(RENDER_EXTERNAL_URL="https://sample.onrender.com",ZEONWAY_MODE="live",
             MAPPLS_REST_KEY="private",MAPPLS_CLIENT_ID="id",MAPPLS_CLIENT_SECRET="secret",
             SUPABASE_ANON_KEY="anon",SUPABASE_URL="https://test.invalid")
    for bad in (dict(ZEONWAY_MODE="offline"),dict(FRONTEND_URL="http://test.invalid"),
                dict(MAPPLS_REST_KEY=""),dict(NEXT_PUBLIC_MAPPLS_WEB_ACCESS_TOKEN="private")):
        with pytest.raises(RuntimeError):
            hosted.configure({**cfg,**bad})
    hosted.configure(cfg)
    assert cfg["FRONTEND_URL"]==cfg["RENDER_EXTERNAL_URL"] and cfg["ZEON_TRIP_STORE"]=="supabase"


def test_cloud_saved_routes(client,monkeypatch):
    monkeypatch.setenv("ZEON_TRIP_STORE","supabase")
    path="/api/v1/saved-trips"
    key="00000000-0000-4000-8000-000000000001"
    body=dict(vehicle=key,origin=dict(name="Origin",point=[11,78]),
              destination=dict(name="End",pin="ABC123"),soc=100,reserve=15)
    rows=[]
    def fake(method,url,params,json,headers,timeout):
        assert url=="https://project.invalid/rest/v1/zeon_saved_routes"
        assert headers["Authorization"]=="Bearer private-token"
        assert headers["apikey"]=="dummy"
        if method=="POST":
            assert json=={"slot":1,"payload":body}
            rows.append(dict(id=key,created="today",**json))
        if method=="DELETE":
            assert params["id"]=="eq."+key
            return httpx.Response(200,json=[rows.pop()] if rows else [])
        return httpx.Response(200,json=rows)
    monkeypatch.setattr(httpx,"request",fake)
    assert client.get(path).status_code==401
    client.post(AUTH+"login",json=FORM,headers=HEADERS)
    for _ in range(2):
        assert client.post(path,json=body,headers=HEADERS).json()=={"id":key}
    assert client.get(path).json()==[dict(id=key,created="today",**body)]
    assert client.post(f"{path}/{key}/remove",headers=HEADERS).status_code==200
    assert client.post(f"{path}/{key}/remove",headers=HEADERS).status_code==404
    monkeypatch.setattr(httpx,"request",lambda *a,**k:httpx.Response(403,json={}))
    assert client.get(path).status_code==503


def test_release(monkeypatch):
    spec=importlib.util.spec_from_file_location("release",Path(__file__).resolve().parents[1]/"deploy/release.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    hook="https://api.render.com/deploy/srv-test?key=dummy"
    origin="https://test.onrender.com"
    sha="a"*40
    digest="b"*64
    image=f"docker.io/demo/zeonway@sha256:{digest}"
    calls=[]
    def fake(url,**kwargs):
        calls.append(url)
        if url.endswith("/saved-trips"):
            raise urllib.error.HTTPError(url,401,"Unauthorized",{},None)
        revision="old" if len(calls)<3 else sha
        r=io.BytesIO(('{"revision":"'+revision+'","status":"ok","mode":"live","stations":1}').encode())
        r.status=200
        r.headers={"X-Frame-Options":"DENY"}
        return r
    monkeypatch.setattr(module.urllib.request,"urlopen",fake)
    monkeypatch.setattr(module.time,"sleep",lambda _:None)
    module.release(hook,origin,sha,image)
    assert calls==[hook+f"&imgURL=docker.io%2Fdemo%2Fzeonway%40sha256%3A{digest}",origin+"/ready",origin+"/ready",origin+"/login",origin+"/api/v1/saved-trips"]
    with pytest.raises(SystemExit):
        module.release(hook,"http://test.invalid",sha,image)
    with pytest.raises(SystemExit):
        module.release(hook,origin,sha,"docker.io/demo/zeonway:latest")
