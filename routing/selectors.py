from dataclasses import dataclass

from routing.models import Truckstop
from routing.utils.geo import RouteGrid, route_resample


@dataclass
class StopOnRoute:
    truckstop: Truckstop
    mile_marker: float  # how far along the route the stop is
    distance_from_route: float  # miles between the stop and the closest route point


def truckstop_list_along_route(
    *, route_points: list[list[float]], max_distance_miles: float = 10.0
) -> list[StopOnRoute]:
    """Truck stops within `max_distance_miles` of the route, ordered by mile marker."""
    lons = [p[0] for p in route_points]
    lats = [p[1] for p in route_points]
    margin = 0.25  # degrees, a little more than 10 miles

    # 1. Cheap database filter: a bounding box around the whole route (uses the lat/lon index)
    candidates = Truckstop.objects.filter(
        latitude__range=(min(lats) - margin, max(lats) + margin),
        longitude__range=(min(lons) - margin, max(lons) + margin),
    ).only("id", "opis_id", "name", "address", "city", "state", "retail_price",
           "latitude", "longitude")

    # 2. Precise filter in Python: real distance to the route
    grid = RouteGrid(route_resample(route_points, step_miles=1.0))
    result = []
    for stop in candidates:
        nearest = grid.nearest(stop.longitude, stop.latitude)
        if nearest and nearest[0] <= max_distance_miles:
            result.append(
                StopOnRoute(truckstop=stop, distance_from_route=nearest[0], mile_marker=nearest[1])
            )

    result.sort(key=lambda s: s.mile_marker)
    return result


def route_plan_get(*, plan_id: str):
    """Return a previously computed RoutePlan from the cache, or None if it expired."""
    from django.core.cache import cache

    return cache.get(f"route_plan:{plan_id}")
