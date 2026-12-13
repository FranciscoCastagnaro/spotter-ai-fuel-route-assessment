from django.core.management.base import BaseCommand

from routing.services.truckstops import truckstops_geocode


class Command(BaseCommand):
    help = "Geocode truck stops by city/state using the Census Gazetteer files."

    def add_arguments(self, parser):
        parser.add_argument("--places", required=True)
        parser.add_argument("--cousubs")
        parser.add_argument(
            "--nominatim",
            action="store_true",
            help="Look up unmatched cities on Nominatim (1 request per second).",
        )

    def handle(self, *args, **opts):
        result = truckstops_geocode(
            places_path=opts["places"],
            cousubs_path=opts["cousubs"],
            use_nominatim=opts["nominatim"],
        )
        self.stdout.write(
            f"Gazetteer matched {result.cities_matched_gazetteer} of {result.cities_total} cities"
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Geocoded {result.stops_geocoded} of {result.stops_total} truck stops"
            )
        )
        for state, city in result.cities_not_found[:20]:
            self.stdout.write(f"  not found: {city}, {state}")
