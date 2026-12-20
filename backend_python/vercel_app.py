"""Vercel entry point for the API, with the UI served by the Next.js service."""

import os
from pathlib import Path

from hosted import configure


os.environ.setdefault("ZEONWAY_MODE", "live")
if not os.getenv("FRONTEND_URL"):
    host = os.getenv("VERCEL_PROJECT_PRODUCTION_URL") or os.getenv("VERCEL_URL")
    if host:
        os.environ["FRONTEND_URL"] = "https://" + host
os.environ["ZEON_CATALOG_PATH"] = str(Path(__file__).with_name("india.json"))
configure(os.environ)

from main import app
