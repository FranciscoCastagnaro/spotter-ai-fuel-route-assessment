import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from django.core.cache import cache

from routing.integrations.openrouteservice import ors_geocode, ors_route_get
from routing.selectors import truckstop_list_along_route
from routing.services.fuel import FuelPlan, fuel_plan_build

PLAN_CACHE_TIMEOUT = 60 * 60 * 24  # 1 day
MAX_DISTANCE_FROM_ROUTE_MILES = 10


@dataclass
class RoutePlan:
    plan_id: str
    start_query: str
    finish_query: str
    start: tuple[float, float]  # (lon, lat)
    finish: tuple[float, float]
    route_points: list[list[float]]  # [[lon, lat], ...]
    distance_miles: float
    stations_considered: int
    fuel_plan: FuelPlan
    computed_in_ms: int = 0
    from_cache: bool = False
    timings_ms: dict = field(default_factory=dict)


def route_plan_id_build(*, start: str, finish: str) -> str:
    raw = f"{start.strip().lower()}|{finish.strip().lower()}".encode()
    return hashlib.sha256(raw).hexdigest()[:16]


def route_plan_create(*, start: str, finish: str) -> RoutePlan:
    """
    Plan the cheapest fuel stops between two US locations.
    External calls: up to 2 geocodes (cached) + 1 route. A repeated request makes none.
    """
    started = time.perf_counter()
    plan_id = route_plan_id_build(start=start, finish=finish)

    cached = cache.get(f"route_plan:{plan_id}")
    if cached:
        cached.from_cache = True
        cached.computed_in_ms = round((time.perf_counter() - started) * 1000)
        return cached

    timings: dict[str, int] = {}

    def lap(name: str, since: float) -> float:
        now = time.perf_counter()
        timings[name] = round((now - since) * 1000)
        return now

    # The two geocoding calls are independent, so they run at the same time
    t = time.perf_counter()
    with ThreadPoolExecutor(max_workers=2) as pool:
        start_future = pool.submit(ors_geocode, start)
        finish_future = pool.submit(ors_geocode, finish)
        start_coords, finish_coords = start_future.result(), finish_future.result()
    t = lap("geocoding", t)

    route_points, distance_miles = ors_route_get(start=start_coords, finish=finish_coords)
    t = lap("routing_api", t)

    stops = truckstop_list_along_route(
        route_points=route_points, max_distance_miles=MAX_DISTANCE_FROM_ROUTE_MILES
    )
    t = lap("stations_along_route", t)

    fuel_plan = fuel_plan_build(stops=stops, total_miles=distance_miles)
    lap("fuel_plan", t)

    plan = RoutePlan(
        plan_id=plan_id,
        start_query=start,
        finish_query=finish,
        start=start_coords,
        finish=finish_coords,
        route_points=route_points,
        distance_miles=distance_miles,
        stations_considered=len(stops),
        fuel_plan=fuel_plan,
        computed_in_ms=round((time.perf_counter() - started) * 1000),
        timings_ms=timings,
    )
    cache.set(f"route_plan:{plan_id}", plan, timeout=PLAN_CACHE_TIMEOUT)
    return plan
