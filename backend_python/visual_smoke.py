"""Run against the local production frontend. No provider or account writes."""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    browser=pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
    page=browser.new_page(viewport={"width":1366,"height":820})
    page.set_default_timeout(16000)
    api="http://127.0.0.1:3000/api/v1/"
    url="http://127.0.0.1:3001"
    errors=[]
    page.on("pageerror",lambda e:errors.append(e.name))
    page.route("https://**",lambda r:r.abort())
    page.route(api+"**",lambda r:r.fulfill(status=401,json={}))
    for path in ("/","/login"):
        page.goto(url+path)
        page.locator(".drive-stage canvas").wait_for()
        page.wait_for_timeout(1100)
        page.get_by_text("Pause drive").click()
        page.wait_for_timeout(300)
        page.screenshot(path=".venv/drive.png")
        page.get_by_text("Resume drive").click()
    page.emulate_media(reduced_motion="reduce")
    expect(page.locator(".drive-stage")).to_have_count(0)
    page.set_viewport_size({"width":390,"height":844})
    page.emulate_media(reduced_motion="no-preference")
    expect(page.locator(".drive-stage")).to_have_count(0)
    page.route(api+"auth/session",lambda r:r.fulfill(json=dict(email="driver@example.test",expiresIn=3600)))
    page.route(api+"vehicles/grouped",lambda r:r.fulfill(json={"Test":[dict(id="test",model_name="EV",variant="X",real_world_range_km=300)]}))
    page.route(api+"trips/plan",lambda r:r.fulfill(json=dict(mode="live",status="ok",warnings=[],
        distanceKm=218,totalMinutes=240,drivingMinutes=220,chargingMinutes=20,destinationSocPct=15,
        routePath=[[11.01,76.96],[10.94,77.2],[10.67,77.34],[10.6,77.5],[10.43,77.57],[10.3,77.9],[9.93,78.12]],
        stops=[dict(stationId="1",stationName="Test stop",latitude=10.6,longitude=77.5,
        distanceKm=100,arrivalSocPct=25,targetSocPct=70,estimatedChargingMinutes=20)])))
    page.goto(url)
    page.locator("select").select_option("test")
    page.locator("#charge-number").fill("50")
    expect(page.get_by_role("meter")).to_have_attribute("aria-valuenow","50")
    page.get_by_text("Optimize Route",exact=True).click()
    expect(page.get_by_text("Test stop",exact=False)).to_be_visible()
    expect(page.get_by_role("button",name="3D route")).to_have_count(0)
    page.get_by_text("Show on map",exact=True).click()
    page.get_by_text("Overview",exact=True).click()
    expect(page.get_by_text("Save trip",exact=True)).to_be_visible()
    assert not errors,errors
    print("Drive, motion preferences, battery and map controls passed")
    browser.close()
