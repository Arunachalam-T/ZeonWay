"""Read-only Mappls/Supabase regression check. Uses provider quota."""
import asyncio
import main


async def check():
    assert main.MODE == "live"
    async with main.lifespan(main.app):
        api = main.app.state.providers
        car = next(c for c in await main.vehicles(api,"true")
                   if "vitara" in c["model_name"].lower() and "zeta" in c["variant"].lower())
        print(car["variant"], car["real_world_range_km"],car["connector_type"])
        endpoints = {}
        for key,city in [("originPin","Coimbatore"),("destinationPin","Madurai")]:
            places = await main.places(api,city)
            print(places[:2])
            endpoints[key] = places[0]["pin"]
        for soc in (60,50):
            t = main.Trip(evModelId=car["id"],initialSocPct=soc,reserveSocPct=15,optimizationMode="speed",**endpoints)
            r = await main.plan(t,api)
            print(soc,r["status"],r.get("distanceKm"),[(s["stationName"],s["distanceKm"],s["arrivalSocPct"]) for s in r["stops"]],r["warnings"][:2])
            assert r["status"]=="ok" and r["stops"]
            assert all(s["arrivalSocPct"]>=15-1e-8 for s in r["stops"])
            assert r["destinationSocPct"]>=15-1e-8


if __name__=="__main__":
    asyncio.run(check())
