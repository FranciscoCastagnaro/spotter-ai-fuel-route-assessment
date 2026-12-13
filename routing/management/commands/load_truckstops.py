from django.core.management.base import BaseCommand

from routing.services.truckstops import truckstops_import_from_csv


class Command(BaseCommand):
    help = "Load truck stops from the fuel prices CSV, keeping the lowest price per stop."

    def add_arguments(self, parser):
        parser.add_argument("csv_path")

    def handle(self, *args, **options):
        count = truckstops_import_from_csv(csv_path=options["csv_path"])
        self.stdout.write(self.style.SUCCESS(f"Loaded {count} truck stops"))
