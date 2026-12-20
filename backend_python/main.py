import logging
import json
import math
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

import httpx
from dotenv import dotenv_values, load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.concurrency import run_in_threadpool

from auth import Accounts, require_session, router as accounts_router
from shared_sessions import account_store
from account_flows import router as flows_router
from bookmarks import router as bookmarks_router
from providers import COLUMNS, Providers, positive, setting
from solver import Site, solve
from ocm import CATALOG

CATALOG = Path(os.environ.get("ZEON_CATALOG_PATH", CATALOG))
OPERATOR_SITES = json.loads(Path(__file__).with_name("operator_stations.json").read_text(encoding="utf8"))


def local_stations():
    return (app.state.catalog or {}).get("stations", []) + OPERATOR_SITES

load_dotenv(Path(__file__).with_name(".env"))

MODE = os.getenv("ZEONWAY_MODE", "offline")
if MODE not in ("offline", "mappls", "live"):
    raise RuntimeError("ZEONWAY_MODE must be offline, mappls or live")
if MODE != "offline":
    root = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    for name in ("MAPPLS_CLIENT_ID", "MAPPLS_CLIENT_SECRET", "MAPPLS_REST_KEY", "SUPABASE_URL", "SUPABASE_ANON_KEY"):
        fallback = root.get("MAPPLS_ACCESS_TOKEN") if name == "MAPPLS_REST_KEY" else ""
        if not os.getenv(name) and (value := root.get(name) or fallback):
            os.environ[name] = value
    del root
EV = dict(id="00000000-0000-4000-8000-000000000001", manufacturer="Synthetic",
          model_name="Demo EV", variant="40 kWh", real_world_range_km=200,
          usable_battery_capacity_kwh=40, max_dc_charging_power_kw=80,
          connector_type="CCS2", is_active=True)


@asynccontextmanager
async def lifespan(app):
    app.state.accounts = account_store(offline=MODE == 'offline')
    async with httpx.AsyncClient(timeout=6) as client:
        app.state.providers = Providers(client)
        app.state.catalog = (json.loads(CATALOG.read_text(encoding="utf8"))
                             if MODE == "live" and CATALOG.exists() else None)
        yield


app = FastAPI(title="ZeonWay", lifespan=lifespan)
app.include_router(accounts_router)
app.include_router(flows_router)
app.include_router(bookmarks_router)
protected = APIRouter(dependencies=[Depends(require_session)])
app.add_middleware(CORSMiddleware, allow_credentials=True,
                   allow_headers=["Content-Type","X-ZeonWay"], allow_methods=["GET","POST"],
                   allow_origins=Accounts().origins)


def provider(request: Request) -> Providers:
    return request.app.state.providers


API = Annotated[Providers, Depends(provider)]
Lat = Annotated[float, Query(ge=-90, le=90)]
Lng = Annotated[float, Query(ge=-180, le=180)]


@app.middleware("http")
async def observe(request: Request, call_next):
    start = time.monotonic()
    rid = uuid4().hex
    try:
        length = request.headers.get("content-length", "0")
        if request.headers.get("transfer-encoding") or not length.isdigit() or int(length) > 8192:
            return JSONResponse({"detail": "Send a small fixed-length request"}, 413)
        result = await call_next(request)
    except Exception:
        result = JSONResponse({"detail": "Unexpected server error"}, 500)
    result.headers["Cache-Control"] = "no-store"
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["X-Request-ID"] = rid
    logging.getLogger("uvicorn.error").info(
        "request_id=%s duration_ms=%.2f status=%d", rid, (time.monotonic()-start)*1000, result.status_code)
    return result


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    if request.url.path.startswith("/api/v1/auth/"):
        return JSONResponse({"detail": "Check your email and password."}, 400)
    return JSONResponse({"detail": "Check coordinates, vehicle, battery and distance"}, 400)


@app.get("/health")
def health():
    health_info = {"status": "ok", "mode": MODE}
    if MODE == "live" and app.state.catalog:
        health_info["stationCatalog"] = {"country": app.state.catalog.get("country"),
                                         "updated": app.state.catalog["updated"],
                                         "count": len(app.state.catalog["stations"])}
    return health_info


@app.get("/ready", include_in_schema=False)
async def ready():
    data = app.state.catalog or {}
    if MODE != "live" or data.get("country") != "IN" or not data.get("stations"):
        raise HTTPException(503, "Station catalog unavailable")
    await run_in_threadpool(app.state.accounts.healthcheck)
    return {"status": "ok", "mode": "live",
            "revision": os.getenv("RENDER_GIT_COMMIT") or os.getenv("VERCEL_GIT_COMMIT_SHA") or os.getenv("ZEONWAY_REVISION", "local"),
            "stations": len(data["stations"])}


@protected.get("/api/v1/vehicles")
async def vehicles(api: API, active: str = ""):
    if MODE != "live":
        return [EV]
    params = dict(select="*", order="is_active.desc,manufacturer.asc,model_name.asc")
    if active == "true":
        params["is_active"] = "eq.true"
    return await api.db("ev_models", params)


@protected.get("/api/v1/vehicles/grouped")
async def grouped(api: API):
    groups = {}
    for row in await vehicles(api, "true"):
        if not isinstance(row.get("manufacturer"), str) or not row.get("id"):
            raise HTTPException(502, "Incomplete vehicle catalog")
        groups.setdefault(row["manufacturer"], []).append(row)
    return groups


@protected.get("/api/v1/vehicles/{id}")
async def vehicle(id: UUID, api: API):
    if MODE != "live":
        rows = [EV] if str(id) == EV["id"] else []
    else:
        rows = await api.db("ev_models", dict(select="*", id=f"eq.{id}", limit=1))
    if not rows:
        raise HTTPException(404, "EV model not found")
    return rows[0]


def km(lat: float, lng: float, y: float, x: float) -> float:
    a, b = math.radians(lat), math.radians(y)
    h = math.sin((a-b)/2)**2 + math.cos(a)*math.cos(b)*math.sin(math.radians(lng-x)/2)**2
    return 12742 * math.asin(math.sqrt(min(1, h)))


def box(lat, lng, radius):
    dy = radius/111
    dx = dy/max(.00001, math.cos(math.radians(lat)))
    return [("select", COLUMNS), ("latitude", f"gte.{lat-dy}"), ("latitude", f"lte.{lat+dy}"),
            ("longitude", f"gte.{lng-dx}"), ("longitude", f"lte.{lng+dx}")]


@protected.get("/api/v1/stations/nearby")
async def nearby(lat: Lat, lng: Lng, api: API, radius: float = Query(10, gt=0, le=500)):
    if MODE != "live":
        return []
    rows = await api.db("charging_stations", box(lat, lng, radius))
    nearby_rows = []
    for row in rows + local_stations():
        gap = km(lat, lng, float(row["latitude"]), float(row["longitude"]))
        if gap <= radius:
            nearby_rows.append(dict(row, distanceKm=round(gap, 2)))
    return sorted(nearby_rows, key=lambda r: r["distanceKm"])


@protected.get("/api/v1/stations/search")
async def search(lat: Lat, lng: Lng, api: API, radius: int = Query(5000, gt=0, le=50000)):
    if MODE == "offline":
        raise HTTPException(503, "Live discovery disabled in offline mode")
    data = await api.request("https://atlas.mappls.com/api/places/nearby/json",
                             headers={"Authorization": "Bearer " + await api.bearer()},
                             params=dict(keywords="EV Charging Station", refLocation=f"{lat},{lng}", radius=radius))
    if not isinstance(data, dict):
        raise HTTPException(502, "Invalid search response")
    return data


@protected.get("/api/v1/map", response_class=Response)
async def base_map(lat: Lat, lng: Lng, api: API, zoom: int = Query(8, ge=4, le=18)):
    if MODE == "offline":
        raise HTTPException(503, "Map imagery requires Mappls mode")
    from urllib.parse import quote
    key = quote(setting("MAPPLS_REST_KEY"), safe="")
    try:
        image = await api.client.get(
            f"https://apis.mappls.com/advancedmaps/v1/{key}/still_image",
            params=dict(center=f"{lat},{lng}", size="960x800", ssf=0, zoom=zoom), timeout=12)
    except httpx.HTTPError:
        raise HTTPException(502, "Map image unavailable")
    if image.status_code == 429:
        raise HTTPException(429, "Map quota exceeded")
    if not image.is_success or not image.content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(502, "Map image unavailable")
    return Response(image.content, media_type="image/png", headers={"Cache-Control": "no-store"})


@protected.get("/api/v1/places")
async def places(api: API, q: str = Query(min_length=3, max_length=120)):
    if MODE == "offline":
        raise HTTPException(503, "Place search requires Mappls mode")
    data = await api.request("https://atlas.mappls.com/api/places/search/json",
                             headers={"Authorization": "Bearer " + await api.bearer()},
                             params={"query": q, "region": "IND"})
    if not isinstance(data, dict) or not isinstance(data.get("suggestedLocations"), list):
        raise HTTPException(502, "Mappls search unavailable")
    return [{"name": place["placeName"], "address": place.get("placeAddress") or "",
             "pin": place["eLoc"]} for place in data["suggestedLocations"][:6]
            if isinstance(place, dict) and place.get("placeName") and place.get("eLoc")]


class Trip(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    evModelId: UUID
    initialSocPct: float = Field(strict=True, ge=0, le=100)
    reserveSocPct: float = Field(15, strict=True, ge=0, le=100)
    distanceKm: float | None = Field(None, strict=True, ge=0, le=20000)
    originLat: float | None = Field(None, strict=True, ge=-90, le=90)
    originLng: float | None = Field(None, strict=True, ge=-180, le=180)
    destinationLat: float | None = Field(None, strict=True, ge=-90, le=90)
    destinationLng: float | None = Field(None, strict=True, ge=-180, le=180)
    originPin: str | None = Field(None, pattern="^[A-Za-z0-9]{6}$")
    destinationPin: str | None = Field(None, pattern="^[A-Za-z0-9]{6}$")
    optimizationMode: Literal["speed", "balanced", "cost"] = "balanced"

    @model_validator(mode="after")
    def endpoints(self):
        for pin, lat, lng in [(self.originPin, self.originLat, self.originLng),
                              (self.destinationPin, self.destinationLat, self.destinationLng)]:
            if pin:
                if MODE == "offline" or self.distanceKm is not None or lat is not None or lng is not None:
                    raise ValueError("Mappls pins require road routing")
            elif lat is None or lng is None:
                raise ValueError("Incomplete coordinate pair")
        return self


def match_sites(rows, path, distance, ev, charging_type):
    # Approximate distance along the Mappls road by projecting onto its segments.
    # Use a local flat projection for short offsets along Indian routes.
    from collections import defaultdict
    scale = 111 * math.cos(math.radians(path[0][0]))
    grid = defaultdict(list)
    travelled = 0
    for (a, b), (y, x) in zip(path, path[1:]):
        dx, dy = (x-b)*scale, (y-a)*111
        length = math.hypot(dx, dy)
        if not length:
            continue
        # Cap work even for sparse or malformed provider paths.
        if length > 50:
            return None
        for i in range(math.floor(min(b,x)*scale/4), math.floor(max(b,x)*scale/4)+1):
            for j in range(math.floor(min(a,y)*111/4), math.floor(max(a,y)*111/4)+1):
                grid[i,j].append((a,b,dx,dy,length,travelled))
        travelled += length
    found = {}
    south, north = min(p[0] for p in path)-.15, max(p[0] for p in path)+.15
    west, east = min(p[1] for p in path)-.2, max(p[1] for p in path)+.2
    for row in rows:
        lat, lng = float(row["latitude"]), float(row["longitude"])
        if not (south <= lat <= north and west <= lng <= east):
            continue
        if row.get("status") in ("offline", "inactive", "unavailable"):
            continue
        powers = [c["power_kw"] for c in row.get("station_connectors") or []
                  if c.get("charging_type") == charging_type and c.get("connector_type") == ev["connector_type"]
                  and c.get("power_kw") and c.get("available_count") != 0 and c.get("connector_count", 1) > 0]
        if not powers:
            continue
        u,v = math.floor(lng*scale/4), math.floor(lat*111/4)
        best, along = 15.0, 0
        for i in range(u-4,u+5):
            for j in range(v-4,v+5):
                for a,b,dx,dy,length,start in grid.get((i,j), ()):
                    px,py = (lng-b)*scale, (lat-a)*111
                    ratio = max(0, min(1, (px*dx+py*dy)/(length*length)))
                    gap = math.hypot(px-ratio*dx,py-ratio*dy)
                    if gap < best:
                        best, along = gap, start+ratio*length
        if not 0 < along < travelled:
            continue
        key = row["id"]
        restricted = row.get("membershipRequired", False)
        found[key] = (Site(key, distance*along/travelled, max(map(positive,powers)), ev["connector_type"]),
                      dict(stationName=row["name"] + (" (membership required)" if restricted else ""),
                           membershipRequired=restricted, latitude=lat, longitude=lng,
                           offsetKm=round(best, 2), source=row.get("source","Supabase"),
                           sourceUrl=row.get("sourceUrl")))
    return found


async def candidates(t: Trip, api: Providers, distance: float, ev: dict, path: list, charging_type: str):
    a, b, y, x = t.originLat, t.originLng, t.destinationLat, t.destinationLng
    if MODE != "live":
        return await run_in_threadpool(demo_sites, path or [(a,b),(y,x)], distance)
    length = km(a, b, y, x)
    if length == 0:
        return {}
    params = box((a+y)/2, (b+x)/2, length*.6+3)
    rows = []
    # Read bounded pages before filtering by route geometry and plug type.
    for offset in range(0, 2000, 500):
        page = await api.db("charging_stations", params+[("limit", "500"), ("order", "id.asc"),
                                                       ("offset", str(offset))])
        rows.extend(page)
        if len(page) < 500:
            break
    else:
        return None
    if len(path) >= 2:
        return await run_in_threadpool(match_sites, rows + local_stations(),
                                       path, distance, ev, charging_type)
    found = {}
    for row in rows:
        lat, lng = float(row["latitude"]), float(row["longitude"])
        along = (km(a,b,lat,lng)**2 + length**2 - km(y,x,lat,lng)**2)/(2*length)
        if not 0 < along < length or km(a+(y-a)*along/length, b+(x-b)*along/length, lat, lng) > 2:
            continue
        if row.get("status") in ("offline", "inactive", "unavailable"):
            continue
        powers = [c["power_kw"] for c in row.get("station_connectors") or []
                  if c.get("charging_type") == charging_type and c.get("connector_type") == ev["connector_type"]
                  and c.get("power_kw") and c.get("available_count") != 0 and c.get("connector_count", 1) > 0]
        if powers:
            key = row["id"]
            found[key] = (Site(key, distance*along/length, max(map(positive, powers)), ev["connector_type"]),
                          dict(stationName=row["name"], latitude=lat, longitude=lng))
    return found


def demo_sites(path: list, distance: float) -> dict:
    from bisect import bisect_left
    lengths = [0.0]
    for start, end in zip(path, path[1:]):
        lengths.append(lengths[-1] + km(*start, *end))
    sites = {}
    for i, d in enumerate(range(90, 9091, 90), 1):
        if d >= distance:
            break
        offset = lengths[-1] * d / distance
        j = max(1, bisect_left(lengths, offset))
        ratio = (offset-lengths[j-1]) / (lengths[j]-lengths[j-1] or 1)
        a, b = path[j-1]
        y, x = path[j]
        sites[str(i)] = (Site(str(i), d, 40 if i%2 else 100, "CCS2"),
                         dict(stationName=f"Synthetic {i}", latitude=a+(y-a)*ratio,
                              longitude=b+(x-b)*ratio))
    return sites


def select_stations(sites, distance, minutes, specs, warnings):
    """Try public access first, then conditional access, in bounded corridors."""
    sampled = False
    previous = set()
    result = solve(distance, minutes, *specs, [])
    if result["status"] == "ok":
        return result
    for membership in (False, True):
        for radius in (2, 15):
            options = [s for s, meta in sites.values() if meta["offsetKm"] <= radius
                       and (membership or not meta.get("membershipRequired"))]
            keys = frozenset(s.id for s in options)
            if not keys or keys in previous:
                continue
            previous.add(keys)
            if len(options) > 100:
                sampled = True
                buckets = {}
                for site in sorted(options, key=lambda s: (sites[s.id][1]["offsetKm"], -s.kw, s.id)):
                    buckets.setdefault(min(99, int(site.km*100/distance)), site)
                options = list(buckets.values())
            result = solve(distance, minutes, *specs, options)
            if result["status"] == "ok":
                if sampled:
                    warnings.append("Dense corridor sampled in 100 distance intervals.")
                return result
    if sampled:
        result["status"] = "search_limit"
    elif sites:
        reach, initial, reserve = specs[1], specs[4], specs[5]
        previous, available = 0, reach * (initial - reserve) / 100
        for next_km in sorted(s.km for s, _ in sites.values()) + [distance]:
            if next_km - previous > available + 1e-9:
                warnings.insert(0, f"Catalog gap from km {previous:.0f} to km {next_km:.0f}. "
                                   f"Estimated range above reserve on this leg is {available:.0f} km.")
                break
            previous, available = next_km, reach * (100 - reserve) / 100
    return result


async def route_via(api, points):
    """At most three routing calls, overlapping at the connecting waypoint."""
    path, legs = [], []
    minutes = 0
    for index in range(0, len(points)-1, 9):
        chunk = points[index:index+10]
        road, drive, geometry, segment = await api.route(";".join(chunk))
        if len(segment) != len(chunk)-1 or len(geometry)<2 or abs(sum(segment)-road) > .1:
            raise HTTPException(502, "Unable to confirm charging detours")
        if path and km(*path[-1], *geometry[0]) > .1:
            raise HTTPException(502, "Disconnected charging route")
        path.extend(geometry)
        legs.extend(segment)
        minutes += drive
    return minutes, path, legs


@protected.post("/api/v1/trips/plan", status_code=201)
async def plan(t: Trip, api: API):
    ev = await vehicle(t.evModelId, api)
    if not ev.get("connector_type"):
        raise HTTPException(502, "Missing vehicle connector")
    a, b, y, x = t.originLat, t.originLng, t.destinationLat, t.destinationLng
    direct = None if t.originPin or t.destinationPin else km(a,b,y,x)
    path = []
    warnings = ["Verify station access and availability before travel."]
    if MODE != "live":
        warnings.append("Synthetic vehicle and charging stops. Do not use for navigation.")
    else:
        warnings.append("Station operating status is from catalog listings.")
    if t.optimizationMode != "speed":
        warnings.append("Only time optimization is supported.")
    if t.distanceKm == 0 and direct:
        raise HTTPException(400, "Zero distance requires identical endpoints")
    if t.distanceKm is not None or MODE == "offline" or direct == 0:
        distance = t.distanceKm if t.distanceKm is not None else direct*1.2
        minutes = distance
        warnings.append("Assumed 60 km/h. Distance supplied or estimated at 1.2 times straight line.")
    else:
        start = t.originPin or f"{b},{a}"
        end = t.destinationPin or f"{x},{y}"
        distance, minutes, path, _ = await api.route(f"{start};{end}")
        if len(path) >= 2:
            t.originLat, t.originLng = path[0]
            t.destinationLat, t.destinationLng = path[-1]
        elif direct is None:
            raise HTTPException(502, "No road geometry for these places. Try nearby points.")
        else:
            warnings.append("Road shape unavailable.")
        warnings.append("Mappls road distance and driving duration.")
    reach = positive(ev.get("real_world_range_km"))
    ac_only = ev.get("max_dc_charging_power_kw") in (0, "0", "0.0")
    charging_type = "AC" if ac_only else "DC"
    power = positive(ev.get("max_ac_charging_power_kw" if ac_only else "max_dc_charging_power_kw"))
    sites = {}
    if t.initialSocPct >= t.reserveSocPct and distance > reach*(t.initialSocPct-t.reserveSocPct)/100:
        sites = await candidates(t, api, distance, ev, path, charging_type)
        if MODE == "live" and path and app.state.catalog:
            warnings.append("India station listings " + app.state.catalog["updated"] +
                            " · Coverage varies. Adapted from Open Charge Map Contributors (CC BY 4.0), "
                            "Salzer Electronics, ChargeX, EVee Buddy and FLASH HUB (CC0). "
                            "https://openchargemap.org · https://creativecommons.org/licenses/by/4.0/")
        if MODE == "live" and sites == {}:
            warnings.append("No compatible chargers found in the catalog for this corridor.")
    if sites is None:
        return dict(status="search_limit", mode=MODE, stops=[], warnings=warnings, routePath=path)
    specs = (positive(ev.get("usable_battery_capacity_kwh")), reach, power,
             ev["connector_type"], t.initialSocPct, t.reserveSocPct)
    options = [v[0] for v in sites.values()]
    if MODE == "live" and path:
        result = select_stations(sites, distance, minutes, specs, warnings)
        if result["stops"]:
            chosen = [sites[s["stationId"]] for s in result["stops"]]
            # Filling at equal-speed sites can lead to many tiny top-ups.
            # Remove redundant visits while preserving the same estimated charge time.
            for candidate in reversed(chosen.copy()):
                trial = [item for item in chosen if item != candidate]
                cost = solve(distance, minutes, *specs, [item[0] for item in trial])
                if cost["status"] == "ok" and cost["chargingMinutes"] <= result["chargingMinutes"]+1e-8:
                    chosen = trial
            if len(chosen) > 24:
                return dict(status="search_limit", mode=MODE, stops=[], warnings=warnings, routePath=path)
            for attempt in range(2):
                via = [f"{meta['longitude']},{meta['latitude']}" for _,meta in chosen]
                drive, geometry, legs = await route_via(api, [start, *via, end])
                routed = [Site(s.id, sum(legs[:i+1]), s.kw, s.plug)
                          for i,(s,_) in enumerate(chosen)]
                result = solve(sum(legs), drive, *specs, routed)
                if result["status"] == "ok":
                    path = geometry
                    warnings.append("Mappls route via selected charger locations. Road access may vary.")
                    break
                if attempt or len(chosen)>=24:
                    break
                # A routed detour can break a previously feasible leg. Try one
                # additional stop inside that leg, then verify all legs again.
                gap = next((i for i,d in enumerate(legs)
                            if d > reach*((100 if i else t.initialSocPct)-t.reserveSocPct)/100),None)
                if gap is None:
                    break
                lo = chosen[gap-1][0].km if gap else 0
                hi = chosen[gap][0].km if gap<len(chosen) else distance
                extra = min((pair for pair in sites.values() if lo < pair[0].km < hi),
                            key=lambda pair:(bool(pair[1].get("membershipRequired")),
                                             abs(pair[0].km-(lo+hi)/2)+pair[1]["offsetKm"]),default=None)
                if not extra:
                    break
                chosen.insert(gap,extra)
            if result["status"] != "ok":
                warnings.append("The routed charging detours exceeded the available range.")
    else:
        result = solve(distance, minutes, *specs, options)
    for stop in result["stops"]:
        stop.update(sites[stop["stationId"]][1])
    if any(s.get("membershipRequired") for s in result["stops"]):
        warnings.insert(0, "Operator membership required at marked stops. Confirm access before departure.")
    return dict(result, warnings=warnings, mode=MODE, routePath=path)


app.include_router(protected)
