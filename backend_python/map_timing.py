"""Cold browser measurements. --live consumes SDK quota, --image uses a real Mappls still."""
import asyncio
import sys
from urllib.parse import parse_qs, urlsplit
from playwright.async_api import async_playwright, expect
import main


async def measure():
    live = "--live" in sys.argv
    async with main.lifespan(main.app), async_playwright() as pw:
        browser = await pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
        page = await browser.new_page()
        api = "http://127.0.0.1:3000/api/v1/"
        async def preview(route):
            if "--image" in sys.argv:
                query = parse_qs(urlsplit(route.request.url).query)
                image = await main.base_map(float(query["lat"][0]), float(query["lng"][0]),
                                            main.app.state.providers, int(query["zoom"][0]))
                await route.fulfill(content_type="image/png",body=image.body)
            else:
                await route.fulfill(content_type="image/svg+xml",body='<svg xmlns="http://www.w3.org/2000/svg" width="960" height="800"/>')
        await page.route(api+"auth/session",lambda r:r.fulfill(json=dict(email="test@example.test",expiresIn=600)))
        await page.route(api+"vehicles/grouped",lambda r:r.fulfill(json={}))
        await page.route(api+"map?*",preview)
        if not live:
            await page.route("https://**",lambda r:r.fulfill(content_type="text/javascript",
                             body="window.mappls={Map:class {addListener(){} remove(){}}}"))
        await page.goto("http://127.0.0.1:3001/",wait_until="domcontentloaded")
        if not live:
            await page.wait_for_selector("svg[aria-label='Route overview'] image",timeout=18000)
            print("Preview requested ms",round(await page.evaluate("performance.now()")))
            await expect(page.get_by_text("drag to pan",exact=False)).to_be_visible(timeout=14000)
            print("Preview loaded ms",round(await page.evaluate("performance.now()")))
            await page.locator("svg[aria-label='Route overview']").click()
            await expect(page.locator("#origin")).not_to_have_value("Chennai")
            print("Preview point selection passed")
        else:
            await page.wait_for_selector(".zeon-pin",timeout=20000)
            print("Vector pins ms",round(await page.evaluate("performance.now()")))
            print("SDK request timing ms",await page.evaluate("""performance.getEntriesByType('resource')
                .filter(r=>r.name.includes('map_sdk')).map(r=>[Math.round(r.startTime),Math.round(r.duration)])"""))
        await browser.close()


if __name__=="__main__":
    asyncio.run(measure())
