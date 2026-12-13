import tempfile
from decimal import Decimal

from django.test import TestCase

from routing.models import Truckstop
from routing.services.truckstops import truckstops_import_from_csv

HEADER = "OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price\n"


def csv_file(rows: str) -> str:
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    f.write(HEADER + rows)
    f.close()
    return f.name


class TruckstopsImportFromCsvTests(TestCase):
    def test_keeps_one_row_per_stop_with_the_lowest_price(self):
        path = csv_file(
            "1,STOP A,I-35 EXIT 1,Austin,TX,10,3.50\n"
            "1,STOP A,I-35 EXIT 1,Austin,TX,11,3.20\n"
            "2,STOP B,I-40 EXIT 9,Tulsa,OK,10,3.10\n"
        )

        count = truckstops_import_from_csv(csv_path=path)

        self.assertEqual(count, 2)
        self.assertEqual(Truckstop.objects.get(opis_id=1).retail_price, Decimal("3.200"))

    def test_running_it_again_updates_prices_but_keeps_coordinates(self):
        truckstops_import_from_csv(csv_path=csv_file("1,STOP A,I-35 EXIT 1,Austin,TX,10,3.50\n"))
        Truckstop.objects.filter(opis_id=1).update(latitude=30.27, longitude=-97.74)

        truckstops_import_from_csv(csv_path=csv_file("1,STOP A,I-35 EXIT 1,Austin,TX,10,3.10\n"))

        stop = Truckstop.objects.get(opis_id=1)
        self.assertEqual(stop.retail_price, Decimal("3.100"))
        self.assertEqual((stop.latitude, stop.longitude), (30.27, -97.74))
