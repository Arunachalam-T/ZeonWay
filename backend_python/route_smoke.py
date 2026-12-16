"""Opt-in read-only route smoke test using configured Supabase and Mappls quota."""
import asyncio
import main

async def check():
    assert main.MODE=="live"
    async with main.lifespan(main.app):
        api=main.app.state.providers
        cars=await main.vehicles(api,"true")
        for car in cars:
            if "vitara" in car["model_name"].lower() and "zeta" in car["variant"].lower():
                print(car["model_name"],car["variant"],car["real_world_range_km"])
                trip=main.Trip(evModelId=car["id"],initialSocPct=80,reserveSocPct=15,
                    originLat=16.3067,originLng=80.4365,destinationLat=11.0168,destinationLng=76.9558)
                result=await main.plan(trip,api)
                print(result["status"], result.get("distanceKm"),result.get("destinationSocPct"),
                      [s["stationName"] for s in result["stops"]])
                if result["status"]!="ok":
                    print(result["warnings"])
                return
        print("No matching vehicle")
if __name__=="__main__":
    asyncio.run(check())
