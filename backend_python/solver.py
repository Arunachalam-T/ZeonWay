"""Continuous inventory optimization on one ordered corridor."""
from dataclasses import dataclass
from math import isfinite

EPS = 1e-9


@dataclass(frozen=True)
class Site:
    id: str
    km: float
    kw: float
    plug: str


def solve(distance: float, minutes: float, capacity: float, reach: float,
          limit: float, plug: str, initial: float, reserve: float,
          sites: list[Site], baseline: bool = False) -> dict:
    if not (all(map(isfinite, (distance, minutes, capacity, reach, limit, initial, reserve)))
            and min(distance, minutes) >= 0 and min(capacity, reach, limit) > 0
            and plug and 0 <= initial <= 100 and 0 <= reserve <= 100):
        raise ValueError("Invalid vehicle or trip")
    result = dict(distanceKm=distance, drivingMinutes=minutes, stops=[],
                  chargingMinutes=None, totalMinutes=None, destinationSocPct=None)
    if len(sites) > 100:
        return dict(result, status="search_limit")
    failure = dict(result, status="infeasible")
    if initial < reserve:
        return failure
    # Express energy above reserve as remaining km.
    tank = reach * (100 - reserve) / 100
    fuel = reach * (initial - reserve) / 100
    rate = capacity / reach
    nodes = sorted({Site(s.id, s.km, min(limit, s.kw), plug) for s in sites
                    if s.plug == plug and 0 < s.km < distance
                    and isfinite(s.kw) and s.kw > 0}, key=lambda s: (s.km, -s.kw, s.id))
    # First in each position group has highest power, then lowest ID.
    nodes = [s for i, s in enumerate(nodes) if not i or nodes[i-1].km != s.km]
    nodes.append(Site("", distance, float("inf"), plug))
    stops = []
    previous = 0
    for i, node in enumerate(nodes):
        fuel -= node.km - previous
        previous = node.km
        if fuel < -EPS:
            return failure
        fuel = max(0, fuel)
        if i == len(nodes) - 1:
            break
        # Buy only enough to reach the next equally fast or faster site.
        # Baseline waits until the next site is unreachable, then fills up.
        if baseline:
            target = tank if nodes[i+1].km - node.km > fuel + EPS else 0
        else:
            target = min(tank, next(n.km for n in nodes[i+1:] if n.kw >= node.kw) - node.km)
        if target > fuel:
            energy = (target - fuel) * rate
            stops.append(dict(stationId=node.id, distanceKm=node.km,
                              arrivalSocPct=reserve + 100 * fuel / reach,
                              targetSocPct=min(100, reserve + 100 * target / reach),
                              energyToChargeKwh=energy, effectiveKw=node.kw,
                              estimatedChargingMinutes=60 * energy / node.kw,
                              estimatedCostInr=None, reason="Maintain reserve along corridor"))
            fuel = target

    # Independently replay only actual stops in kWh.
    battery = initial * capacity / 100
    floor = reserve * capacity / 100
    previous = elapsed = 0
    for stop in stops:
        battery -= (stop["distanceKm"] - previous) * rate
        previous = stop["distanceKm"]
        if battery < floor - EPS:
            return failure
        battery += stop["energyToChargeKwh"]
        if battery > capacity + EPS:
            return failure
        elapsed += stop["estimatedChargingMinutes"]
    battery -= (distance - previous) * rate
    if battery < floor - EPS:
        return failure
    return dict(result, status="ok", stops=stops, chargingMinutes=elapsed,
                totalMinutes=minutes + elapsed, destinationSocPct=max(reserve, 100*battery/capacity))
