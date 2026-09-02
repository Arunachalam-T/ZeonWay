"""
ZeonWay — Mappls API Validation Suite (Steps 1–6)
Run:  python rnd/validate_mappls.py
Requires: pip install requests python-dotenv
"""

import io
import json
import os
import sys
from pathlib import Path

# Force UTF-8 output on Windows (prevents cp1252 UnicodeEncodeError for emoji/arrows).
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Two credential modes:
#   A) OAuth2 Cloud App  — MAPPLS_CLIENT_ID + MAPPLS_CLIENT_SECRET → dynamic bearer token
#   B) Web App key only  — MAPPLS_ACCESS_TOKEN used directly (static, domain-restricted)
# The script auto-detects which mode to use based on what's present in .env.
CLIENT_ID     = os.getenv("MAPPLS_CLIENT_ID")
CLIENT_SECRET = os.getenv("MAPPLS_CLIENT_SECRET")
# .env.example names this MAPPLS_WEB_ACCESS_TOKEN; accept the shorter alias too so
# either spelling works instead of silently falling through to "no token".
STATIC_TOKEN  = os.getenv("MAPPLS_WEB_ACCESS_TOKEN") or os.getenv("MAPPLS_ACCESS_TOKEN")
# CONFIRMED: routing lives on apis.mappls.com/advancedmaps/v1/<REST key>/... — it
# rejects the OAuth bearer (401 "Token was not recognised") in both header and
# query form. It needs the static REST key embedded in the URL path instead.
REST_KEY      = os.getenv("MAPPLS_ACCESS_TOKEN") or os.getenv("MAPPLS_WEB_ACCESS_TOKEN")

OUT_DIR = ROOT / "rnd-responses"
OUT_DIR.mkdir(exist_ok=True)

PASS = "\033[92m✔\033[0m"
FAIL = "\033[91m✘\033[0m"
INFO = "\033[94m→\033[0m"

def save(name: str, data: dict | list) -> None:
    path = OUT_DIR / name
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  {INFO} Saved → {path}")

def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")

# ---------------------------------------------------------------------------
# Step 1 — Resolve token (OAuth2 or static Web App key)
# ---------------------------------------------------------------------------
def step1_get_token() -> str | None:
    section("Step 1 — Resolve Mappls access token")

    # --- Mode B: static Web App access token only (no client creds) ---
    if STATIC_TOKEN and not (CLIENT_ID and CLIENT_SECRET):
        print(f"  ℹ  No OAuth2 client credentials found — using static MAPPLS_ACCESS_TOKEN directly.")
        print(f"  ℹ  Note: this is a Web App token (domain-restricted). Server-side atlas/route")
        print(f"     endpoints may accept it as Bearer or as ?access_token= — we'll try both.")
        print(f"  {PASS} Token ready (first 20 chars): {STATIC_TOKEN[:20]}…")
        return STATIC_TOKEN

    # --- Mode A: OAuth2 Cloud App credentials ---
    if not CLIENT_ID or not CLIENT_SECRET:
        print(f"  {FAIL} Neither MAPPLS_ACCESS_TOKEN nor MAPPLS_CLIENT_ID/SECRET are set in .env")
        return None

    print(f"  ℹ  OAuth2 mode — exchanging client_id/secret for bearer token…")
    resp = requests.post(
        "https://outpost.mappls.com/api/security/oauth/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={
            "grant_type":    "client_credentials",
            "client_id":     CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        },
        timeout=15,
    )
    print(f"  HTTP {resp.status_code}")
    try:
        body = resp.json()
    except Exception:
        print(f"  {FAIL} Non-JSON response: {resp.text[:300]}")
        return None

    save("step1_token.json", body)

    if resp.status_code == 200 and "access_token" in body:
        token = body["access_token"]
        ttl   = body.get("expires_in", "unknown")
        print(f"  {PASS} Token obtained. TTL = {ttl}s")
        print(f"       Token (first 20 chars): {token[:20]}…")
        return token
    else:
        print(f"  {FAIL} Unexpected response: {json.dumps(body, indent=2)}")
        # Fallback: if a static token exists anyway, use it
        if STATIC_TOKEN:
            print(f"  ⚠  OAuth2 failed — falling back to static MAPPLS_ACCESS_TOKEN")
            return STATIC_TOKEN
        return None

# ---------------------------------------------------------------------------
# Step 3 — Geocoding (Chennai)
# ---------------------------------------------------------------------------
def step3_geocode(token: str) -> dict | None:
    section("Step 3 — Geocode 'Chennai'")
    # CONFIRMED: OAuth2 bearer token works here. Static key does NOT.
    url = "https://atlas.mappls.com/api/places/geocode"
    params  = {"address": "Chennai", "itemCount": 1}
    headers = {"Authorization": f"Bearer {token}"}

    resp = requests.get(url, params=params, headers=headers, timeout=15)
    print(f"  HTTP {resp.status_code}")
    try:
        body = resp.json()
    except Exception:
        print(f"  {FAIL} Non-JSON: {resp.text[:300]}")
        return None

    save("step3_geocode_chennai.json", body)

    # CONFIRMED response shape: copResults is a single DICT, not a list.
    # Normalise everything to a list for uniform handling.
    raw_results = body.get("copResults") or body.get("results") or body.get("suggestions") or []
    if isinstance(raw_results, dict):
        raw_results = [raw_results]   # wrap single-object response
    results = raw_results

    if results:
        first = results[0]
        lat  = first.get("latitude")  or first.get("lat")
        lng  = first.get("longitude") or first.get("lng")
        eloc = first.get("eLoc") or first.get("placeId") or first.get("mapId")
        city  = first.get("city") or first.get("formattedAddress", "")
        print(f"  {PASS} Geocode OK: {city}")
        print(f"       lat={lat}, lng={lng}, eLoc={eloc}")
        print(f"       geocodeLevel: {first.get('geocodeLevel')}")
        print(f"       All keys: {list(first.keys())}")
        return {"lat": lat, "lng": lng, "eloc": eloc, "raw": first}
    else:
        print(f"  {FAIL} No results. Top-level keys: {list(body.keys())}")
        print(f"       Body snippet: {json.dumps(body)[:500]}")
        return None

# ---------------------------------------------------------------------------
# Step 4 — Routing (Chennai → Bengaluru)
# ---------------------------------------------------------------------------
def step4_route(token: str) -> dict | None:
    section("Step 4 — Route Chennai → Bengaluru")
    # CONFIRMED by probe matrix (rnd-responses/s2_probe_matrix.json):
    #   ✔ https://apis.mappls.com/advancedmaps/v1/<REST_KEY>/route_adv/driving/<coords>
    #   ✘ https://route.mappls.com/route/direction/route_adv/...   → 401 Invalid Token
    #   ✘ https://route.mappls.com/routev2/direction/route          → 401 Invalid Token
    # Routing authenticates with the static REST key in the URL path, NOT the OAuth
    # bearer — the opposite of the atlas endpoints used in steps 3 and 5.
    #
    # CONFIRMED coordinate order is lng,lat (OSRM convention). Passing lat,lng also
    # returns HTTP 200 but silently routes to the wrong place: Chennai→Bengaluru came
    # back as 19.2 km instead of 347.3 km. Do not swap these.
    if not REST_KEY:
        print(f"  {FAIL} MAPPLS_ACCESS_TOKEN (REST key) required for routing — skipping")
        return None

    origin      = "80.2707,13.0827"   # Chennai   (lng,lat)
    destination = "77.5946,12.9716"   # Bengaluru (lng,lat)
    url = (f"https://apis.mappls.com/advancedmaps/v1/{REST_KEY}"
           f"/route_adv/driving/{origin};{destination}")
    params = {
        "geometries":   "polyline",
        "overview":     "full",
        # CONFIRMED: these must be the lowercase strings "false"/"true". Numeric 0
        # is rejected with 412 InvalidQuery ("Query string of steps=0 malformed").
        "alternatives": "false",
        "steps":        "false",
    }
    resp = requests.get(url, params=params, timeout=30)
    print(f"  HTTP {resp.status_code}  (advancedmaps route_adv, REST key in path)")


    try:
        body = resp.json()
    except Exception:
        print(f"  {FAIL} Non-JSON: {resp.text[:300]}")
        return None

    save("step4_route_chennai_bengaluru.json", body)

    # UNVERIFIED: exact envelope key ('routes', 'trip', etc.) — inspect all keys
    print(f"  Top-level response keys: {list(body.keys())}")
    routes = body.get("routes") or body.get("trip") or body.get("route") or []
    if isinstance(routes, dict):
        routes = [routes]   # some APIs return a single object, not a list
    if routes:
        r = routes[0]
        dist_km  = round((r.get("distance") or r.get("length") or 0) / 1000, 1)
        dur_min  = round((r.get("duration") or r.get("time") or 0) / 60, 1)
        traffic  = r.get("trafficDuration") or r.get("duration_in_traffic")
        geom     = r.get("geometry") or r.get("overview_polyline", {}).get("points", "")
        geom_fmt = "polyline string" if isinstance(geom, str) else "GeoJSON object"
        print(f"  {PASS} Distance: {dist_km} km, Duration: {dur_min} min")
        print(f"       Traffic-aware duration: {traffic}")
        print(f"       Geometry format: {geom_fmt}")
        print(f"       Route keys: {list(r.keys())}")
        return {"distance_km": dist_km, "duration_min": dur_min, "geometry": geom, "raw": r}
    else:
        print(f"  {FAIL} No route object found. Full body snippet:")
        print(f"       {json.dumps(body)[:600]}")
        return None

# ---------------------------------------------------------------------------
# Step 5 — Nearby POI (EV charging station near known Chennai location)
# ---------------------------------------------------------------------------
def step5_nearby_poi(token: str) -> dict | None:
    section("Step 5 — Nearby EV charging station POI")
    # Tata Power EV charging at Express Avenue Mall, Chennai (well-known station)
    # approx 13.0612, 80.2648
    url = "https://atlas.mappls.com/api/places/nearby/json"
    params = {
        "keywords":    "EV Charging Station",
        "refLocation": "13.0612,80.2648",
        "radius":      5000,
        "richData":    1,
    }
    # CONFIRMED: OAuth2 bearer token via Authorization header
    headers = {"Authorization": f"Bearer {token}"}

    resp = requests.get(url, params=params, headers=headers, timeout=15)
    print(f"  HTTP {resp.status_code}")
    try:
        body = resp.json()
    except Exception:
        print(f"  {FAIL} Non-JSON: {resp.text[:300]}")
        return None

    save("step5_nearby_poi_ev_station.json", body)

    suggestions = body.get("suggestedLocations") or body.get("results") or []
    if suggestions:
        first = suggestions[0]
        print(f"  {PASS} {len(suggestions)} result(s) returned")
        print(f"       First result name:  {first.get('placeName') or first.get('name')}")
        print(f"       Category:           {first.get('type') or first.get('category')}")
        print(f"       All keys:           {list(first.keys())}")

        # Check for EV-specific fields
        ev_fields = ["connector", "power", "kW", "price", "availability", "operator", "network"]
        found_ev  = [f for f in ev_fields if any(f.lower() in str(k).lower() for k in first.keys())]
        if found_ev:
            print(f"  {PASS} EV-specific fields found: {found_ev}")
        else:
            print(f"  ⚠  No EV-specific fields (connector/power/price) in top result")

        return {"count": len(suggestions), "first": first, "raw": body}
    else:
        print(f"  {FAIL} No POI results. Top-level keys: {list(body.keys())}")
        print(f"       Body snippet: {json.dumps(body)[:500]}")

        # Try alternative category code approach
        print(f"\n  Retrying with category code approach…")
        return step5_retry_category(token)

def step5_retry_category(token: str) -> dict | None:
    """Fallback: try alternate keyword/category strings for EV charging."""
    url = "https://atlas.mappls.com/api/places/nearby/json"
    headers = {"Authorization": f"Bearer {token}"}
    for keyword in ["Electric Vehicle Charging", "EVCS", "Charge Point", "EV Station"]:
        params = {
            "keywords":    keyword,
            "refLocation": "13.0612,80.2648",
            "radius":      5000,
        }
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        try:
            body = resp.json()
        except Exception:
            continue
        results = body.get("suggestedLocations") or body.get("results") or []
        print(f"  Keyword '{keyword}': {len(results)} result(s)  (HTTP {resp.status_code})")
        if results:
            save("step5_nearby_poi_ev_station.json", body)
            return {"count": len(results), "first": results[0], "raw": body}
    return None

# ---------------------------------------------------------------------------
# Step 6 — POI Along Route
# ---------------------------------------------------------------------------
def step6_poi_along_route(token: str, route_data: dict | None) -> None:
    section("Step 6 — POI along the route")

    if not route_data:
        print(f"  ⚠  Skipping — no route geometry from Step 4")
        return

    geom = route_data.get("geometry", "")
    if not geom or not isinstance(geom, str):
        # We need an encoded polyline string for the form field.
        # If Step 4 returned GeoJSON we can't use it here without re-encoding —
        # skip to the segmented fallback in that case.
        print(f"  ⚠  Geometry is not an encoded polyline string — cannot call along_route.")
        print(f"       Falling back to segmented nearby-search strategy…")
        step6_segmented_fallback(token, geom if isinstance(geom, str) else "")
        return

    # CONFIRMED from docs:
    #   POST https://atlas.mappls.com/api/places/along_route   ← underscore, not hyphen
    #   Content-Type: multipart/form-data
    #   Fields:
    #     geometries = "polyline5"   (tells API the encoding precision)
    #     path       = <encoded polyline string>   ← field is "path", NOT "route"
    #   Optional fields (UNVERIFIED — not shown in documented examples):
    #     category / category1  (may replace or supplement keywords)
    #     buffer                (in metres; docs quote 25m default / 1000m max)
    #
    # FIX vs original:
    #   1. URL: along_route (underscore) not along-route (hyphen)
    #   2. Content-Type: multipart/form-data via requests `files=` — NOT json=
    #   3. Field name: "path" not "route"
    #   4. Added "geometries" field with value "polyline5"
    #   5. Removed manually set Content-Type header (requests sets it + boundary automatically)

    url = "https://atlas.mappls.com/api/places/along_route"
    # atlas endpoints authenticate with the OAuth bearer header (confirmed in steps 3
    # and 5). Only the advancedmaps routing host uses the REST key in the path.
    #
    # CONFIRMED: `category` and `buffer` are REQUIRED. Without them the endpoint
    # returns HTTP 400 with a zero-length body regardless of path length — that empty
    # 400 is the whole error message, so it is easy to misread as a payload problem.
    # With them, the full 19,641-char Chennai→Bengaluru polyline is accepted.
    # The response envelope is `suggestedPOIs` (not `suggestedLocations`) and each
    # item keys its identifier as `place_id`, not `eLoc`.
    headers  = {"Authorization": f"Bearer {token}"}
    results  = []
    page, total_pages = 1, 1
    body: dict = {}

    while page <= total_pages:
        resp = requests.post(url, data={
            "geometries": "polyline5",
            "path":       geom,
            "category":   "TRNECS",   # Mappls category code for EV charging
            "buffer":     "1000",     # metres either side of the corridor
            "page":       page,
        }, headers=headers, timeout=40)
        if page == 1:
            print(f"  HTTP {resp.status_code}")
        if resp.status_code != 200:
            print(f"  {FAIL} HTTP {resp.status_code}, body length {len(resp.text)}: "
                  f"{resp.text[:200] or '<empty>'}")
            break
        try:
            body = resp.json()
        except Exception:
            print(f"  {FAIL} Non-JSON: {resp.text[:300]}")
            body = {}
            break
        batch = body.get("suggestedPOIs") or []
        results.extend(batch)
        info = body.get("pageInfo") or {}
        total_pages = min(info.get("totalPages", 1), 10)   # cap page walk
        print(f"  {INFO} page {page}/{total_pages}: {len(batch)} POI(s)")
        page += 1

    save("step6_poi_along_route.json", {"collected": results, "lastPageInfo": body.get("pageInfo")})

    if results:
        # Deduplicate across pages by place_id — the corridor search can repeat POIs.
        unique = {r.get("place_id") or r.get("eLoc"): r for r in results}
        print(f"  {PASS} {len(results)} POI(s) collected, {len(unique)} unique along route")
        first = results[0]
        print(f"       First: {first.get('poi') or first.get('placeName')} "
              f"({first.get('place_id')}) at {first.get('distance')} m")
        print(f"       Item keys: {list(first.keys())}")
        print(f"       Last pageInfo: {body.get('pageInfo')}")
    else:
        print(f"  ⚠  0 results or unrecognised shape. Top-level keys: {list(body.keys())}")
        print(f"\n  Falling back to segmented nearby-search strategy…")
        step6_segmented_fallback(token, geom)

def step6_segmented_fallback(token: str, polyline_str: str) -> None:
    """
    Sample points every ~15 km along the Chennai→Bengaluru polyline
    and run nearby POI searches at each point, deduplicating by eLoc.
    This is the fallback if the along-route endpoint fails or has a
    buffer limit that makes it impractical.
    """
    try:
        import polyline as pl
        coords = pl.decode(polyline_str)
    except ImportError:
        print("  ⚠  'polyline' package not installed — install with: pip install polyline")
        print("       Skipping segmented fallback.")
        return

    if not coords:
        return

    # Sample one point roughly every 150 coords (~15 km at typical density)
    sample_every = max(1, len(coords) // 20)
    sample_points = coords[::sample_every]
    print(f"  Sampling {len(sample_points)} points along route")

    seen = set()
    all_results = []
    url = "https://atlas.mappls.com/api/places/nearby/json"
    headers = {"Authorization": f"Bearer {token}"}

    for i, (lat, lng) in enumerate(sample_points):
        params = {
            "keywords":    "EV Charging Station",
            "refLocation": f"{lat},{lng}",
            "radius":      15000,
        }
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        if resp.status_code != 200:
            continue
        try:
            body = resp.json()
        except Exception:
            continue
        for r in body.get("suggestedLocations") or []:
            uid = r.get("eLoc") or r.get("placeId") or f"{r.get('latitude')},{r.get('longitude')}"
            if uid not in seen:
                seen.add(uid)
                all_results.append(r)

    print(f"  {PASS} Segmented search: {len(all_results)} unique station(s)")
    save("step6_poi_along_route_segmented.json", all_results)

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("\n🔋  ZeonWay — Mappls API Validation Suite")
    mode = "OAuth2 (Cloud App)" if (CLIENT_ID and CLIENT_SECRET) else "Static Web App token"
    print(f"    Auth mode: {mode}")
    print(f"    Output directory: {OUT_DIR}\n")

    token = step1_get_token()
    if not token:
        print("\n❌  Cannot continue without a valid token.")
        print("    Add one of the following to your .env:")
        print("      MAPPLS_ACCESS_TOKEN=<your web app key>          ← single key mode")
        print("      MAPPLS_CLIENT_ID=...  MAPPLS_CLIENT_SECRET=...  ← OAuth2 mode")
        sys.exit(1)

    geo    = step3_geocode(token)
    route  = step4_route(token)
    poi    = step5_nearby_poi(token)
    step6_poi_along_route(token, route)

    section("Summary")
    print(f"  Auth mode:               {mode}")
    print(f"  Token resolved:          Yes ({token[:20]}…)")
    # NOTE: geocode returns eLoc + a structured address but NO latitude/longitude.
    print(f"  Geocode (Chennai):       {'Yes — eLoc ' + str(geo.get('eloc')) + ' (no lat/lng returned)' if geo else 'Failed / shape unknown'}")
    print(f"  Route (CHN→BLR):         {'Yes — ' + str((route or {}).get('distance_km','?')) + ' km' if route else 'Failed'}")
    print(f"  Nearby EV POI:           {'Yes — ' + str((poi or {}).get('count','?')) + ' result(s)' if poi else 'Failed / 0 results'}")
    print(f"\n  Raw responses saved to:  {OUT_DIR}")
    print(f"  Review them to fill in §3 of the implementation plan.\n")

if __name__ == "__main__":
    main()
