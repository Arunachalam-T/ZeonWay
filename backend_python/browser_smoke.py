"""Optional smoke test against local offline servers only."""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.goto("http://127.0.0.1:3001")
    expect(page.get_by_text("Offline demo", exact=True)).to_be_visible()
    page.locator("select").select_option(index=1)
    button = page.get_by_role("button", name="Optimize Route")
    button.click()
    expect(page.get_by_text("Destination charge", exact=False)).to_be_visible()
    print(page.locator("section").inner_text().encode("ascii", "replace").decode())
    page.get_by_label("Initial charge %").fill("10")
    button.click()
    expect(page.get_by_text("No feasible", exact=False)).to_be_visible()
    page.get_by_label("Initial charge %").fill("80")
    page.get_by_placeholder("Latitude, longitude").last.fill("13.1,80.26")
    button.click()
    expect(page.get_by_text("No charging needed")).to_be_visible()
    page.get_by_placeholder("Latitude, longitude").last.fill("94,80")
    button.click()
    expect(page.get_by_role("alert").filter(has_text="Check coordinates")).to_be_visible()
    browser.close()
