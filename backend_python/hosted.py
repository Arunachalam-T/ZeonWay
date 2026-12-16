"""Production entry point. One HTTPS origin serves the exported UI and FastAPI."""
import os
import re
from pathlib import Path
from fastapi import Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def configure(env):
    origin = env.get("FRONTEND_URL") or env.get("RENDER_EXTERNAL_URL", "")
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+", origin):
        raise RuntimeError("Set the canonical HTTPS origin without a trailing slash")
    if env.get("ZEONWAY_MODE") != "live":
        raise RuntimeError("Hosted deployments require live mode")
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+", env.get("SUPABASE_URL","")):
        raise RuntimeError("Set the Supabase HTTPS project URL")
    for name in ("SUPABASE_ANON_KEY","MAPPLS_REST_KEY","MAPPLS_CLIENT_ID","MAPPLS_CLIENT_SECRET"):
        if not env.get(name,"").strip():
            raise RuntimeError(f"Missing {name}")
        if env.get("NEXT_PUBLIC_MAPPLS_WEB_ACCESS_TOKEN")==env[name]:
            raise RuntimeError("Do not reuse a server credential in the web SDK")
    env["FRONTEND_URL"]=origin
    env["ZEON_TRIP_STORE"]="supabase"


def create_app():
    configure(os.environ)
    from main import app, CATALOG
    root=Path(os.environ.get("ZEON_WEB_ROOT",Path(__file__).with_name("web")))
    for name in ("index.html","login.html","signup.html"):
        if not (root/name).is_file():
            raise RuntimeError("Missing frontend export")
    if not CATALOG.is_file():
        raise RuntimeError("Missing India station snapshot")

    @app.middleware("http")
    async def headers(request, call_next):
        response=await call_next(request)
        response.headers["Strict-Transport-Security"]="max-age=31536000"
        response.headers["Content-Security-Policy"]="frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'"
        response.headers["X-Frame-Options"]="DENY"
        response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"]="camera=(), microphone=(), payment=()"
        if request.url.path.startswith("/_next/static/") and response.status_code==200:
            response.headers["Cache-Control"]="public, max-age=31536000, immutable"
        return response

    @app.get("/ready",include_in_schema=False)
    async def ready():
        from fastapi import HTTPException
        data=app.state.catalog or {}
        if data.get("country")!="IN" or not data.get("stations"):
            raise HTTPException(503,"Station catalog unavailable")
        return {"status":"ok","mode":"live","revision":os.getenv("RENDER_GIT_COMMIT") or os.getenv("ZEONWAY_REVISION","local"),
                "stations":len(data["stations"])}

    @app.get("/login",include_in_schema=False)
    @app.get("/signup",include_in_schema=False)
    async def entry(request: Request):
        return FileResponse(root/(request.url.path.strip("/")+".html"))

    app.mount("/",StaticFiles(directory=root,html=True),name="web")
    return app
