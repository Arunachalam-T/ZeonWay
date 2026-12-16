import random
from functools import lru_cache

import httpx
import pytest
from fastapi.testclient import TestClient

import main
from solver import Site, solve


def run(distance, sites=(), initial=80, baseline=False):
    return solve(distance, distance, 100, 100, 100, "A", initial, 10, list(sites), baseline)


def test_limits():
    assert run(0)["destinationSocPct"] == 80
    assert run(70)["destinationSocPct"] == 10
    assert run(71)["status"] == run(0, initial=9)["status"] == "infeasible"
    for bad in [Site("x", 50, 90, "B"), Site("x", 50, 0, "A"), Site("x", 50, 50, "")]:
        assert run(100, [bad])["status"] == "infeasible"
    with pytest.raises(ValueError):
        run(-1)
    assert run(100, [bad]*101)["status"] == "search_limit"


def test_partial_and_faster():
    slow = Site("a", 60, 20, "A")
    fast = Site("b", 90, 120, "A")
    assert run(80, [slow])["totalMinutes"] < run(80, [slow], baseline=True)["totalMinutes"]
    plan = run(160, [slow, fast, fast])
    assert [s["energyToChargeKwh"] for s in plan["stops"]] == [20, 70]
    assert plan["chargingMinutes"] == 102
    assert run(160, [fast, slow]) == plan
    assert run(90, [slow, Site("b",60,20,"A")])["stops"][0]["stationId"] == "a"


def test_exhaustive():
    rng = random.Random(42)
    for _ in range(100):
        positions = sorted(rng.sample(range(1, 23), 5))
        powers = [rng.choice([20, 50, 100]) for _ in positions]
        sites = [Site(str(k), k*10, p, "A") for k,p in zip(positions,powers)]

        @lru_cache(None)
        def reference(i, fuel):
            if fuel < 0:
                return float("inf")
            if i == len(positions):
                return 0
            gap = (positions+[23])[i+1]-positions[i]
            return min(600*buy/powers[i]+reference(i+1, fuel+buy-gap) for buy in range(10-fuel))

        optimum = reference(0, 7-positions[0])
        result = run(230, sites)
        if optimum == float("inf"):
            assert result["status"] == "infeasible"
        else:
            assert result["chargingMinutes"] == pytest.approx(optimum)
            assert result["totalMinutes"] == pytest.approx(230+optimum)
            assert result["destinationSocPct"] >= 10
            for s in result["stops"]:
                assert 10 <= s["arrivalSocPct"] < s["targetSocPct"] <= 100


body = dict(evModelId=main.EV["id"], initialSocPct=80, reserveSocPct=15,
            originLat=13.08, originLng=80.27, destinationLat=12.97,
            destinationLng=77.59, optimizationMode="speed")


def test_offline(monkeypatch):
    monkeypatch.setattr(main, "MODE", "offline")
    with TestClient(main.app) as c:
        assert c.get("/health").json()["mode"] == "offline"
        assert c.get("/api/v1/vehicles/grouped").json()["Synthetic"][0] == main.EV
        assert c.get("/api/v1/vehicles/"+str(main.UUID(int=0))).status_code == 404
        url = "/api/v1/trips/plan"
        r = c.post(url, json=body)
        assert r.status_code == 201 and len(r.json()["stops"]) >= 2
        assert c.post(url, json=dict(body,distanceKm=10)).json()["stops"] == []
        assert c.post(url, json=dict(body,distanceKm=0)).status_code == 400
        same = dict(body, destinationLat=body["originLat"], destinationLng=body["originLng"])
        assert c.post(url, json=same).json()["totalMinutes"] == 0
        assert c.post(url, json=dict(body,distanceKm=10000)).json()["status"] == "search_limit"
        for invalid in [dict(originLat=91),dict(initialSocPct=-1),dict(foo=True),dict(distanceKm=-1)]:
            assert c.post(url,json={**body,**invalid}).status_code == 400
        assert c.post(url, json={}).status_code == 400
        assert c.post(url, content="x"*9000).status_code == 413
        assert c.get("/health",headers={"Origin":"https://invalid.test"}).headers.get("access-control-allow-origin") is None
        preflight = c.options(url, headers={"Origin":"http://127.0.0.1:3001",
                                            "Access-Control-Request-Method":"POST",
                                            "Access-Control-Request-Headers":"content-type"})
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-credentials"] == "true"


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setattr(main,"MODE","live")
    monkeypatch.setattr(main, "CATALOG", main.Path(__file__).with_name("no-local-catalog.json"))
    for key in ["SUPABASE_ANON_KEY","MAPPLS_CLIENT_ID","MAPPLS_CLIENT_SECRET","MAPPLS_REST_KEY"]:
        monkeypatch.setenv(key,"dummy")
    monkeypatch.setenv("SUPABASE_URL","https://test.invalid")
    monkeypatch.setitem(main.app.dependency_overrides, main.require_session, lambda: None)
    with TestClient(main.app) as client:
        yield client


def test_parity(live):
    calls = []
    def mock(r):
        calls.append(r.url.path)
        if r.url.host == "test.invalid":
            assert r.headers["apikey"] == "dummy" and "Authorization" not in r.headers
            if "ev_models" in r.url.path:
                if "id" not in r.url.params:
                    assert r.url.params["is_active"] == "eq.true"
                data = [main.EV]
            else:
                data = [dict(id="1", name="Test", latitude=13.04, longitude=79.2,
                             station_connectors=[dict(connector_type="CCS2",charging_type="DC",power_kw=50)])]
        elif "oauth" in r.url.path:
            data = dict(access_token="token", expires_in=3600)
        elif "route_adv" in r.url.path:
            assert "80.27,13.08;77.59,12.97" in r.url.path
            data = dict(routes=[dict(distance=250000,duration=14400)])
        else:
            assert r.headers["Authorization"] == "Bearer token"
            data = {"suggestedLocations":[]}
        return httpx.Response(200,json=data)

    main.app.state.providers = main.Providers(httpx.AsyncClient(transport=httpx.MockTransport(mock)))
    assert live.get("/api/v1/vehicles?active=true").json() == [main.EV]
    assert live.get("/api/v1/vehicles/grouped").json() == {"Synthetic":[main.EV]}
    assert live.get("/api/v1/vehicles/"+main.EV["id"]).json() == main.EV
    assert live.get("/api/v1/stations/nearby?lat=13&lng=79").json() == []
    station = live.get("/api/v1/stations/nearby?lat=13&lng=79&radius=25").json()[0]
    assert station["name"] == "Test" and 21 < station["distanceKm"] < 23
    for _ in range(2):
        assert live.get("/api/v1/stations/search?lat=13&lng=79").json() == {"suggestedLocations":[]}
    assert sum("oauth" in p for p in calls) == 1
    plan = live.post("/api/v1/trips/plan",json=body).json()
    assert plan["drivingMinutes"] == 240 and plan["stops"][0]["stationId"] == "1"


def test_ac_only_empty_catalog(live):
    car = dict(main.EV, connector_type="AC Only", max_dc_charging_power_kw=0,
               max_ac_charging_power_kw=3.3)
    def mock(request):
        return httpx.Response(200, json=[car] if "ev_models" in request.url.path else [])
    main.app.state.providers = main.Providers(httpx.AsyncClient(transport=httpx.MockTransport(mock)))
    for distance, status in [(20, "ok"), (350, "infeasible")]:
        response = live.post("/api/v1/trips/plan", json=dict(body, distanceKm=distance))
        assert response.status_code == 201 and response.json()["status"] == status


def test_no_admin_fallback(live, monkeypatch):
    monkeypatch.delenv("SUPABASE_ANON_KEY")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "never-use")
    response = live.get("/api/v1/vehicles")
    assert response.status_code == 503 and "never-use" not in response.text


def test_open_station_filters():
    from ocm import normalize, LICENSES
    provider = "Open Charge Map Contributors"
    site = dict(ID=1, StatusTypeID=50, UsageTypeID=1,
                DataProvider=dict(Title=provider, License=LICENSES[provider], IsOpenDataLicensed=True),
                AddressInfo=dict(Title="Demo",Latitude=13,Longitude=79,CountryID=106),
                Connections=[dict(StatusTypeID=50, ConnectionTypeID=33, CurrentTypeID=30, PowerKW=60)])
    rows = normalize([site, site, dict(site,ID=2,UsageTypeID=6),
                      dict(site,ID=3,Connections=[]),dict(site,ID=4,DataProvider={})])
    assert len(rows) == 1 and rows[0]["station_connectors"][0]["connector_type"] == "CCS2"
    membership = normalize([dict(site,UsageTypeID=4)])
    assert membership[0]["membershipRequired"]
    for lat,lng,country in [(28.61,77.21,106),(19.07,72.87,106),(26.14,91.74,106),
                            (13,11,106),(13,79,99)]:
        address = dict(site["AddressInfo"], Latitude=lat,Longitude=lng,CountryID=country)
        assert bool(normalize([dict(site,AddressInfo=address)])) == (country==106 and lng>=68)


def test_india_query_and_access_priority():
    from ocm import QUERY
    assert QUERY["countrycode"] == "IN" and "distance" not in QUERY and "latitude" not in QUERY
    sites = {"public": (Site("public",100,20,"CCS2"),dict(offsetKm=5)),
             "member": (Site("member",95,60,"CCS2"),dict(offsetKm=1,membershipRequired=True))}
    specs = (40,200,80,"CCS2",80,15)
    assert main.select_stations(sites,220,200,specs,[])["stops"][0]["stationId"]=="public"
    del sites["public"]
    assert main.select_stations(sites,220,200,specs,[])["stops"][0]["stationId"]=="member"


def test_long_route_waypoints():
    import asyncio
    class Fake:
        async def route(self, coordinates):
            points = [(13,float(x)) for x in coordinates.split(";")]
            count = len(points)-1
            assert count <= 9
            return count*10, count*12, points, [10]*count
    duration, path, legs = asyncio.run(main.route_via(Fake(),list(map(str,range(26)))))
    assert duration==300 and len(legs)==25 and path[-1]==(13,25)


def test_guntur_coimbatore_gap_and_operator_stop():
    specs = (50,342,70,"CCS2",80,15)
    warnings = []
    sites = {str(k):(Site(str(k),k,60,"CCS2"),dict(offsetKm=1)) for k in (315,517,694)}
    assert main.select_stations(sites,874,800,specs,warnings)["status"]=="infeasible"
    assert "km 315" in warnings[0] and "222 km" in warnings[0]
    sites.update(main.match_sites(main.OPERATOR_SITES, [(15.7,80.02),(15.5,80.01)], 300,
                                  {"connector_type":"CCS2"},"DC"))
    plan = main.select_stations(sites,874,800,specs,[])
    assert plan["status"]=="ok"
    assert plan["stops"][0]["stationId"]=="statiq-10027"
    assert plan["destinationSocPct"] >= 15


@pytest.mark.parametrize("first_leg,expected", [(110,"ok"),(140,"infeasible")])
def test_routed_charger(live,monkeypatch,first_leg,expected):
    api = main.app.state.providers
    async def db(table, params):
        return [main.EV] if table=="ev_models" else []
    async def route(coords):
        shape = [(13,80-i*.25) for i in range(9)]
        if coords.count(";")==1:
            return 220,200,shape,[220]
        return 250,230,shape,[first_leg,250-first_leg]
    monkeypatch.setattr(api, "db", db)
    monkeypatch.setattr(api, "route", route)
    main.app.state.catalog = dict(updated="test",stations=[dict(
        id="ocm-1",name="Test",latitude=13.1,longitude=79,
        station_connectors=[dict(charging_type="DC",connector_type="CCS2",power_kw=50)])])
    result = live.post("/api/v1/trips/plan",json=body).json()
    assert result["status"] == expected
    if expected == "ok":
        assert result["distanceKm"] == 250
        assert result["stops"][0]["distanceKm"] == first_leg
        assert result["destinationSocPct"] >= 15


def test_mappls_trip(live, monkeypatch):
    monkeypatch.setattr(main, "MODE", "mappls")
    def mock(request):
        if "oauth" in request.url.path:
            return httpx.Response(200, json={"access_token":"test"})
        if "search" in request.url.path:
            assert request.url.params["query"] == "Chennai"
            return httpx.Response(200, json={"suggestedLocations":[
                {"placeName":"Chennai","eLoc":"ABC123","placeAddress":"TN"}]})
        if "still_image" in request.url.path:
            return httpx.Response(200,content=b"\x89PNG\r\n\x1a\n")
        assert "ABC123;77.59,12.97" in request.url.path
        assert request.url.params["overview"] == "full"
        return httpx.Response(200,json={"routes":[dict(distance=250000,duration=14400,
            geometry="_p~iF~ps|U_ulLnnqC_mqNvxq`@")]})
    main.app.state.providers = main.Providers(httpx.AsyncClient(transport=httpx.MockTransport(mock)))
    assert live.get("/api/v1/places?q=Chennai").json()[0]["pin"] == "ABC123"
    assert live.get("/api/v1/map?lat=13&lng=79").headers["content-type"] == "image/png"
    data = dict(body,originPin="ABC123")
    assert live.post("/api/v1/trips/plan",json=data).status_code == 400
    del data["originLat"], data["originLng"]
    r = live.post("/api/v1/trips/plan",json=data).json()
    assert r["routePath"] == [[38.5,-120.2],[40.7,-120.95],[43.252,-126.453]]
    assert r["stops"] and 38.5 < r["stops"][0]["latitude"] < 43.252
    assert live.post("/api/v1/trips/plan",json=dict(data,originPin="bad")).status_code == 400


def test_incomplete_vehicle(live):
    def mock(request):
        return httpx.Response(200, json=[{"id": main.EV["id"]}])
    main.app.state.providers = main.Providers(httpx.AsyncClient(transport=httpx.MockTransport(mock)))
    assert live.post("/api/v1/trips/plan", json=body).status_code == 502


@pytest.mark.parametrize("code,status,count", [(429,429,1),(500,502,2),(400,502,1),(200,502,1),(0,504,2)])
def test_failures(live,code,status,count):
    calls = []
    def mock(r):
        calls.append(1)
        if not code:
            raise httpx.ReadTimeout("private")
        return httpx.Response(code,content="private")
    main.app.state.providers = main.Providers(httpx.AsyncClient(transport=httpx.MockTransport(mock)))
    response = live.get("/api/v1/vehicles")
    assert response.status_code == status and len(calls) == count and "private" not in response.text


def test_detour_retry_and_dense_corridor(live,monkeypatch):
    api=main.app.state.providers
    calls=[]
    async def db(table,params):
        if table=="ev_models":
            return [main.EV]
        if dict(params)["offset"]=="0":
            return [dict(id=str(i),latitude=14,longitude=79) for i in range(500)]
        return [dict(id=str(lng),name="Station",latitude=13,longitude=lng,
                     station_connectors=[dict(charging_type="DC",connector_type="CCS2",power_kw=kw)])
                for lng,kw in [(79.5,20),(79,80)]]
    async def route(coords):
        calls.append(coords.count(";"))
        shape=[(13,80-i*.25) for i in range(9)]
        legs={1:[220],2:[140,110],3:[70,70,110]}[calls[-1]]
        return sum(legs),210,shape,legs
    monkeypatch.setattr(api,"db",db)
    monkeypatch.setattr(api,"route",route)
    result=live.post("/api/v1/trips/plan",json=body).json()
    assert calls==[1,2,3]
    assert result["status"]=="ok" and result["destinationSocPct"]>=15
    assert [s["distanceKm"] for s in result["stops"]]==[70,140]
