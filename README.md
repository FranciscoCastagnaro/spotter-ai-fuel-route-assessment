# Fuel Route Planner API

A Django REST API that takes a start and finish location in the USA and returns the route,
the most cost-effective fuel stops along it (500-mile range, 10 mpg), the total fuel cost,
an interactive map, and navigation links for Google Maps and Waze.

## Quick start

Requires Python 3.12+.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then set ORS_API_KEY and NOMINATIM_EMAIL
python manage.py migrate
```

Get a free OpenRouteService key at https://openrouteservice.org.

### Load and geocode the fuel stations (one time, offline)

```bash
python manage.py load_truckstops data/fuel-prices-for-be-assessment.csv

# Census Gazetteer files (public domain), used to geocode the stations offline
cd data
curl -LO https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_place_national.zip
curl -LO https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_cousubs_national.zip
unzip 2025_Gaz_place_national.zip && unzip 2025_Gaz_cousubs_national.zip
cd ..

python manage.py geocode_truckstops \
  --places data/2025_Gaz_place_national.txt \
  --cousubs data/2025_Gaz_cousubs_national.txt \
  --nominatim
```

### Run

```bash
python manage.py runserver
python manage.py test
```

## API

### `POST /api/routes/plans/`

```json
{ "start": "Chicago, IL", "finish": "Dallas, TX" }
```

`start` and `finish` accept a place or address in the USA, or coordinates as `"lat,lon"`
(which skips geocoding).

The response includes:

| Field | Description |
|---|---|
| `fuel_stops` | Where to stop, mile marker, price, gallons and cost for each stop |
| `total_fuel_cost`, `total_gallons_purchased` | Money spent on fuel |
| `distance_miles`, `fuel_used_gallons` | Trip totals |
| `map_url` | Interactive Leaflet map of the route and stops |
| `navigation.google_maps_urls` | The whole trip in Google Maps, with the stops as waypoints |
| `fuel_stops[].navigate` | Turn-by-turn links to each stop (Google Maps and Waze) |
| `geojson` | Route line (simplified) and stops as a GeoJSON FeatureCollection |
| `meta.timings_ms` | Where the request time went |

Errors always look like `{"message": "...", "extra": {...}}`: 400 for invalid input or a
location outside the USA, 502 when the routing service fails.

### `GET /api/routes/plans/<plan_id>/map/`

The map page. It reads the plan from the cache and makes no external API calls.

## How it works

1. **Geocode start and finish** with OpenRouteService (two calls, in parallel, cached).
2. **Get the route** with one OpenRouteService directions call.
3. **Find stations along the route**: a bounding-box query on indexed coordinates, then the
   exact distance to the route (resampled every mile, bucketed in a grid). Stations within
   10 miles are kept, each with its mile marker.
4. **Plan the fuel stops (greedy)**: the truck starts full. At each stop, if a cheaper
   station is reachable, buy just enough to get there; otherwise fill up and go to the
   cheapest reachable one. Stops that save less than $5 are merged into the previous one.
5. **Cache the plan**, so repeated requests and the map page make zero external calls.

External calls per request: 3 on the first request (2 geocodes + 1 route), fewer if the
locations are cached or given as coordinates, and 0 for a repeated request.

## Design decisions and data notes

- **Duplicate prices**: the CSV lists the same station several times (one row per rack),
  so the loader keeps one row per OPIS ID with the lowest price.
- **Offline geocoding**: the addresses are highway exits ("I-44, EXIT 283"), not street
  addresses, so stations are geocoded by city and state using the Census Gazetteer
  (about 93% offline), with Nominatim (validated against the state) for the rest. This is
  why the route buffer is 10 miles. 5 US stops could not be geocoded.
- **USA only**: the 112 Canadian stations in the CSV get no coordinates.
- **Navigation links** use the station name and highway exit, which Google Maps resolves
  to the real station more precisely than city-level coordinates.
- **OpenRouteService** moved from `api.openrouteservice.org` to `api.heigit.org` in
  November 2026; the client uses the new host.
- Map tiles: Stadia Maps (keyless on localhost) with OpenStreetMap data.

## Project structure

Follows the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide):
business logic in **services**, reads in **selectors**, thin **APIs** with nested
serializers, third-party clients in **integrations**, and one error format.

```
config/                 settings (django/base.py + per-integration files), urls
core/                   BaseModel, ApplicationError, API exception handler
routing/
  models.py             Truckstop
  apis.py, views.py     the API and the map page
  services/             truckstops (import, geocode), fuel (greedy plan), route_plans (main flow)
  selectors.py          stations along a route, cached plans
  integrations/         OpenRouteService, Nominatim, Census Gazetteer
  utils/                geometry (haversine, resampling, Douglas-Peucker), navigation links
  management/commands/  load_truckstops, geocode_truckstops
  tests/                services, selectors, APIs, utils, integrations
```

## Possible improvements

- Geocode stations at the highway-exit level (OpenStreetMap exit data) for a tighter buffer.
- Account for the detour to each station in the cost.
- Persist plans in the database or Redis instead of the in-memory cache.
