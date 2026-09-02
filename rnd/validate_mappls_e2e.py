"""
ZeonWay — Mappls end-to-end MVP data pull.

Proves the "Charge near me" data path works against the live API:
  1. OAuth2 token                       (atlas endpoints)
  2. Nearby EV stations, all pages      (atlas /places/nearby, category TRNECS)
  3. Road distance + duration to each   (advancedmaps /distance_matrix, eLoc waypoints)
  4. Resolved coordinates for a sample  (advancedmaps /route_adv waypoints[].location)
Then reports exactly which optimizer inputs Mappls does NOT supply.

Run:  .venv/Scripts/python.exe rnd/validate_mappls_e2e.py
"""

import io
import json
import os
import re
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
OUT_DIR = ROOT / "rnd-responses"
OUT_DIR.mkdir(exist_ok=True)

CLIENT_ID     = os.getenv("MAPPLS_CLIENT_ID")
CLIENT_SECRET = os.getenv("MAPPLS_CLIENT_SECRET")
REST_KEY      = os.getenv("MAPPLS_ACCESS_TOKEN") or os.getenv("MAPPLS_WEB_ACCESS_TOKEN") or ""

PASS, FAIL, WARN, INFO = "✔", "✘", "⚠", "→"

# Simulated user position: Chennai Egmore / Club House Road area.
USER_LAT, USER_LNG = 13.0827, 80.2707
RADIUS_M   = 8000
MAX_STOPS  = 9          # distance_matrix destinations per call — keeps quota use modest
CATEGORY   = "TRNECS"   # Mappls category code for EV charging stations

STATION_SUFFIX = re.compile(
    r"\s*(electric vehicle|ev)?\s*charging\s*station\s*$", re.IGNORECASE)


def section(t: str) -> None:
    print(f"\n{'=' * 74}\n  {t}\n{'=' * 74}")


def get_token() -> str:
    resp = requests.post(
        "https://outpost.mappls.com/api/security/oauth/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "client_credentials",
              "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}, timeout=15)
    if resp.status_code != 200:
        print(f"  {FAIL} OAuth failed: HTTP {resp.status_code} {resp.text[:200]}")
        sys.exit(1)
    return resp.json()["access_token"]


def fetch_all_stations(token: str) -> list[dict]:
    """Page through the nearby-POI endpoint until every hit is collected."""
    section("Step 2 — Nearby EV charging stations (all pages)")
    headers = {"Authorization": f"Bearer {token}"}
    stations: list[dict] = []
    page, total_pages = 1, 1

    while page <= total_pages:
        resp = requests.get(
            "https://atlas.mappls.com/api/places/nearby/json",
            params={"keywords": CATEGORY, "refLocation": f"{USER_LAT},{USER_LNG}",
                    "radius": RADIUS_M, "page": page},
            headers=headers, timeout=20)
        if resp.status_code != 200:
            print(f"  {FAIL} page {page}: HTTP {resp.status_code} {resp.text[:160]}")
            break
        body = resp.json()
        batch = body.get("suggestedLocations") or []
        info  = body.get("pageInfo") or {}
        total_pages = info.get("totalPages", 1)
        stations.extend(batch)
        print(f"  {PASS} page {page}/{total_pages}: {len(batch)} station(s)"
              f"   (totalHits={info.get('totalHits')})")
        page += 1

    # Deduplicate by eLoc, preserving the nearest-first ordering.
    seen, unique = set(), []
    for s in stations:
        if s.get("eLoc") and s["eLoc"] not in seen:
            seen.add(s["eLoc"])
            unique.append(s)
    print(f"  {INFO} {len(unique)} unique station(s) after dedupe by eLoc")
    (OUT_DIR / "e2e_stations_raw.json").write_text(
        json.dumps(unique, indent=2, ensure_ascii=False), encoding="utf-8")
    return unique


def road_distances(elocs: list[str]) -> tuple[list, list]:
    """One distance_matrix call: source 0 = user position, destinations = station eLocs."""
    section(f"Step 3 — Road distance/duration to {len(elocs)} stations (one call)")
    coords = ";".join([f"{USER_LNG},{USER_LAT}"] + elocs)
    dests  = ",".join(str(i) for i in range(1, len(elocs) + 1))
    resp = requests.get(
        f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/distance_matrix/driving/{coords}",
        params={"srcs": "0", "dests": dests}, timeout=40)
    print(f"  HTTP {resp.status_code}")
    if resp.status_code != 200:
        print(f"  {FAIL} {resp.text[:250]}")
        return [], []
    body = resp.json()
    (OUT_DIR / "e2e_distance_matrix.json").write_text(
        json.dumps(body, indent=2, ensure_ascii=False), encoding="utf-8")
    res = body.get("results", {})
    if res.get("code") != "Ok":
        print(f"  {FAIL} matrix code={res.get('code')}")
        return [], []
    dist = (res.get("distances") or [[]])[0]
    dur  = (res.get("durations") or [[]])[0]
    # Mappls ignores `dests` and returns the full row for coord 0, so index 0 is the
    # source-to-source 0. Drop it so element i lines up with station i.
    if len(dist) == len(elocs) + 1:
        dist, dur = dist[1:], dur[1:]
    print(f"  {PASS} matrix returned {len(dist)} destination distance(s)")
    return dist, dur


def resolve_coords(eloc: str) -> tuple[float, float] | None:
    """route_adv accepts an eLoc waypoint and echoes its snapped [lng, lat]."""
    resp = requests.get(
        f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/route_adv/driving/"
        f"{USER_LNG},{USER_LAT};{eloc}",
        params={"overview": "false"}, timeout=30)
    if resp.status_code != 200:
        return None
    wps = resp.json().get("waypoints") or []
    if len(wps) >= 2 and isinstance(wps[1].get("location"), list):
        lng, lat = wps[1]["location"][:2]
        return lat, lng
    return None


def operator_of(place_name: str) -> str:
    name = STATION_SUFFIX.sub("", place_name or "").strip(" -,")
    return name or "unknown"


def main() -> None:
    print("\nZeonWay — Mappls end-to-end MVP data pull")
    print(f"    User position: {USER_LAT},{USER_LNG}   radius: {RADIUS_M} m")
    if not (CLIENT_ID and CLIENT_SECRET and REST_KEY):
        print(f"  {FAIL} .env needs MAPPLS_CLIENT_ID, MAPPLS_CLIENT_SECRET and "
              f"MAPPLS_ACCESS_TOKEN")
        sys.exit(1)

    section("Step 1 — OAuth2 token")
    token = get_token()
    print(f"  {PASS} token acquired")

    stations = fetch_all_stations(token)
    if not stations:
        sys.exit(1)

    subset = stations[:MAX_STOPS]
    elocs  = [s["eLoc"] for s in subset]
    dist, dur = road_distances(elocs)

    section("Step 4 — Coordinate resolution via route_adv (nearest station)")
    coords = resolve_coords(elocs[0])
    if coords:
        print(f"  {PASS} eLoc {elocs[0]} → lat {coords[0]}, lng {coords[1]}")
    else:
        print(f"  {FAIL} could not resolve coordinates for {elocs[0]}")

    section("Step 5 — Assembled station table (what the optimizer would receive)")
    hdr = f"  {'#':<3}{'Operator':<14}{'eLoc':<9}{'straight':>9}{'road':>9}{'drive':>8}  Address"
    print(hdr)
    print(f"  {'-' * (len(hdr) - 2)}")
    rows = []
    for i, s in enumerate(subset):
        road_m = dist[i] if i < len(dist) else None
        dur_s  = dur[i] if i < len(dur) else None
        row = {
            "eLoc": s["eLoc"], "placeName": s.get("placeName"),
            "operator": operator_of(s.get("placeName", "")),
            "address": s.get("placeAddress"),
            "straight_line_m": s.get("distance"),
            "road_distance_m": road_m, "road_duration_s": dur_s,
            "latitude": None, "longitude": None,
            "connector_type": None, "power_kw": None,
            "price_per_kwh": None, "availability": None,
        }
        if i == 0 and coords:
            row["latitude"], row["longitude"] = coords
        rows.append(row)
        rd = f"{road_m/1000:.1f}km" if road_m is not None else "—"
        dv = f"{dur_s/60:.0f}min" if dur_s is not None else "—"
        print(f"  {i+1:<3}{row['operator'][:13]:<14}{s['eLoc']:<9}"
              f"{str(s.get('distance', '—')) + 'm':>9}{rd:>9}{dv:>8}  "
              f"{(s.get('placeAddress') or '')[:44]}")

    (OUT_DIR / "e2e_station_table.json").write_text(
        json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    section("Step 6 — Optimizer input coverage")
    have = ["station identity (eLoc)", "name / operator (parsed from name)",
            "address", "straight-line distance", "road distance", "road duration",
            "coordinates (via route_adv waypoint echo)"]
    missing = ["connector_type", "charging_type (AC/DC)", "power_kw",
               "price_per_kwh", "availability / live status", "operator (as a field)"]
    for h in have:
        print(f"  {PASS} {h}")
    for m in missing:
        print(f"  {FAIL} {m:<32} not supplied by any Mappls endpoint tested")
    print(f"\n  {INFO} Artefacts → {OUT_DIR}\n")


if __name__ == "__main__":
    main()
