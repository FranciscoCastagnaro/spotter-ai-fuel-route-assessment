"""Serializer functions shared by the JSON API and the map page."""

from routing.services.fuel import MILES_PER_GALLON
from routing.utils.geo import route_simplify
from routing.utils.navigation import (
    google_maps_directions_urls,
    google_maps_navigate_url,
    truckstop_search_text,
    waze_navigate_url,
)

# ~0.002 degrees is about 200 m: invisible on a country-wide map
API_ROUTE_TOLERANCE_DEGREES = 0.002


def route_plan_geojson_serialize(plan, *, simplify_tolerance: float | None = None) -> dict:
    """A GeoJSON FeatureCollection: the route line, start/finish and every fuel stop."""
    line = plan.route_points
    if simplify_tolerance:
        line = route_simplify(line, tolerance=simplify_tolerance)

    features = [
        {
            "type": "Feature",
            "geometry": {
                "type": "LineString",
                "coordinates": [[round(lon, 5), round(lat, 5)] for lon, lat in line],
            },
            "properties": {
                "kind": "route",
                "distance_miles": round(plan.distance_miles, 1),
                "points": len(line),
                "original_points": len(plan.route_points),
            },
        },
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": list(plan.start)},
            "properties": {"kind": "start", "name": plan.start_query},
        },
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": list(plan.finish)},
            "properties": {"kind": "finish", "name": plan.finish_query},
        },
    ]
    for number, fuel_stop in enumerate(plan.fuel_plan.fuel_stops, start=1):
        stop = fuel_stop.stop.truckstop
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [stop.longitude, stop.latitude]},
                "properties": {
                    "kind": "fuel_stop",
                    "number": number,
                    "name": stop.name,
                    "city": f"{stop.city}, {stop.state}",
                    "mile_marker": round(fuel_stop.stop.mile_marker, 1),
                    "price_per_gallon": str(stop.retail_price),
                    "gallons": str(fuel_stop.gallons),
                    "cost": str(fuel_stop.cost),
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


def route_plan_navigation_serialize(plan) -> dict:
    waypoints = [truckstop_search_text(f.stop.truckstop) for f in plan.fuel_plan.fuel_stops]
    return {
        "google_maps_urls": google_maps_directions_urls(
            origin=plan.start_query, destination=plan.finish_query, waypoints=waypoints
        ),
        "note": "The route with every fuel stop as a waypoint. Google Maps may pick a "
        "slightly different road between stops than the planned route.",
    }


def route_plan_serialize(plan, *, map_url: str) -> dict:
    fuel_stops = []
    for number, fuel_stop in enumerate(plan.fuel_plan.fuel_stops, start=1):
        stop = fuel_stop.stop.truckstop
        fuel_stops.append(
            {
                "number": number,
                "opis_id": stop.opis_id,
                "name": stop.name,
                "address": stop.address,
                "city": stop.city,
                "state": stop.state,
                "latitude": stop.latitude,
                "longitude": stop.longitude,
                "mile_marker": round(fuel_stop.stop.mile_marker, 1),
                "distance_from_route_miles": round(fuel_stop.stop.distance_from_route, 1),
                "price_per_gallon": str(stop.retail_price),
                "gallons": str(fuel_stop.gallons),
                "cost": str(fuel_stop.cost),
                "navigate": {
                    "google_maps_url": google_maps_navigate_url(
                        destination=truckstop_search_text(stop)
                    ),
                    "waze_url": waze_navigate_url(destination=truckstop_search_text(stop)),
                },
            }
        )

    return {
        "plan_id": plan.plan_id,
        "map_url": map_url,
        "navigation": route_plan_navigation_serialize(plan),
        "start": {"query": plan.start_query, "longitude": plan.start[0], "latitude": plan.start[1]},
        "finish": {
            "query": plan.finish_query,
            "longitude": plan.finish[0],
            "latitude": plan.finish[1],
        },
        "distance_miles": round(plan.distance_miles, 1),
        "fuel_used_gallons": round(plan.distance_miles / MILES_PER_GALLON, 1),
        "total_gallons_purchased": str(plan.fuel_plan.total_gallons),
        "total_fuel_cost": str(plan.fuel_plan.total_cost),
        "fuel_stops": fuel_stops,
        "stations_considered": plan.stations_considered,
        "assumptions": {
            "tank_range_miles": 500,
            "miles_per_gallon": MILES_PER_GALLON,
            "starts_with_full_tank": True,
            "max_station_distance_from_route_miles": 10,
            "min_saving_per_extra_stop_usd": "5.00",
        },
        "meta": {
            "computed_in_ms": plan.computed_in_ms,
            "from_cache": plan.from_cache,
            "timings_ms": plan.timings_ms,
        },
        "geojson": route_plan_geojson_serialize(
            plan, simplify_tolerance=API_ROUTE_TOLERANCE_DEGREES
        ),
    }
