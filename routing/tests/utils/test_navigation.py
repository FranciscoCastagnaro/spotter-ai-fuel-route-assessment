from urllib.parse import parse_qs, urlparse

from django.test import SimpleTestCase

from routing.utils.navigation import google_maps_directions_urls


def params(url):
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


class GoogleMapsDirectionsUrlsTests(SimpleTestCase):
    def test_one_link_with_every_stop_as_a_waypoint(self):
        urls = google_maps_directions_urls(origin="Chicago, IL", destination="Dallas, TX",
                                           waypoints=["Stop 1", "Stop 2"])

        self.assertEqual(len(urls), 1)
        self.assertEqual(params(urls[0])["waypoints"], "Stop 1|Stop 2")
        self.assertEqual(params(urls[0])["api"], "1")

    def test_long_trips_are_split_into_consecutive_links(self):
        stops = [f"S{i}" for i in range(1, 13)]

        urls = google_maps_directions_urls(origin="A", destination="Z", waypoints=stops)

        self.assertEqual(len(urls), 2)
        first, second = params(urls[0]), params(urls[1])
        self.assertLessEqual(len(first["waypoints"].split("|")), 9)
        self.assertEqual(second["origin"], first["destination"])  # the legs connect
        self.assertEqual(second["destination"], "Z")
