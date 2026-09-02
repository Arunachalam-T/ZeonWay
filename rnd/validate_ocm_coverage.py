"""
ZeonWay — Open Charge Map coverage check against the Mappls station set.

Mappls supplies no connector / power / price / availability data (established in
rnd/validate_mappls_stage3.py). This script tests whether Open Charge Map fills
those gaps for the same real stations, and whether the two sources can be joined.

Steps:
  1. Load the Mappls station set (29 stations around Chennai Egmore).
  2. Resolve every eLoc to lat/lng — one route_adv call with all eLocs as waypoints.
  3. Query Open Charge Map for the same area.
  4. Spatially join the two sets and report field coverage on the matched subset.

Step 3 onward needs a free Open Charge Map key in .env as OCM_API_KEY
(register at https://openchargemap.org/site/profile/applications).

Run:  .venv/Scripts/python.exe rnd/validate_ocm_coverage.py
"""

import io
import json
import math
import os
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
OUT_DIR = ROOT / "rnd-responses"
OUT_DIR.mkdir(exist_ok=True)

REST_KEY = os.getenv("MAPPLS_ACCESS_TOKEN") or os.getenv("MAPPLS_WEB_ACCESS_TOKEN") or ""
OCM_KEY  = os.getenv("OCM_API_KEY") or ""

PASS, FAIL, WARN, INFO = "✔", "✘", "⚠", "→"

USER_LAT, USER_LNG = 13.0827, 80.2707
MATCH_RADIUS_M     = 250      # two records this close are treated as the same station


def section(t: str) -> None:
    print(f"\n{'=' * 74}\n  {t}\n{'=' * 74}")


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def load_mappls_stations() -> list[dict]:
    src = OUT_DIR / "e2e_stations_raw.json"
    if not src.exists():
        print(f"  {FAIL} {src} missing — run rnd/validate_mappls_e2e.py first")
        sys.exit(1)
    stations = json.loads(src.read_text(encoding="utf-8"))
    print(f"  {PASS} loaded {len(stations)} Mappls station(s) from {src.name}")
    return stations


def resolve_all_coords(stations: list[dict]) -> int:
    """
    route_adv accepts eLocs as waypoints and echoes each snapped [lng, lat], so a
    single call resolves the whole set. CONFIRMED: 29 eLocs + origin in one request
    returns 30 waypoints (URL stays ~336 chars, well inside limits).
    """
    section("Step 2 — Resolve every eLoc to lat/lng (one route_adv call)")
    if not REST_KEY:
        print(f"  {FAIL} MAPPLS_ACCESS_TOKEN missing")
        return 0
    elocs = [s["eLoc"] for s in stations]
    coords = ";".join([f"{USER_LNG},{USER_LAT}"] + elocs)
    resp = requests.get(
        f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/route_adv/driving/{coords}",
        params={"overview": "false", "steps": "false"}, timeout=90)
    print(f"  HTTP {resp.status_code}")
    if resp.status_code != 200:
        print(f"  {FAIL} {resp.text[:200]}")
        return 0

    waypoints = resp.json().get("waypoints") or []
    # waypoints[0] is the origin we prepended; the rest align with `stations` in order.
    resolved = 0
    for station, wp in zip(stations, waypoints[1:]):
        loc = wp.get("location")
        if isinstance(loc, list) and len(loc) >= 2:
            station["longitude"], station["latitude"] = loc[0], loc[1]
            station["snapped_road"] = wp.get("name") or None
            resolved += 1
    print(f"  {PASS} resolved {resolved}/{len(stations)} station coordinates")
    (OUT_DIR / "ocm_mappls_stations_geocoded.json").write_text(
        json.dumps(stations, indent=2, ensure_ascii=False), encoding="utf-8")
    return resolved


def fetch_ocm() -> list[dict] | None:
    section("Step 3 — Open Charge Map for the same area")
    if not OCM_KEY:
        print(f"  {WARN} OCM_API_KEY not set in .env — Open Charge Map requires a key.")
        print(f"       The keyless request returns HTTP 403:")
        print(f"       \"You must specify an API key using the key query parameter")
        print(f"        or x-api-key header.\"")
        print(f"  {INFO} Register free at https://openchargemap.org/site/profile/applications")
        print(f"       then add  OCM_API_KEY=<key>  to .env and re-run this script.")
        return None

    resp = requests.get(
        "https://api.openchargemap.io/v3/poi",
        params={"output": "json", "countrycode": "IN",
                "latitude": USER_LAT, "longitude": USER_LNG,
                "distance": 10, "distanceunit": "KM",
                "maxresults": 200, "compact": "false", "verbose": "false"},
        headers={"X-API-Key": OCM_KEY, "User-Agent": "ZeonWay-RnD/0.1"}, timeout=60)
    print(f"  HTTP {resp.status_code}")
    if resp.status_code != 200:
        print(f"  {FAIL} {resp.text[:250]}")
        return None
    pois = resp.json()
    print(f"  {PASS} {len(pois)} Open Charge Map station(s) within 10 km")
    (OUT_DIR / "ocm_pois_raw.json").write_text(
        json.dumps(pois, indent=2, ensure_ascii=False), encoding="utf-8")
    return pois


def summarise_ocm_fields(pois: list[dict]) -> None:
    """How complete is Open Charge Map on the fields Mappls cannot supply?"""
    section("Step 3b — Open Charge Map field completeness")
    n = len(pois) or 1
    have_conn = have_power = have_price = have_status = have_op = 0
    connectors: dict[str, int] = {}
    for p in pois:
        conns = p.get("Connections") or []
        if any(c.get("ConnectionType", {}).get("Title") for c in conns):
            have_conn += 1
        if any(c.get("PowerKW") for c in conns):
            have_power += 1
        for c in conns:
            title = (c.get("ConnectionType") or {}).get("Title")
            if title:
                connectors[title] = connectors.get(title, 0) + 1
        if p.get("UsageCost"):
            have_price += 1
        if (p.get("StatusType") or {}).get("Title"):
            have_status += 1
        if (p.get("OperatorInfo") or {}).get("Title"):
            have_op += 1

    for label, count in [("connector type", have_conn), ("power kW", have_power),
                         ("usage cost / price", have_price), ("status", have_status),
                         ("operator", have_op)]:
        pct = 100 * count / n
        glyph = PASS if pct >= 50 else (WARN if pct > 0 else FAIL)
        print(f"  {glyph} {label:<22} {count:>3}/{len(pois)}  ({pct:.0f}%)")
    print(f"\n  Connector types seen: "
          f"{', '.join(f'{k}×{v}' for k, v in sorted(connectors.items(), key=lambda x: -x[1])[:8]) or 'none'}")


def join_sources(stations: list[dict], pois: list[dict]) -> None:
    section(f"Step 4 — Spatial join (Mappls ↔ OCM, {MATCH_RADIUS_M} m threshold)")
    matched, unmatched = [], []
    for s in stations:
        if s.get("latitude") is None:
            continue
        best, best_d = None, float("inf")
        for p in pois:
            ai = p.get("AddressInfo") or {}
            plat, plng = ai.get("Latitude"), ai.get("Longitude")
            if plat is None or plng is None:
                continue
            d = haversine_m(s["latitude"], s["longitude"], plat, plng)
            if d < best_d:
                best, best_d = p, d
        if best and best_d <= MATCH_RADIUS_M:
            conns = best.get("Connections") or []
            matched.append({
                "eLoc": s["eLoc"], "mappls_name": s.get("placeName"),
                "ocm_name": (best.get("AddressInfo") or {}).get("Title"),
                "separation_m": round(best_d, 1),
                "operator": (best.get("OperatorInfo") or {}).get("Title"),
                "connectors": [(c.get("ConnectionType") or {}).get("Title") for c in conns],
                "power_kw": [c.get("PowerKW") for c in conns],
                "usage_cost": best.get("UsageCost"),
                "status": (best.get("StatusType") or {}).get("Title"),
            })
        else:
            unmatched.append({"eLoc": s["eLoc"], "name": s.get("placeName"),
                              "nearest_ocm_m": round(best_d, 1) if best else None})

    total = len(matched) + len(unmatched)
    print(f"  Matched:   {len(matched)}/{total} Mappls stations found in OCM")
    print(f"  Unmatched: {len(unmatched)}/{total}")
    if matched:
        print(f"\n  {'eLoc':<9}{'sep':>7}  {'connectors':<22}{'kW':<12}{'price':<10}operator")
        for m in matched[:12]:
            conns = ",".join(c for c in m["connectors"] if c)[:21]
            kws   = ",".join(str(k) for k in m["power_kw"] if k)[:11]
            print(f"  {m['eLoc']:<9}{m['separation_m']:>6.0f}m  {conns:<22}{kws:<12}"
                  f"{str(m['usage_cost'] or '—')[:9]:<10}{(m['operator'] or '—')[:18]}")
        with_price = sum(1 for m in matched if m["usage_cost"])
        with_conn  = sum(1 for m in matched if any(m["connectors"]))
        with_power = sum(1 for m in matched if any(m["power_kw"]))
        print(f"\n  Of the {len(matched)} matched stations:")
        print(f"    connector known: {with_conn}/{len(matched)}")
        print(f"    power known:     {with_power}/{len(matched)}")
        print(f"    price known:     {with_price}/{len(matched)}")
    if unmatched:
        print(f"\n  Nearest-OCM distance for unmatched (first 8):")
        for u in unmatched[:8]:
            print(f"    {u['eLoc']:<9}{str(u['nearest_ocm_m']) + ' m':>12}  {(u['name'] or '')[:44]}")

    (OUT_DIR / "ocm_join_result.json").write_text(
        json.dumps({"matched": matched, "unmatched": unmatched}, indent=2, ensure_ascii=False),
        encoding="utf-8")


def main() -> None:
    print("\nZeonWay — Open Charge Map coverage check")
    section("Step 1 — Mappls station set")
    stations = load_mappls_stations()
    resolve_all_coords(stations)
    pois = fetch_ocm()
    if pois is None:
        print(f"\n  {INFO} Coordinates were still resolved and saved — "
              f"rnd-responses/ocm_mappls_stations_geocoded.json\n")
        return
    summarise_ocm_fields(pois)
    join_sources(stations, pois)
    print(f"\n  {INFO} Artefacts → {OUT_DIR}\n")


if __name__ == "__main__":
    main()
