import platform
import random
import statistics as stats
from pathlib import Path
from time import perf_counter_ns

from solver import Site, solve

rng = random.Random(7331)
lines = ["# Synthetic corridor benchmarks", "",
         f"{platform.system()} {platform.machine()} / {platform.processor()} / Python {platform.python_version()}",
         "", "Seed 7331. Each size uses 100 shared networks, 10 timed runs each per method. "
         "Uniform integer positions inside 600 km, 60 km/h, 50 kWh, 240 km range, "
         "80% initial, 15% reserve, CCS2, 25/50/100 kW, vehicle cap 80 kW. "
         "Wall time includes failures and replay, excludes generation, HTTP and providers. "
         "Journey medians include successes only. No memory profiling.", "",
         "|Sites|Method|Feasible /100|Median journey min|Median us|p95 us|",
         "|---|---|---|---|---|---|"]
for n in (10, 30, 80):
    cases = [[Site(str(k),k,rng.choice([25,50,100]),"CCS2") for k in rng.sample(range(1,600),n)]
             for _ in range(100)]
    for baseline in (True,False):
        times, trips = [], []
        for sites in cases:
            for _ in range(10):
                start = perf_counter_ns()
                result = solve(600,600,50,240,80,"CCS2",80,15,sites,baseline)
                times.append((perf_counter_ns()-start)/1000)
            if result["status"] == "ok":
                trips.append(result["totalMinutes"])
        name = "Fill" if baseline else "Partial"
        lines.append(f"|{n}|{name}|{len(trips)}|{stats.median(trips):.2f}|{stats.median(times):.2f}|{stats.quantiles(times,n=100)[94]:.2f}|")
lines.extend(["", "Fill waits for a range constraint then charges fully. Partial scans ahead to reduce charging time. "
              "Both follow identical roads. Local scheduling affects latency, and synthetic times do not predict real trip savings."])
Path("../docs").mkdir(exist_ok=True)
Path("../docs/BENCHMARKS.md").write_text("\n".join(lines)+"\n", encoding="utf8")
print("\n".join(lines))
