# Synthetic corridor benchmarks

Windows AMD64 / Intel64 Family 6 Model 186 Stepping 2, GenuineIntel / Python 3.13.7

Seed 7331. Each size uses 100 shared networks, 10 timed runs each per method. Uniform integer positions inside 600 km, 60 km/h, 50 kWh, 240 km range, 80% initial, 15% reserve, CCS2, 25/50/100 kW, vehicle cap 80 kW. Wall time includes failures and replay, excludes generation, HTTP and providers. Journey medians include successes only. No memory profiling.

|Sites|Method|Feasible /100|Median journey min|Median us|p95 us|
|---|---|---|---|---|---|
|10|Fill|84|758.25|32.70|64.30|
|10|Partial|84|682.03|40.60|74.88|
|30|Fill|100|770.92|88.95|145.04|
|30|Partial|100|669.38|93.10|162.47|
|80|Fill|100|776.59|202.20|379.51|
|80|Partial|100|669.38|333.75|691.78|

Fill waits for a range constraint then charges fully. Partial scans ahead to reduce charging time. Both follow identical roads. Local scheduling affects latency, and synthetic times do not predict real trip savings.

## Map and route checks, 16 December 2026

Cold Chromium runs against the local production frontend used simulated session and vehicle responses. Times are from navigation. The initial live SDK run showed markers at 3.58 s. Two subsequent runs showed markers at 12.65 s and 9.75 s. On the final run, the SDK resource started at 0.21 s and took 3.41 s. Marker timing includes further initialization and does not measure completion of every tile. Network and rendering varied. These samples do not demonstrate a faster vector load.

The earlier timeout waited 15 seconds for the SDK and could restart on script readiness. The new preview trigger is 2.2 seconds after mounting. In a separate Chromium run with vector initialization deliberately stalled, the preview element appeared at 2.64 s and the actual Mappls still image loaded at 5.16 s. Browser point selection passed. That test used the backend image function directly through Playwright interception. Authentication and local HTTP transport for the image were excluded.

Run python backend_python/map_timing.py --image and python backend_python/map_timing.py --live separately with local services running. Both consume provider quota. The default command uses simulated imagery and a stalled SDK.

The live read-only python backend_python/route_smoke.py check used coordinates 16.3067,80.4365 to 11.0168,76.9558 and the e Vitara Zeta+/Alpha+ (342 km catalog range). At 80% initial and 15% reserve, the result covered 872.5992 km via four stops with an estimated 15% arrival. The stops were Statiq Aavas Hotels & Resort in Ongole, Hotel Paladin Pride, Sree Annapoorna Restaurant and Aasai Aasai Anandha Bhavan. This tests one corridor and does not establish operating status or nationwide coverage.
