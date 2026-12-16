"""Opt-in browser test. Uses Mappls quota in mappls mode."""
import os
import re
from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": 1280, "height": 820})
    page.goto("http://127.0.0.1:3001")
    page.locator("#email").fill(os.environ["ZEON_TEST_EMAIL"])
    page.locator("#password").fill(os.environ["ZEON_TEST_PASSWORD"])
    page.locator("button[type=submit]").click()
    expect(page.get_by_text("Mappls roads · synthetic", exact=False)).to_be_visible()
    expect(page.locator(".zeon-pin")).to_have_count(2, timeout=18000)
    assert page.locator("#mappls-map").bounding_box()["height"] > 600
    page.locator("#origin").fill("Chennai Central")
    page.get_by_role("button", name=re.compile("Chennai Central")).first.click(timeout=12000)
    page.get_by_role("button", name="Optimize Route").click()
    expect(page.get_by_text("Destination charge", exact=False)).to_be_visible(timeout=25000)
    expect(page.locator(".zeon-pin")).to_have_count(4)
    page.wait_for_timeout(1600)
    print("Map, place search and two charging pins verified", flush=True)
    page.get_by_role("button", name="Set start").click()
    page.mouse.click(732, 363)
    expect(page.locator("#origin")).to_have_value(re.compile(r"^-?\d+\.\d+, -?\d+\.\d+$"))
    expect(page.locator("section")).to_have_count(0)
    page.mouse.click(911, 400)
    expect(page.locator("#destination")).to_have_value(re.compile(r"^-?\d+\.\d+, -?\d+\.\d+$"))
    original = page.locator("#origin").input_value()
    page.get_by_role("button", name="Swap locations").click()
    expect(page.locator("#destination")).to_have_value(original)
    print("Click selection, stale route removal and swap verified", flush=True)
    browser.close()
