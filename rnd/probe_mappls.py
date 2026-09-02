"""
ZeonWay — Mappls connectivity & auth diagnostic.

Answers one question: is the Mappls integration failing because of the network,
the request shape, or missing credentials?

Run:  .venv/Scripts/python.exe rnd/probe_mappls.py
"""

import io
import json
import os
import socket
import ssl
import sys
from pathlib import Path

# Force UTF-8 output on Windows (prevents cp1252 UnicodeEncodeError for glyphs).
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

OUT_DIR = ROOT / "rnd-responses"
OUT_DIR.mkdir(exist_ok=True)

CLIENT_ID     = os.getenv("MAPPLS_CLIENT_ID")
CLIENT_SECRET = os.getenv("MAPPLS_CLIENT_SECRET")
STATIC_TOKEN  = os.getenv("MAPPLS_WEB_ACCESS_TOKEN") or os.getenv("MAPPLS_ACCESS_TOKEN")

PASS, FAIL, WARN, INFO = "✔", "✘", "⚠", "→"
HOSTS = ["outpost.mappls.com", "atlas.mappls.com", "route.mappls.com"]

report: dict = {"hosts": {}, "checks": {}}


def section(title: str) -> None:
    print(f"\n{'=' * 62}\n  {title}\n{'=' * 62}")


def safe_json(resp: requests.Response):
    try:
        return resp.json()
    except Exception:
        return {"_non_json_body": resp.text[:600]}


def check_hosts() -> None:
    section("A — Network reachability (DNS + TLS)")
    for host in HOSTS:
        entry: dict = {}
        try:
            entry["ip"] = socket.gethostbyname(host)
            with socket.create_connection((host, 443), timeout=8) as sock:
                ctx = ssl.create_default_context()
                with ctx.wrap_socket(sock, server_hostname=host) as tls:
                    entry["tls"] = tls.version()
            print(f"  {PASS} {host:22} {entry['ip']:16} TLS {entry['tls']}")
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
            print(f"  {FAIL} {host:22} {entry['error']}")
        report["hosts"][host] = entry


def check_oauth() -> None:
    """Does the token endpoint exist and reject bad creds the documented way?"""
    section("B — OAuth2 token endpoint contract (dummy credentials)")
    try:
        resp = requests.post(
            "https://outpost.mappls.com/api/security/oauth/token",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type":    "client_credentials",
                "client_id":     "zeonway-probe-invalid",
                "client_secret": "zeonway-probe-invalid",
            },
            timeout=15,
        )
    except Exception as exc:
        print(f"  {FAIL} request failed: {type(exc).__name__}: {exc}")
        report["checks"]["oauth_dummy"] = {"error": str(exc)}
        return

    body = safe_json(resp)
    report["checks"]["oauth_dummy"] = {"status": resp.status_code, "body": body}
    print(f"  HTTP {resp.status_code}")
    print(f"  Body: {json.dumps(body)[:400]}")
    if resp.status_code in (400, 401):
        print(f"  {PASS} Endpoint live and rejecting invalid credentials as expected.")
        print(f"       Request shape is correct — only real credentials are missing.")
    elif resp.status_code == 200:
        print(f"  {WARN} Unexpected 200 for dummy credentials — inspect body above.")
    else:
        print(f"  {WARN} Unexpected status — endpoint or contract may have changed.")


def check_atlas_unauth() -> None:
    section("C — Atlas geocode with an invalid token")
    try:
        resp = requests.get(
            "https://atlas.mappls.com/api/places/geocode",
            params={"address": "Chennai", "itemCount": 1},
            headers={"Authorization": "Bearer zeonway-probe-invalid"},
            timeout=15,
        )
    except Exception as exc:
        print(f"  {FAIL} request failed: {type(exc).__name__}: {exc}")
        report["checks"]["atlas_unauth"] = {"error": str(exc)}
        return

    body = safe_json(resp)
    report["checks"]["atlas_unauth"] = {"status": resp.status_code, "body": body}
    print(f"  HTTP {resp.status_code}")
    print(f"  Body: {json.dumps(body)[:300]}")
    if resp.status_code in (401, 403):
        print(f"  {PASS} Endpoint live and enforcing auth — behaves as documented.")
    else:
        print(f"  {WARN} Unexpected status for an invalid token.")


def main() -> None:
    print("\nZeonWay — Mappls diagnostic probe")
    creds = []
    if CLIENT_ID and CLIENT_SECRET:
        creds.append("OAuth2 client_id/secret")
    if STATIC_TOKEN:
        creds.append("static web token")
    print(f"    Credentials found in .env: {', '.join(creds) if creds else 'NONE'}")

    check_hosts()
    check_oauth()
    check_atlas_unauth()

    section("Verdict")
    net_ok = all("error" not in v for v in report["hosts"].values())
    print(f"  Network to Mappls hosts: {'reachable' if net_ok else 'PROBLEM — see section A'}")
    print(f"  Credentials in .env:     {', '.join(creds) if creds else 'NONE — cannot pull real data'}")
    if not creds:
        print(f"\n  {INFO} Next step: copy .env.example to .env and fill in either")
        print(f"     MAPPLS_CLIENT_ID + MAPPLS_CLIENT_SECRET  (server-side, preferred), or")
        print(f"     MAPPLS_WEB_ACCESS_TOKEN                  (domain-restricted web key).")
        print(f"     Then run: .venv/Scripts/python.exe rnd/validate_mappls.py")

    path = OUT_DIR / "probe_diagnostic.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n  {INFO} Full diagnostic saved → {path}\n")


if __name__ == "__main__":
    main()
