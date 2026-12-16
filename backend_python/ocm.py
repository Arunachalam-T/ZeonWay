"""Refresh a local snapshot of openly licensed Indian charger listings."""
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

CATALOG = Path(__file__).with_name("ocm_catalog.json")
MAX_RESULTS = 10000
QUERY = dict(countrycode="IN", opendata="true", maxresults=MAX_RESULTS,
             output="json", verbose="false")
PLUGS = {(33, 30): "CCS2", (2, 30): "CHAdeMO", (1040, 30): "GB/T",
         (25, 20): "Type 2", (1036, 20): "Type 2", (1036, 10): "Type 2"}
LICENSES = {
    "Open Charge Map Contributors": "Licensed under Creative Commons Attribution 4.0 International (CC BY 4.0)",
    **{name: "Licensed under CC0 by data sharing agreement"
       for name in ("Salzer Electronics Limited", "ChargeX", "EVee Buddy", "FLASH HUB")},
}


def normalize(records: list) -> list:
    rows = {}
    for site in records:
        provider = site.get("DataProvider") or {}
        source = provider.get("Title")
        address = site.get("AddressInfo") or {}
        if (source not in LICENSES or provider.get("License") != LICENSES[source]
                or provider.get("IsOpenDataLicensed") is not True
                or site.get("UsageTypeID") not in (1, 4, 5) or site.get("StatusTypeID") != 50
                or not site.get("ID") or not address.get("Title")):
            continue
        lat, lng = address.get("Latitude"), address.get("Longitude")
        if not (isinstance(lat, (float, int)) and isinstance(lng, (float, int))
                and address.get("CountryID") == 106
                and 6 <= lat <= 38 and 68 <= lng <= 98):
            continue
        connectors = []
        for c in site.get("Connections") or []:
            plug = PLUGS.get((c.get("ConnectionTypeID"), c.get("CurrentTypeID")))
            power = c.get("PowerKW")
            if (plug and c.get("StatusTypeID") == 50 and isinstance(power, (int, float))
                    and math.isfinite(power) and power > 0 and c.get("Quantity") != 0):
                connectors.append(dict(connector_type=plug, power_kw=power,
                                       charging_type="DC" if c["CurrentTypeID"] == 30 else "AC"))
        if connectors:
            key = f"ocm-{site['ID']}"
            rows[key] = dict(id=key, name=address["Title"], latitude=lat, longitude=lng,
                             membershipRequired=site["UsageTypeID"] == 4,
                             station_connectors=connectors, source=source,
                             sourceUrl=f"https://openchargemap.org/site/poi/details/{site['ID']}")
    return list(rows.values())


def save(data: list) -> None:
    if not isinstance(data, list) or len(data) >= MAX_RESULTS:
        raise SystemExit("Invalid or potentially truncated India export. Previous snapshot preserved.")
    rows = normalize(data)
    if not rows:
        raise SystemExit("No usable stations. Existing snapshot preserved.")
    temp = CATALOG.with_suffix(".tmp")
    temp.write_text(json.dumps(dict(country="IN", updated=datetime.now(timezone.utc).date().isoformat(),
                                    stations=rows)), encoding="utf8")
    temp.replace(CATALOG)
    print(f"Saved {len(rows)} usable public stations from {len(data)} listings")


if __name__ == "__main__":
    load_dotenv(CATALOG.with_name(".env"))
    load_dotenv(CATALOG.parent.parent / ".env")
    key = os.getenv("OCM_API_KEY")
    if not key:
        raise SystemExit("Set OCM_API_KEY in the root or backend_python .env")
    response = httpx.get("https://api.openchargemap.io/v3/poi/",
                         headers={"X-API-Key": key, "User-Agent": "ZeonWay/2.0 EV planner"},
                         params=QUERY, timeout=75)
    if not response.is_success:
        raise SystemExit(f"OCM returned HTTP {response.status_code}")
    save(response.json())
