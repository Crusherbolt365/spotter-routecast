# Routecast

Weather-aware truck route comparison built with React, TypeScript, MapLibre GL and Django REST Framework.

[Hosted application](https://spotter-routecast.vercel.app)

Enter an origin, destination, departure time and load weight. The app finds distinct road routes, checks weather at each checkpoint's arrival time, and ranks the options. A separate 0-48 hour slider shows forecast conditions across the trip corridor.

## Run locally

Python 3.10+ and Node 22 are required. From the repository root, in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock.txt
.\.venv\Scripts\python.exe backend/manage.py migrate --noinput
.\.venv\Scripts\python.exe backend/manage.py runserver 127.0.0.1:8018
```

In a second terminal:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open http://127.0.0.1:5188. On Linux/macOS, use `.venv/bin/python` and `npm`.

The initial sample is labelled **Illustrative demo** and uses simulated weather and simplified roads. **Plan live routes** fetches actual provider data. A live request failure never switches to the demo automatically.

## Implementation

`backend/domain/` contains the risk rules, polyline sampling and ranking functions. `backend/services/` handles geocoding, routing, weather, caching and orchestration. `backend/api/` validates requests and returns JSON. React manages the form and route selection; MapLibre renders routes, arrival checkpoints and corridor forecasts.

- [OSRM](https://project-osrm.org/docs/v26.6.1/http.html) supplies road geometry and segment durations. Alternatives are tried first, followed by two via-waypoint detours. Near-duplicate paths are removed; fewer than three distinct results are reported.
- [Open-Meteo geocoding](https://open-meteo.com/en/docs/geocoding-api) resolves cities on submit. Latitude,longitude input bypasses geocoding.
- [Open-Meteo forecast](https://open-meteo.com/en/docs) supplies hourly sustained wind, gusts, rain, showers and snow. Requests are batched in groups of 60 with two concurrent batches. Coordinates are rounded to 0.01 degrees for request deduplication.
- [OpenFreeMap](https://openfreemap.org/) supplies the base map with attribution.

Provider requests have 4/15-second connection/read timeouts and one retry. Routing is limited to roughly one request per second per process. Geocodes are cached for 24 hours, routes for one hour and weather batches for 30 minutes.

## Risk and recommendation

| Level | Wind mph | Rain in/hr | Snow in/hr |
| --- | --- | --- | --- |
| Low | <25 | <0.10 | <0.5 |
| Moderate | [25,35) | [0.10,0.25) | [0.5,1) |
| High | [35,45) | [0.25,0.50) | [1,2) |
| Severe | [45,55) | [0.50,1.00] | [2,3] |
| No Travel | >=55 | >1.00 | >3 |

The highest condition level wins. Wind 45-54 mph with a load **over 30,000 lb** becomes No Travel; wind 35-44 mph with a load **over 40,000 lb** becomes Severe. Calculations use continuous wind values. The table's overlapping rain/snow boundaries resolve upward, except exactly 1 inch of rain and 3 inches of snow remain Severe.

Risk uses sustained wind; gusts are context. Weather is requested in metric precipitation units: rain plus showers is divided by 25.4 and snowfall by 2.54. Hourly totals are compared directly with the hourly thresholds.

Checkpoints are at mile 0, every selected 10/25/50 road miles and the destination. Each owns the segment up to the next checkpoint; the destination owns zero miles. Annotation durations determine ETAs when aligned with geometry, otherwise time is proportional to polyline distance. The final ETA equals departure plus route duration.

All calculations use UTC. The client sends an offset and displays browser-local time with a timezone label. Weather uses the nearest forecast hour, choosing the later hour on an exact half-hour tie. No extrapolation is performed. Missing weather remains unknown and is excluded from risk averages, with uncovered miles reported separately.

Routes containing any No Travel or unknown checkpoint are ineligible for recommendation. Other routes are ordered by **Severe miles, High miles, mile-weighted average risk, then duration**, in that order. If every route is ineligible, no route is recommended.

## Forecast map

The slider means departure plus 0-48 hours. Corridor cells sample all routes every 25 miles with approximate 12-mile offsets on either side. Blurred circles show sampled risk; this is not radar. Route segments use the selected forecast hour, while checkpoint dots and summaries retain risk at their ETA.

All 49 snapshots arrive in one response. Slider changes update MapLibre feature state in requestAnimationFrame, without refetching weather or rebuilding route geometry. The truck marker follows estimated polyline progress. A checkpoint table provides the same information without relying on map colours.

## API and tests

`GET /api/health`, `POST /api/plan`, `POST /api/demo`.

```json
{"origin":"Chicago, IL","destination":"Denver, CO","departure":"2026-12-12T06:00:00-06:00","load_lb":42000,"spacing_mi":25}
```

Use a current departure: the accepted window is now minus one hour through 13 days ahead. Invalid input returns 400, unavailable geocoding/routing returns 502, and partial weather failures return explicit unknown coverage. Requests are limited to 12/minute per IP.

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m ruff check .
```

Run `npm.cmd run build` inside `frontend` for TypeScript and production-build checks. Tests cover risk boundaries, UTC conversion, sampling, provider parsing, caching, route deduplication and missing-weather handling.

## Deployment and limits

`vercel.json` builds Django and Vite as two services on one domain: /api requests go to Django and other requests go to the frontend. Set SECRET_KEY and DEBUG=false in the hosting environment. Vercel's system hostnames are added to Django's allowed hosts. The frontend uses same-origin API requests, so a separate API URL is unnecessary.

On Vercel, caches and provider throttling are local to a function instance and can disappear on a cold start. They are not shared across autoscaled instances. A busier deployment needs shared caching and a service-wide rate limiter. Public APIs have variable capacity. Large JSON plan responses support gzip compression.

OSRM uses a car profile: truck clearance, axle limits, closures and hours-of-service breaks are not modelled. Load changes weather risk, not road eligibility. Routes are limited to 3,000 miles. A checkpoint estimates the condition of its following segment; forecast uncertainty and continuous conditions between samples remain limitations.
