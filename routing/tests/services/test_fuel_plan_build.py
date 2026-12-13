from decimal import Decimal

from django.test import SimpleTestCase

from core.exceptions import ApplicationError
from routing.services.fuel import fuel_plan_build
from routing.tests.factories import stop_on_route as S


def summary(plan):
    return [(f.stop.truckstop.name, f.gallons, f.cost) for f in plan.fuel_stops]


class FuelPlanBuildTests(SimpleTestCase):
    def setUp(self):
        # The hand-calculated example from the design: a 1,200-mile trip
        self.stops = [
            S("A", 120, "3.40"), S("B", 300, "3.10"), S("C", 450, "3.60"), S("D", 620, "3.30"),
            S("E", 780, "2.95"), S("F", 950, "3.50"), S("G", 1100, "3.20"),
        ]

    def test_buys_just_enough_to_reach_a_cheaper_station(self):
        plan = fuel_plan_build(stops=self.stops, total_miles=1200)

        self.assertEqual(
            summary(plan),
            [("B", Decimal("28.000"), Decimal("86.80")), ("E", Decimal("42.000"), Decimal("123.90"))],
        )
        self.assertEqual(plan.total_cost, Decimal("210.70"))

    def test_fills_up_when_nothing_cheaper_is_in_range(self):
        stops = [S(s.truckstop.name, s.mile_marker, "4.00") if s.truckstop.name == "E" else s
                 for s in self.stops]

        plan = fuel_plan_build(stops=stops, total_miles=1200)

        self.assertEqual(summary(plan)[0], ("B", Decimal("30.000"), Decimal("93.00")))
        self.assertEqual(plan.total_cost, Decimal("224.00"))

    def test_short_trip_needs_no_fuel(self):
        plan = fuel_plan_build(stops=self.stops, total_miles=400)

        self.assertEqual(plan.fuel_stops, [])
        self.assertEqual(plan.total_cost, Decimal("0"))

    def test_raises_when_no_station_is_within_range(self):
        with self.assertRaises(ApplicationError):
            fuel_plan_build(stops=[S("X", 600, "3.00")], total_miles=1000)

    def test_merges_stops_that_save_less_than_the_minimum(self):
        # Real Chicago -> Dallas prices: without the rule there are 4 stops
        stops = [
            S("Hucks", 318.4, "2.929"), S("Quiktrip", 794.0, "2.857"),
            S("Hooks", 805.8, "2.817"), S("Caddo Mills", 926.6, "2.801"),
        ]

        without_rule = fuel_plan_build(stops=stops, total_miles=971.0, min_saving_per_stop=Decimal("0"))
        with_rule = fuel_plan_build(stops=stops, total_miles=971.0)

        self.assertEqual(len(without_rule.fuel_stops), 4)
        self.assertEqual([f.stop.truckstop.name for f in with_rule.fuel_stops], ["Hucks", "Hooks"])
        self.assertEqual(with_rule.total_gallons, without_rule.total_gallons)
        self.assertLess(with_rule.total_cost - without_rule.total_cost, Decimal("5.00"))

    def test_does_not_merge_when_the_fuel_would_not_fit_in_the_tank(self):
        stops = [S("P", 100, "3.00"), S("Q", 590, "2.99")]

        plan = fuel_plan_build(stops=stops, total_miles=700)

        self.assertEqual([f.stop.truckstop.name for f in plan.fuel_stops], ["P", "Q"])
