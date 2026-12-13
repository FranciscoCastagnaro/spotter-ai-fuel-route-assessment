from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APITestCase

from core.exceptions import ApplicationError, ExternalServiceError
from routing.tests.factories import truckstop_create
from routing.utils.geo import haversine_miles

START, FINISH = (-90.0, 30.0), (-90.0, 38.7)  # a straight ~600-mile route, (lon, lat)
ROUTE = [list(START), list(FINISH)]
ROUTE_MILES = haversine_miles(*START, *FINISH)


@patch("routing.services.route_plans.ors_route_get", return_value=(ROUTE, ROUTE_MILES))
@patch("routing.services.route_plans.ors_geocode",
       side_effect=lambda text: START if text.startswith("Start") else FINISH)
class RoutePlanCreateApiTests(APITestCase):
    url = reverse("routing:plan-create")
    body = {"start": "Start, MS", "finish": "Finish, IL"}

    def setUp(self):
        cache.clear()
        self.cheap = truckstop_create(name="CHEAP", latitude=33.0, longitude=-90.0,
                                      retail_price=Decimal("3.000"))
        truckstop_create(name="EXPENSIVE", latitude=36.0, longitude=-90.0,
                         retail_price=Decimal("3.500"))

    def test_returns_the_cheapest_fuel_plan(self, geocode_mock, route_mock):
        response = self.client.post(self.url, self.body, format="json")

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual([s["name"] for s in data["fuel_stops"]], ["CHEAP"])
        self.assertEqual(data["total_fuel_cost"], data["fuel_stops"][0]["cost"])
        self.assertIn("/map/", data["map_url"])
        self.assertEqual(len(data["navigation"]["google_maps_urls"]), 1)
        self.assertEqual(data["geojson"]["type"], "FeatureCollection")

    def test_makes_two_geocoding_calls_and_one_routing_call(self, geocode_mock, route_mock):
        self.client.post(self.url, self.body, format="json")

        self.assertEqual(geocode_mock.call_count, 2)
        self.assertEqual(route_mock.call_count, 1)

    def test_a_repeated_request_makes_no_external_calls(self, geocode_mock, route_mock):
        self.client.post(self.url, self.body, format="json")
        response = self.client.post(self.url, self.body, format="json")

        self.assertTrue(response.json()["meta"]["from_cache"])
        self.assertEqual(geocode_mock.call_count, 2)
        self.assertEqual(route_mock.call_count, 1)

    def test_the_map_page_renders_without_external_calls(self, geocode_mock, route_mock):
        map_url = self.client.post(self.url, self.body, format="json").json()["map_url"]

        response = self.client.get(map_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CHEAP")
        self.assertEqual(route_mock.call_count, 1)

    def test_missing_field_returns_a_validation_error(self, geocode_mock, route_mock):
        response = self.client.post(self.url, {"start": "Start, MS"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["message"], "Validation error")
        self.assertIn("finish", response.json()["extra"]["fields"])

    def test_unknown_location_returns_400(self, geocode_mock, route_mock):
        geocode_mock.side_effect = ApplicationError("Location not found in the USA: 'Paris'")

        response = self.client.post(self.url, self.body, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("not found", response.json()["message"])

    def test_routing_service_failure_returns_502(self, geocode_mock, route_mock):
        route_mock.side_effect = ExternalServiceError("Routing failed: timeout")

        response = self.client.post(self.url, self.body, format="json")

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["extra"], {})
