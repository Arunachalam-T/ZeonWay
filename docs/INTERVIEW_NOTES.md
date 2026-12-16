# Interview guide

## 90-second explanation

I built a local EV trip planner around a question drivers can understand. If the next charger is faster, how much should I buy here to reach it safely? The repository already had a Next.js interface, a Supabase catalog and a NestJS range check. I kept the interface and database, moved six HTTP handlers into FastAPI and wired the form to the planner. A driver enters coordinates, chooses a car and sets starting charge and reserve. The API can use Mappls for direct road distance and time. It filters public station data for compatible chargers and estimates where they fall along a single corridor.

My solver treats reserve as energy that cannot be spent. It looks ahead for a faster charger, buys only the energy needed and checks the final plan again in kilowatt-hours. I tested this against an exhaustive reference on 100 small networks. On 100 synthetic corridors with 30 stations each, median estimated trip time fell from about 771 to 669 minutes compared with waiting until a charge was necessary and filling up. Both methods found plans in every case at that size. The improvement is simulated. Actual detours, queues and charging curves could change it. I have mocked provider coverage and a separate offline demo. I verified Mappls search and routing in Chromium. I also verified 73 active EVs in the live Supabase catalog.

## Follow the code

1. In frontend/src/components/TripPlanner.tsx, useEffect loads mode and the catalog after mounting. useState holds form values. The select onChange stores an ID. Object.entries and map turn grouped JSON into options. A button click calls plan.
2. PlaceField.tsx uses coordinate to split numeric pairs. It can also look up suggestions with a debounced fetch and pass an eLoc to the planner. JSON.stringify serializes the POST. A fetch promise represents a future response. await suspends this function until it settles. The code checks response.ok because HTTP errors can still resolve a promise. finally releases the busy state.
3. In backend_python/main.py, Trip validates the body. plan calls vehicle, optionally Providers.route in providers.py, and candidates. The solver receives ordinary numbers and Site objects. setResult updates React state and stops.map renders ordered cards.
4. In solver.py, trace solve with a 100 kWh car, 100 km range, 80% initial, 10% reserve and a 160 km trip. At km 60 the car has 20 kWh. Buy 20 kWh at 20 kW to reach km 90 with 10 kWh. Buy 70 kWh there at a vehicle-limited 100 kW. That takes 60 + 42 minutes. Arrive with 10 kWh. See test_partial_and_faster.

## Questions to rehearse

1. **Why Python?** I wanted a pure optimization module and a compact exhaustive oracle. FastAPI lets the service use typed models and expose OpenAPI.
2. **Why retain React?** The picker, layout, animation and SDK container already existed. Changing the API boundary was enough.
3. **What do const and let mean?** const prevents rebinding a name. Objects can still change. let permits reassignment. The form uses const bindings and React setters to trigger rendering.
4. **What differentiates GET and POST here?** GET reads public resources. POST accepts a structured trip and retains Nest's 201 even though nothing is saved.
5. **What validates requests?** Pydantic checks UUID, ranges, strict numbers and unexpected fields. The validation handler returns 400 without echoing inputs.
6. **Why inject a client?** Depends(provider) supplies one worker's shared connection pool. Tests substitute HTTPX MockTransport.
7. **Where does async help?** Provider waits yield to other tasks. The synchronous solver is small and capped. Larger searches would need separate workers.
8. **Does CORS authenticate users?** No. It controls browser access from allowed origins. The original routes were public. Private trips would need verified Supabase identities, user-scoped queries and RLS.
9. **Which credentials are private?** REST key, OAuth credentials and bearer stay server-side. Only a domain-restricted browser SDK token belongs in a public bundle.
10. **How do failures surface?** Throttling returns 429, exhausted timeouts 504, malformed JSON 502. The UI displays errors and never retries a live trip with synthetic data.
11. **What is cached?** Only an expiring OAuth token per process. Location results and station availability are not cached.
12. **Where is the graph?** The sorted list is an implicit forward chain. Each move consumes range. Passing a station is free.
13. **Why does lookahead work?** Shift extra purchases to the next cheaper site, or earlier purchases away from slower intermediate sites. Constant power and fixed driving time make the exchange valid.
14. **What is the cost?** Sorting is O(n log n). Repeated forward scans cost O(n²) time and peak storage is O(n). There are at most 100 candidates.
15. **Why no heapq?** On branching roads I would use heapq to pop the least elapsed time over node and battery-bin pairs, skipping stale entries. Rounding consumption up can reject marginal routes. This chain uses continuous charge.
16. **What did tests catch?** Tied co-located stations originally selected the later ID. Grouping by position after sorting made the preference explicit. A separate memoized enumeration tries every integer purchase on aligned small cases.
17. **How do you interpret performance?** Lookahead costs CPU time but lowers the simulated charging component. Provider latency and hardware scheduling are separate concerns. See BENCHMARKS.md.
18. **What remains before deployment?** Validate live account responses, road detours, metadata and quotas. Keep the original worktree for rollback. Consider Lambda only after checking cold starts, gateway timeouts, concurrency and spend.

## Resume bullets

- Implemented six FastAPI endpoints for a Next.js EV planner with mocked Supabase and Mappls contract coverage.
- Verified a continuous charging optimizer against an independent exhaustive reference on 100 seeded small networks.
- Benchmarked 300 synthetic corridors over 6,000 solver calls, measuring a median estimated trip of 669.38 versus 770.92 minutes for 30-station cases.

Do not claim production deployment, observed driving savings, live station availability or global road optimization.
