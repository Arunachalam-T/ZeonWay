"""
ZeonWay — Mappls validation, stage 3.

One question: how do we get latitude/longitude (and any EV metadata) for a
charging-station eLoc? Stage 2 showed nearby/textsearch/O2O all return eLoc but
no coordinates, and place_detail is blocked on this key (DAILY_LIMIT_EXHAUSTED).

Every variant's response is scanned recursively for coordinate-like keys, so a
hit is reported wherever it appears in the payload.

Run:  .venv/Scripts/python.exe rnd/validate_mappls_stage3.py
"""

import io
import json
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

CLIENT_ID     = os.getenv("MAPPLS_CLIENT_ID")
CLIENT_SECRET = os.getenv("MAPPLS_CLIENT_SECRET")
REST_KEY      = os.getenv("MAPPLS_ACCESS_TOKEN") or os.getenv("MAPPLS_WEB_ACCESS_TOKEN") or ""

PASS, FAIL, WARN, INFO = "✔", "✘", "⚠", "→"

STATION_ELOC = "2RNIO5"   # Tata Power EV charging, Club House Road, Chennai
STATION_ADDR = "Tata Power Electric Vehicle Charging Station, Club House Road, Chennai"
REF_LAT, REF_LNG = 13.0827, 80.2707

COORD_KEYS = {"lat", "lng", "latitude", "longitude", "location", "coordinates", "geometry"}
EV_KEYS    = {"connector", "power", "kw", "price", "tariff", "availability",
              "operator", "network", "charger", "socket", "plug"}

report: dict = {}


def section(t: str) -> None:
    print(f"\n{'=' * 72}\n  {t}\n{'=' * 72}")


def redact(s: str) -> str:
    return s.replace(REST_KEY, "<REST_KEY>") if REST_KEY else s


def find_keys(node, wanted: set, path: str = "", hits=None) -> list:
    """Recursively collect (json_path, key, value) for keys matching `wanted`."""
    if hits is None:
        hits = []
    if isinstance(node, dict):
        for k, v in node.items():
            here = f"{path}.{k}" if path else k
            if k.lower() in wanted or any(w in k.lower() for w in wanted):
                if not isinstance(v, (dict, list)) or k.lower() in {"location", "coordinates"}:
                    hits.append((here, k, v))
            find_keys(v, wanted, here, hits)
    elif isinstance(node, list):
        for i, v in enumerate(node[:5]):      # first 5 elements is enough to detect shape
            find_keys(v, wanted, f"{path}[{i}]", hits)
    return hits


def get_token() -> str | None:
    r = requests.post(
        "https://outpost.mappls.com/api/security/oauth/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "client_credentials",
              "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}, timeout=15)
    return r.json().get("access_token") if r.status_code == 200 else None


def probe(label: str, url: str, *, headers=None, params=None, save_as=None) -> None:
    entry: dict = {"url": redact(url), "params": {k: redact(str(v)) for k, v in (params or {}).items()}}
    try:
        resp = requests.get(url, headers=headers, params=params, timeout=25)
    except Exception as exc:
        entry["error"] = f"{type(exc).__name__}: {exc}"
        print(f"  {FAIL} {label:<44} {entry['error'][:34]}")
        report[label] = entry
        return

    entry["status"] = resp.status_code
    try:
        body = resp.json()
    except Exception:
        body = {"_non_json": resp.text[:300]}
    entry["body"] = body

    coords = find_keys(body, COORD_KEYS)
    evs    = find_keys(body, EV_KEYS)
    entry["coord_hits"] = [f"{p}={v!r}"[:80] for p, _, v in coords[:6]]
    entry["ev_hits"]    = [f"{p}={v!r}"[:80] for p, _, v in evs[:6]]

    ok = resp.status_code == 200
    glyph = PASS if ok else FAIL
    tag = "COORDS" if coords else "no-coords"
    if evs:
        tag += " +EV"
    print(f"  {glyph} {label:<44} HTTP {resp.status_code:<4} {tag}")
    for p, _, v in coords[:3]:
        print(f"        {INFO} {p} = {str(v)[:60]}")
    for p, _, v in evs[:3]:
        print(f"        {INFO} EV: {p} = {str(v)[:60]}")

    if save_as and ok:
        (OUT_DIR / save_as).write_text(redact(json.dumps(body, indent=2, ensure_ascii=False)),
                                       encoding="utf-8")
    report[label] = entry


def main() -> None:
    print("\nZeonWay — Mappls validation stage 3: eLoc → coordinates")
    token = get_token()
    if not token:
        print(f"  {FAIL} OAuth token exchange failed")
        sys.exit(1)
    bearer = {"Authorization": f"Bearer {token}"}
    k = REST_KEY

    section("1 — Legacy advancedmaps geocode (REST key in path)")
    if k:
        probe("A geocode ?addr=<eloc>",
              f"https://apis.mappls.com/advancedmaps/v1/{k}/geocode",
              params={"addr": STATION_ELOC}, save_as="s3_legacy_geocode_eloc.json")
        probe("B geocode ?addr=<full address>",
              f"https://apis.mappls.com/advancedmaps/v1/{k}/geocode",
              params={"addr": STATION_ADDR}, save_as="s3_legacy_geocode_addr.json")

    section("2 — route_adv / distance_matrix with an eLoc waypoint")
    # If eLoc is accepted as a waypoint, response.waypoints[].location gives [lng,lat].
    if k:
        probe("C route_adv  <eloc>;<eloc>",
              f"https://apis.mappls.com/advancedmaps/v1/{k}/route_adv/driving/{STATION_ELOC};2KK6DX",
              params={"overview": "false"}, save_as="s3_route_eloc.json")
        probe("D route_adv  lng,lat;<eloc>",
              f"https://apis.mappls.com/advancedmaps/v1/{k}/route_adv/driving/"
              f"{REF_LNG},{REF_LAT};{STATION_ELOC}",
              params={"overview": "false"}, save_as="s3_route_mixed.json")
        probe("E distance_matrix lng,lat;<eloc>",
              f"https://apis.mappls.com/advancedmaps/v1/{k}/distance_matrix/driving/"
              f"{REF_LNG},{REF_LAT};{STATION_ELOC}")

    section("3 — Atlas / explore variants")
    probe("F atlas nearby (bridge=true)",
          "https://atlas.mappls.com/api/places/nearby/json",
          params={"keywords": "TRNECS", "refLocation": f"{REF_LAT},{REF_LNG}",
                  "radius": 5000, "bridge": "true", "pod": "POI"}, headers=bearer,
          save_as="s3_nearby_bridge.json")
    probe("G atlas search/json ?query=<eloc>",
          "https://atlas.mappls.com/api/places/search/json",
          params={"query": STATION_ELOC}, headers=bearer)
    probe("H O2O entity ?rich=true",
          f"https://explore.mappls.com/apis/O2O/entity/{STATION_ELOC}",
          params={"rich": "true"}, headers=bearer)
    probe("I atlas geocode ?address + bridge",
          "https://atlas.mappls.com/api/places/geocode",
          params={"address": STATION_ELOC, "itemCount": 1, "bridge": "true"},
          headers=bearer, save_as="s3_geocode_bridge.json")

    section("Summary")
    with_coords = [lbl for lbl, e in report.items() if e.get("coord_hits")]
    with_ev     = [lbl for lbl, e in report.items() if e.get("ev_hits")]
    print(f"  Variants returning coordinates: {with_coords or 'NONE'}")
    print(f"  Variants returning EV metadata: {with_ev or 'NONE'}")
    path = OUT_DIR / "s3_probe_matrix.json"
    path.write_text(redact(json.dumps(report, indent=2, ensure_ascii=False)), encoding="utf-8")
    print(f"\n  {INFO} Full matrix saved → {path}\n")


if __name__ == "__main__":
    main()
