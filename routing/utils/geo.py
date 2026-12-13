"""Small geometry helpers. Coordinates follow GeoJSON order: [lon, lat]."""

import math
from collections import defaultdict

EARTH_RADIUS_MILES = 3958.8


def haversine_miles(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (lon1, lat1, lon2, lat2))
    a = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(a))


def route_resample(
    points: list[list[float]], *, step_miles: float = 1.0
) -> list[tuple[float, float, float]]:
    """
    Return (lon, lat, mile_marker) points no more than `step_miles` apart.
    Routing APIs return few points on long straight highways, so we fill the gaps.
    """
    result = [(points[0][0], points[0][1], 0.0)]
    travelled = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(points, points[1:]):
        segment = haversine_miles(lon1, lat1, lon2, lat2)
        pieces = max(1, math.ceil(segment / step_miles))
        for k in range(1, pieces + 1):
            t = k / pieces
            result.append(
                (lon1 + (lon2 - lon1) * t, lat1 + (lat2 - lat1) * t, travelled + segment * t)
            )
        travelled += segment
    return result


class RouteGrid:
    """
    Buckets route points into a lat/lon grid so "which route point is closest
    to this station?" only checks nearby cells instead of every point.
    A 0.25 degree cell is wider than 10 miles everywhere in the lower 48.
    """

    CELL_DEGREES = 0.25

    def __init__(self, points: list[tuple[float, float, float]]):
        self.cells: dict[tuple[int, int], list[tuple[float, float, float]]] = defaultdict(list)
        for point in points:
            self.cells[self._cell(point[0], point[1])].append(point)

    def _cell(self, lon: float, lat: float) -> tuple[int, int]:
        return math.floor(lon / self.CELL_DEGREES), math.floor(lat / self.CELL_DEGREES)

    def nearest(self, lon: float, lat: float) -> tuple[float, float] | None:
        """Return (distance_miles, mile_marker) of the closest route point nearby, or None."""
        cx, cy = self._cell(lon, lat)
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for plon, plat, mile in self.cells.get((cx + dx, cy + dy), ()):
                    distance = haversine_miles(lon, lat, plon, plat)
                    if best is None or distance < best[0]:
                        best = (distance, mile)
        return best


def route_simplify(points: list[list[float]], *, tolerance: float) -> list[list[float]]:
    """
    Ramer-Douglas-Peucker: keep only the points needed so the line never moves more
    than `tolerance` degrees from the original. Iterative to avoid deep recursion.
    """
    if len(points) < 3:
        return points

    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (x1, y1), (x2, y2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        length_sq = dx * dx + dy * dy
        max_dist, index = 0.0, None
        for i in range(first + 1, last):
            px, py = points[i]
            if length_sq == 0:
                dist = math.hypot(px - x1, py - y1)
            else:
                t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length_sq))
                dist = math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
            if dist > max_dist:
                max_dist, index = dist, i
        if index is not None and max_dist > tolerance:
            keep[index] = True
            stack.append((first, index))
            stack.append((index, last))
    return [p for p, k in zip(points, keep) if k]
