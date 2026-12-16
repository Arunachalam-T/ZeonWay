"""Trigger a tested main commit and verify it served. Never print the secret URL."""
import json
import os
import re
import time
import urllib.error
import urllib.request


def release(hook,origin,sha):
    if not re.fullmatch(r"https://api\.render\.com/deploy/srv-[a-z0-9-]+\?key=[A-Za-z0-9_-]+",hook):
        raise SystemExit("Set RENDER_DEPLOY_HOOK to the unmodified service deploy hook")
    if not re.fullmatch(r"https://[a-z0-9-]+\.onrender\.com",origin):
        raise SystemExit("Expected the HTTPS Render URL without a trailing slash")
    if not re.fullmatch("[0-9a-f]{40}",sha):
        raise SystemExit("Invalid commit")
    try:
        with urllib.request.urlopen(hook+"&ref="+sha,data=b"",timeout=25) as response:
            if not 200 <= response.status < 300:
                raise SystemExit("Deploy hook rejected")
    except OSError:
        raise SystemExit("Deploy hook request failed. Check the Render dashboard.") from None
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
    raise SystemExit("Could not confirm deployed commit. Check Render events and roll back if needed.")


if __name__=="__main__":
    release(os.environ["RENDER_DEPLOY_HOOK"],os.environ["RENDER_URL"],os.environ["GITHUB_SHA"])
