"""
ZeonWay — Mappls validation, stage 2.

Stage 1 established: OAuth2 token works, geocode works, nearby-POI works, but
  (a) routing returns 401 "Token was not recognised" for the OAuth bearer,
  (b) neither geocode nor nearby-POI returns latitude/longitude,
  (c) nearby-POI returns no connector / power / price / operator fields.

This script probes auth styles, URL patterns and enrichment parameters to find
which combinations actually deliver that data. It prints a matrix of outcomes.

Run:  .venv/Scripts/python.exe rnd/validate_mappls_stage2.py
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

# Chennai Express Avenue area → Bengaluru city centre.
CHN_LAT, CHN_LNG = 13.0827, 80.2707
BLR_LAT, BLR_LNG = 12.9716, 77.5946

results: dict = {}


def section(title: str) -> None:
    print(f"\n{'=' * 70}\n  {title}\n{'=' * 70}")


def redact(text: str) -> str:
    """Keep the REST key out of printed output and saved artefacts."""
    return text.replace(REST_KEY, "<REST_KEY>") if REST_KEY else text


def get_oauth_token() -> str | None:
    resp = requests.post(
        "https://outpost.mappls.com/api/security/oauth/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "client_credentials",
              "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET},
        timeout=15,
    )
    if resp.status_code == 200:
        return resp.json().get("access_token")
    print(f"  {FAIL} OAuth token exchange failed: HTTP {resp.status_code}")
    return None


def probe(label: str, url: str, *, headers=None, params=None, save_as=None) -> dict:
    """Issue a GET, record status + parsed body, print a one-line verdict."""
    entry: dict = {"label": label, "url": redact(url)}
    try:
        resp = requests.get(url, headers=headers, params=params, timeout=25)
    except Exception as exc:
        entry["error"] = f"{type(exc).__name__}: {exc}"
        print(f"  {FAIL} {label:<46} {entry['error'][:40]}")
        results[label] = entry
        return entry

    entry["status"] = resp.status_code
    try:
        body = resp.json()
    except Exception:
        body = {"_non_json": resp.text[:400]}
    entry["body"] = body

    ok = resp.status_code == 200 and not (isinstance(body, dict) and body.get("error"))
    glyph = PASS if ok else FAIL
    note = ""
    if isinstance(body, dict):
        note = str(body.get("error") or body.get("msg") or list(body.keys())[:4])
    print(f"  {glyph} {label:<46} HTTP {resp.status_code}  {redact(note)[:60]}")

    if save_as and ok:
        (OUT_DIR / save_as).write_text(
            redact(json.dumps(body, indent=2, ensure_ascii=False)), encoding="utf-8")
    results[label] = entry
    return entry


def probe_routing(token: str) -> None:
    section("1 — Routing: which URL pattern + auth style actually works?")
    lnglat = f"{CHN_LNG},{CHN_LAT};{BLR_LNG},{BLR_LAT}"
    latlng = f"{CHN_LAT},{CHN_LNG};{BLR_LAT},{BLR_LNG}"
    common = {"geometries": "polyline", "overview": "full", "steps": "false"}
    bearer = {"Authorization": f"Bearer {token}"}

    # A — REST key embedded in the path (legacy advancedmaps pattern)
    if REST_KEY:
        probe("A1 advancedmaps route_adv  key-in-path lng,lat",
              f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/route_adv/driving/{lnglat}",
              params=common, save_as="s2_route_advancedmaps_lnglat.json")
        probe("A2 advancedmaps route_adv  key-in-path lat,lng",
              f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/route_adv/driving/{latlng}",
              params=common)

    # B — route.mappls.com with the OAuth token as a query parameter
    probe("B1 route.mappls route_adv  ?access_token lng,lat",
          f"https://route.mappls.com/route/direction/route_adv/driving/{lnglat}",
          params={**common, "access_token": token},
          save_as="s2_route_oauth_query_lnglat.json")

    # C — route.mappls.com with the OAuth token as a bearer header (stage-1 failure)
    probe("C1 route.mappls route_adv  Bearer header lng,lat",
          f"https://route.mappls.com/route/direction/route_adv/driving/{lnglat}",
          headers=bearer, params=common)

    # D — routev2 query-parameter form
    probe("D1 routev2 ?locations + ?access_token",
          "https://route.mappls.com/routev2/direction/route",
          params={**common, "locations": lnglat, "profile": "driving",
                  "access_token": token})

    # E — distance matrix (what the optimizer really needs for road distance)
    if REST_KEY:
        probe("E1 advancedmaps distance_matrix key-in-path",
              f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/distance_matrix/driving/{lnglat}",
              save_as="s2_distance_matrix.json")
    probe("E2 apis.mappls distance_matrix Bearer",
          f"https://apis.mappls.com/advancedmaps/v1/distance_matrix/driving/{lnglat}",
          headers=bearer)


def probe_eloc_to_coords(token: str, eloc: str) -> None:
    section(f"2 — Resolving an eLoc ({eloc}) to latitude/longitude")
    bearer = {"Authorization": f"Bearer {token}"}

    probe("A place_detail  key-in-path ?place_id",
          f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/place_detail",
          params={"place_id": eloc}, save_as="s2_place_detail.json") if REST_KEY else None
    probe("B atlas places/details ?eloc  Bearer",
          "https://atlas.mappls.com/api/places/details",
          params={"eloc": eloc}, headers=bearer, save_as="s2_places_details.json")
    probe("C explore O2O entity/{eloc}  Bearer",
          f"https://explore.mappls.com/apis/O2O/entity/{eloc}",
          headers=bearer, save_as="s2_o2o_entity.json")
    probe("D atlas geocode ?address=<eloc>  Bearer",
          "https://atlas.mappls.com/api/places/geocode",
          params={"address": eloc, "itemCount": 1}, headers=bearer)
    if REST_KEY:
        probe("E advancedmaps rev_geocode (coords→address)",
              f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/rev_geocode",
              params={"lat": CHN_LAT, "lng": CHN_LNG}, save_as="s2_rev_geocode.json")


def probe_poi_enrichment(token: str) -> None:
    section("3 — Nearby POI: can we get coordinates, connector, power or price?")
    bearer = {"Authorization": f"Bearer {token}"}
    ref = f"{CHN_LAT},{CHN_LNG}"
    base = "https://atlas.mappls.com/api/places/nearby/json"

    # TRNECS is the Mappls category code observed in stage 1's `keywords` field.
    probe("A nearby keywords=TRNECS richData=1",
          base, params={"keywords": "TRNECS", "refLocation": ref, "radius": 5000,
                        "richData": 1}, headers=bearer,
          save_as="s2_nearby_trnecs_richdata.json")
    probe("B nearby keywords=TRNECS richData=true explain=1",
          base, params={"keywords": "TRNECS", "refLocation": ref, "radius": 5000,
                        "richData": "true", "explain": 1}, headers=bearer,
          save_as="s2_nearby_trnecs_explain.json")
    probe("C nearby page=2 (pagination check)",
          base, params={"keywords": "TRNECS", "refLocation": ref, "radius": 5000,
                        "page": 2}, headers=bearer, save_as="s2_nearby_page2.json")
    probe("D nearby_report key-in-path",
          f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}/nearby_report",
          params={"keywords": "TRNECS", "refLocation": ref, "radius": 5000},
          save_as="s2_nearby_report.json") if REST_KEY else None
    probe("E textsearch 'ev charging chennai'",
          "https://atlas.mappls.com/api/places/textsearch/json",
          params={"query": "ev charging station chennai", "location": ref},
          headers=bearer, save_as="s2_textsearch.json")


def summarise() -> None:
    section("Summary — what works")
    ok = [k for k, v in results.items() if v.get("status") == 200
          and not (isinstance(v.get("body"), dict) and v["body"].get("error"))]
    bad = [k for k in results if k not in ok]
    print(f"  Working ({len(ok)}):")
    for k in ok:
        print(f"    {PASS} {k}")
    print(f"\n  Failing ({len(bad)}):")
    for k in bad:
        v = results[k]
        detail = v.get("error") or f"HTTP {v.get('status')}"
        print(f"    {FAIL} {k:<46} {redact(str(detail))[:50]}")

    path = OUT_DIR / "s2_probe_matrix.json"
    path.write_text(redact(json.dumps(results, indent=2, ensure_ascii=False)),
                    encoding="utf-8")
    print(f"\n  {INFO} Full matrix saved → {path}\n")


def main() -> None:
    print("\nZeonWay — Mappls validation stage 2")
    if not (CLIENT_ID and CLIENT_SECRET):
        print(f"  {FAIL} MAPPLS_CLIENT_ID / MAPPLS_CLIENT_SECRET missing from .env")
        sys.exit(1)
    print(f"    REST key present: {'yes' if REST_KEY else 'no'}")

    token = get_oauth_token()
    if not token:
        sys.exit(1)
    print(f"    OAuth token acquired.")

    probe_routing(token)
    # eLoc of the Tata Power station found in stage 1's nearby search.
    probe_eloc_to_coords(token, "2RNIO5")
    probe_poi_enrichment(token)
    summarise()


if __name__ == "__main__":
    main()
