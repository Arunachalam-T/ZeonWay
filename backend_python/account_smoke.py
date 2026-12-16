"""Local UI checks. Intercept account writes before any request can leave Chromium."""
from playwright.sync_api import sync_playwright, expect

origin = "http://127.0.0.1:3001"
api = "http://127.0.0.1:3000"
identity = {"email":"driver@example.test","expiresIn":3600}
signed_in = False
saved = []


def trips(route):
    if route.request.method=="GET":
        return route.fulfill(json=saved)
    if route.request.url.endswith("/remove"):
        saved.clear()
        return route.fulfill(json={"removed":True})
    saved.append(dict(route.request.post_data_json,id="fixture"))
    return route.fulfill(json={"id":"fixture"})


def respond(route):
    global signed_in
    action = route.request.url.split("/")[-1]
    if action=="providers":
        return route.fulfill(json={"google":False})
    if action=="profile":
        return route.fulfill(json=route.request.post_data_json)
    if action=="flow":
        return route.fulfill(json={"kind":"recover"})
    if action in ("recover","reset"):
        return route.fulfill(json={"message":"Recovery test completed"})
    if action == "signup":
        return route.fulfill(json={"message":"Check your inbox for a confirmation link."})
    if action == "login":
        signed_in = True
    if action == "logout":
        signed_in = False
        return route.fulfill(json={"signedOut":True})
    return route.fulfill(status=200 if signed_in else 401, json=identity if signed_in else {})


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width":1366,"height":820})
    page.route(api+"/api/v1/auth/**",respond)
    page.set_default_timeout(5000)
    page.route(api+"/api/v1/map**",lambda r:r.abort())
    page.route(api+"/api/v1/saved-trips**",trips)
    page.route(api+"/api/v1/stations/nearby?*",lambda r:r.fulfill(json=[
        dict(id="abc",name="Station One",distanceKm=1.2,latitude=13.09,longitude=80.28,
             station_connectors=[dict(connector_type="CCS2",power_kw=50)])]))
    charges=[]
    def plan(route):
        charge=route.request.post_data_json["initialSocPct"]
        charges.append(charge)
        return route.fulfill(json=dict(mode="live",status="ok",
            warnings=[],distanceKm=218,totalMinutes=210,drivingMinutes=190,chargingMinutes=20,
            destinationSocPct=15,routePath=[],stops=[dict(stationId="fixture",stationName="Test charger",
            distanceKm=11.3,arrivalSocPct=charge-3.3,latitude=11,longitude=77,targetSocPct=80,
            estimatedChargingMinutes=20)]))
    page.route(api+"/api/v1/trips/plan",plan)
    page.route(api+"/api/v1/vehicles/grouped",lambda r:r.fulfill(json={"Test":[
        {"id":"test","model_name":"Test","variant":"EV","real_world_range_km":300}]}))
    page.route("https://**",lambda r:r.abort())
    page.goto(origin+"/login")
    expect(page.locator("#email")).to_be_visible()
    page.wait_for_timeout(550)
    page.screenshot(path=".venv/entry-test.png")
    page.get_by_text("Forgot password?").click()
    page.locator("input[name=email]").fill(identity["email"])
    page.get_by_text("Send reset link").click()
    expect(page.get_by_role("status")).to_contain_text("Recovery")
    page.goto(origin+"/?code=mockcode")
    page.locator("input[name=password]").fill("Mock password only")
    page.locator("input[name=repeat]").fill("Mock password only")
    page.get_by_text("Update password").click()
    expect(page.locator("#email")).to_be_visible()
    assert "mockcode" not in page.url
    page.get_by_role("link",name="Create account",exact=True).click()
    expect(page.get_by_role("heading",name="Create your account")).to_be_visible()
    page.set_viewport_size({"width":390,"height":844})
    page.locator("#email").fill(identity["email"])
    page.locator("#password").fill("Mock password only")
    page.locator("#repeat").fill("Different password")
    page.locator("button[type=submit]").click()
    expect(page.get_by_role("alert").filter(has_text="match")).to_be_visible()
    page.locator("#repeat").fill("Mock password only")
    page.locator("button[type=submit]").click()
    expect(page.get_by_role("status")).to_contain_text("inbox")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator("nav").get_by_text("Sign in").click()
    expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
    page.locator("#email").fill(identity["email"])
    page.locator("#password").fill("Mock password only")
    page.locator("button[type=submit]").click()
    expect(page.locator("select option").last).to_contain_text("Test",timeout=10000)
    page.locator(".battery").first.press("ArrowRight")
    expect(page.locator("#charge-number")).to_have_value("81")
    page.locator("select").select_option("test")
    page.get_by_text("Nearby chargers").click()
    page.get_by_text("Near start",exact=True).click()
    page.get_by_text("Station One",exact=False).click()
    expect(page.get_by_text("CCS2 50 kW",exact=False)).to_be_visible()
    page.get_by_text("Overview",exact=True).click()
    page.get_by_text("Clear chargers").click()
    page.get_by_text("Optimize Route",exact=True).click()
    page.get_by_text("Save trip",exact=True).click()
    expect(page.get_by_text("Trip saved")).to_be_visible()
    page.locator("#charge-number").fill("60")
    expect(page.locator("section[aria-live]")).to_contain_text("56.7%")
    page.get_by_label("Initial charge slider").fill("50")
    expect(page.locator("section[aria-live]")).to_contain_text("46.7%")
    assert charges==[81,60,50]
    page.locator("#charge-number").fill("90")
    page.get_by_text("Saved trips",exact=True).click()
    page.get_by_text("Open trip").click()
    expect(page.locator("#charge-number")).to_have_value("81")
    page.get_by_text("Saved trips",exact=True).click()
    page.once("dialog",lambda dialog:dialog.accept())
    page.get_by_text("Remove",exact=True).click()
    expect(page.locator("dialog")).to_contain_text("Plan a route")
    page.get_by_text("Close",exact=True).click()
    page.locator(".account-menu summary").click()
    page.get_by_text("Edit profile",exact=True).first.click()
    page.locator("dialog input").fill("Driver")
    page.get_by_text("Save changes").click()
    expect(page.locator(".account-menu summary")).to_contain_text("Driver")
    page.locator(".account-menu summary").click()
    page.get_by_text("Sign out",exact=True).click()
    expect(page.locator("#email")).to_be_visible()
    browser.close()
    print("Account UI checks passed")
