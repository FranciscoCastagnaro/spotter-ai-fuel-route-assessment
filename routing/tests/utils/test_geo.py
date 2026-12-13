from django.test import SimpleTestCase

from routing.utils.geo import RouteGrid, haversine_miles, route_resample, route_simplify


class HaversineMilesTests(SimpleTestCase):
    def test_chicago_to_dallas(self):
        distance = haversine_miles(-87.6298, 41.8781, -96.7970, 32.7767)
        self.assertAlmostEqual(distance, 803, delta=5)


class RouteResampleTests(SimpleTestCase):
    def test_points_are_at_most_one_mile_apart_and_keep_the_total_length(self):
        points = [[-90.0, 35.0], [-90.0, 35.5]]  # one straight segment, ~34.5 miles

        result = route_resample(points, step_miles=1.0)

        total = haversine_miles(-90.0, 35.0, -90.0, 35.5)
        self.assertAlmostEqual(result[-1][2], total, places=6)
        gaps = [b[2] - a[2] for a, b in zip(result, result[1:])]
        self.assertLessEqual(max(gaps), 1.0)


class RouteSimplifyTests(SimpleTestCase):
    def test_a_straight_line_keeps_only_its_ends(self):
        points = [[-90.0, 35.0 + i * 0.01] for i in range(100)]

        self.assertEqual(route_simplify(points, tolerance=0.001), [points[0], points[-1]])

    def test_keeps_the_corner_of_a_turn(self):
        points = [[-90.0, 35.0], [-90.0, 35.5], [-90.0, 36.0], [-89.5, 36.0], [-89.0, 36.0]]

        self.assertEqual(
            route_simplify(points, tolerance=0.001), [[-90.0, 35.0], [-90.0, 36.0], [-89.0, 36.0]]
        )


class RouteGridTests(SimpleTestCase):
    def test_finds_the_closest_route_point(self):
        grid = RouteGrid(route_resample([[-90.0, 35.0], [-90.0, 36.0]]))

        distance, mile = grid.nearest(-90.01, 35.5)

        self.assertLess(distance, 1.0)
        self.assertAlmostEqual(mile, 34.5, delta=1.0)

    def test_returns_none_far_from_the_route(self):
        grid = RouteGrid(route_resample([[-90.0, 35.0], [-90.0, 36.0]]))

        self.assertIsNone(grid.nearest(-95.0, 35.5))
