"""Deploy a tested Docker image or verify a Vercel production release."""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request


def release(hook,origin,sha,image):
    if not re.fullmatch(r"https://api\.render\.com/deploy/srv-[a-z0-9-]+\?key=[A-Za-z0-9_-]+",hook):
        raise SystemExit("Set RENDER_DEPLOY_HOOK to the unmodified service deploy hook")
    if not re.fullmatch(r"https://[a-z0-9-]+\.onrender\.com",origin):
        raise SystemExit("Expected the HTTPS Render URL without a trailing slash")
    if not re.fullmatch("[0-9a-f]{40}",sha):
        raise SystemExit("Invalid commit")
    if not re.fullmatch(r"docker\.io/[a-z0-9][a-z0-9_-]*/zeonway@sha256:[0-9a-f]{64}", image):
        raise SystemExit("Expected the published Docker Hub image digest. Check the publish step.")
    image_query = urllib.parse.urlencode({"imgURL": image})
    try:
        with urllib.request.urlopen(f"{hook}&{image_query}",data=b"",timeout=25) as response:
            if not 200 <= response.status < 300:
                raise SystemExit("Deploy hook rejected")
    except OSError:
        raise SystemExit("Deploy hook request failed. Check the Render dashboard.") from None
    verify_deployment(origin,sha)


def verify_deployment(origin,sha):
    if not re.fullmatch(r"https://[a-z0-9][a-z0-9.-]*\.(?:onrender\.com|vercel\.app)",origin):
        raise SystemExit("Expected the HTTPS production URL without a trailing slash")
    if not re.fullmatch("[0-9a-f]{40}",sha):
        raise SystemExit("Invalid commit")
    for _ in range(60):
        time.sleep(15)
        try:
            with urllib.request.urlopen(origin+"/ready",timeout=8) as response:
                data=json.load(response)
            if (data.get("revision")!=sha or data.get("mode")!="live"
                    or data.get("status")!="ok" or not data.get("stations")):
                continue
            with urllib.request.urlopen(origin+"/login",timeout=8) as login:
                if login.headers.get("X-Frame-Options")!="DENY":
                    raise SystemExit("Missing security headers")
            try:
                urllib.request.urlopen(origin+"/api/v1/saved-trips",timeout=8).close()
            except urllib.error.HTTPError as exc:
                if exc.code==401:
                    print("Verified live revision",sha)
                    return
                raise
            raise SystemExit("Anonymous access check failed")
        except (OSError,ValueError):
            continue
    raise SystemExit("Could not confirm deployed commit. Check deployment events and roll back if needed.")


if __name__=="__main__":
    if "ZEON_VERCEL_URL" in os.environ:
        verify_deployment(os.environ["ZEON_VERCEL_URL"],os.environ["GITHUB_SHA"])
    else:
        release(os.environ["RENDER_DEPLOY_HOOK"],os.environ["RENDER_URL"],os.environ["GITHUB_SHA"],os.environ["ZEONWAY_IMAGE"])
