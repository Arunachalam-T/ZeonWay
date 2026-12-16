import asyncio
import logging
import os
import time
from math import isfinite
from urllib.parse import quote

import httpx
from fastapi import HTTPException

logging.getLogger("httpx").setLevel(logging.WARNING)
COLUMNS = ("id,name,operator_name,latitude,longitude,address,city,state,status,"
           "station_connectors(connector_type,charging_type,power_kw,connector_count,available_count),"
           "station_prices(price_per_kwh,currency,pricing_type,price_confidence)")


def setting(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise HTTPException(503, f"Missing {name}")
    return value


def positive(value) -> float:
    try:
        n = float(value)
        if isfinite(n) and n > 0:
            return n
    except (TypeError, ValueError):
        pass
    raise HTTPException(502, "Missing or invalid provider measurement")


class Providers:
    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.lock = asyncio.Lock()
        self.expiry = 0
        self.token = ""

    async def request(self, url: str, method="GET", **kwargs):
        for attempt in range(2):
            try:
                response = await self.client.request(method, url, **kwargs)
                if response.status_code == 429:
                    raise HTTPException(429, "Provider busy. Try again later.")
                if response.is_success:
                    return response.json()
                if response.status_code < 500:
                    break
            except httpx.TimeoutException:
                if attempt:
                    raise HTTPException(504, "Provider timed out")
            except httpx.HTTPError:
                pass
            except ValueError:
                break
            if not attempt:
                await asyncio.sleep(.15)
        raise HTTPException(502, "Provider request failed")

    async def db(self, table: str, params: dict | list) -> list:
        rows = await self.request(setting("SUPABASE_URL").rstrip("/") + "/rest/v1/" + table,
                                  params=params, headers={"apikey": setting("SUPABASE_ANON_KEY")})
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise HTTPException(502, "Invalid database response")
        return rows

    async def bearer(self) -> str:
        async with self.lock:
            now = time.monotonic()
            if now >= self.expiry:
                data = await self.request("https://outpost.mappls.com/api/security/oauth/token",
                                          "POST", data=dict(grant_type="client_credentials",
                                          client_id=setting("MAPPLS_CLIENT_ID"),
                                          client_secret=setting("MAPPLS_CLIENT_SECRET")))
                if not isinstance(data, dict) or not isinstance(data.get("access_token"), str) or not data["access_token"]:
                    raise HTTPException(502, "Invalid OAuth response")
                ttl = positive(data.get("expires_in", 86400))
                self.token = data["access_token"]
                self.expiry = now + min(ttl * .9, 86100)
            return self.token

    async def route(self, coordinates: str) -> tuple[float, float, list, list]:
        key = quote(setting("MAPPLS_REST_KEY"), safe="")
        data = await self.request(
            f"https://apis.mappls.com/advancedmaps/v1/{key}/route_adv/driving/{coordinates}",
            params={"geometries": "polyline", "overview": "full", "steps": "false", "alternatives": "false"})
        try:
            route = data["routes"][0]
            path = decode_route(route.get("geometry") or "")
            legs = [positive(leg["distance"])/1000 for leg in route.get("legs", [])]
            return positive(route["distance"]) / 1000, positive(route["duration"]) / 60, path, legs
        except (KeyError, IndexError, TypeError):
            raise HTTPException(502, "No usable Mappls route")


def decode_route(encoded: str) -> list[tuple[float, float]]:
    """Decode Mappls polyline5 to ordered (latitude, longitude) pairs."""
    if not isinstance(encoded, str) or len(encoded) > 500000:
        raise HTTPException(502, "Invalid route geometry")
    points = []
    coord = [0, 0]
    axis = shift = value = 0
    for char in encoded:
        part = ord(char) - 63
        if not 0 <= part <= 63 or shift > 30:
            raise HTTPException(502, "Invalid route geometry")
        value |= (part & 31) << shift
        if part >= 32:
            shift += 5
            continue
        coord[axis] += ~(value >> 1) if value & 1 else value >> 1
        shift = value = 0
        axis ^= 1
        if not axis:
            lat, lng = coord[0]/100000, coord[1]/100000
            if abs(lat) > 90 or abs(lng) > 180 or len(points) >= 60000:
                raise HTTPException(502, "Route geometry out of bounds")
            points.append((lat, lng))
    if shift or axis:
        raise HTTPException(502, "Truncated route geometry")
    return points
