"""Exercise the hosted build with throwaway configuration, never real accounts."""
import os

from playwright.sync_api import sync_playwright, expect

origin="http://127.0.0.1:10000"
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    page=browser.new_page(reduced_motion="reduce")
    client=page.request
    ready=client.get(origin+"/ready").json()
    assert ready["mode"]=="live" and ready["stations"]>0
    if expected_revision := os.getenv("GITHUB_SHA"):
        assert ready["revision"]==expected_revision
    for endpoint in ("vehicles/grouped","saved-trips","auth/session"):
        assert client.get(origin+"/api/v1/"+endpoint).status==401
    assert client.post(origin+"/api/v1/auth/login",data={"email":"x@example.test","password":"test"}).status==403
    for path in ("/.env","/main.py","/ocm_catalog.json"):
        assert client.get(origin+path).status==404
    page.route("https://**",lambda r:r.abort())
    page.route(origin+"/api/v1/auth/providers",lambda r:r.fulfill(json={"google":False}))
    for path in ("/","/login","/signup"):
        response=page.goto(origin+path)
        assert response.ok and response.headers["x-frame-options"]=="DENY"
        expect(page.locator("#email")).to_be_visible()
    page.locator("nav").get_by_text("Sign in").click()
    expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
    page.route(origin+"/api/v1/auth/resend",lambda r:r.fulfill(json={"message":"Check your inbox for the latest link."}))
    page.get_by_role("button",name="Resend confirmation email").click()
    page.get_by_role("textbox",name="Email address").fill("demo@example.test")
    page.get_by_role("button",name="Send confirmation link").click()
    expect(page.get_by_role("status")).to_have_text("Check your inbox for the latest link.")
    page.goto(origin+"/login")
    page.route(origin+"/api/v1/auth/session",lambda r:r.fulfill(json={"email":"demo@example.test","expiresIn":600}))
    page.route(origin+"/api/v1/vehicles/grouped",lambda r:r.fulfill(json={"Test":[dict(id="test",model_name="Demo",variant="X",real_world_range_km=300)]}))
    page.route(origin+"/api/v1/map?*",lambda r:r.abort())
    page.route(origin+"/api/v1/trips/plan",lambda r:r.fulfill(json=dict(mode="live",status="ok",warnings=[],
        distanceKm=100,totalMinutes=90,drivingMinutes=90,chargingMinutes=0,destinationSocPct=42,routePath=[],stops=[])))
    page.goto(origin)
    page.locator("select").select_option("test")
    page.get_by_text("Optimize Route",exact=True).click()
    expect(page.get_by_text("No charging needed")).to_be_visible()
    browser.close()
    print("Hosted UI, origin checks, route rendering and anonymous access checks passed")
