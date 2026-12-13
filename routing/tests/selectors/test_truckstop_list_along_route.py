from django.test import TestCase

from routing.selectors import truckstop_list_along_route
from routing.tests.factories import truckstop_create


class TruckstopListAlongRouteTests(TestCase):
    def setUp(self):
        self.route = [[-90.0, 35.0], [-90.0, 36.0]]  # ~69 miles heading north

    def test_returns_nearby_stops_ordered_by_mile_marker(self):
        later = truckstop_create(name="LATER", latitude=35.5, longitude=-90.01)
        earlier = truckstop_create(name="EARLIER", latitude=35.2, longitude=-90.0)
        truckstop_create(name="FAR AWAY", latitude=35.5, longitude=-91.0)  # ~56 miles off
        truckstop_create(name="NOT GEOCODED")

        result = truckstop_list_along_route(route_points=self.route, max_distance_miles=10)

        self.assertEqual([s.truckstop for s in result], [earlier, later])
        self.assertAlmostEqual(result[1].mile_marker, 34.5, delta=1.0)
