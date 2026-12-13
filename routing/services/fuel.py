from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from core.exceptions import ApplicationError

TANK_RANGE_MILES = 500
MILES_PER_GALLON = 10
MIN_SAVING_PER_STOP = Decimal("5.00")  # an extra stop must save at least this much
CENTS = Decimal("0.01")


@dataclass
class FuelStop:
    stop: object  # a StopOnRoute (truck stop + mile marker)
    gallons: Decimal
    cost: Decimal
    fuel_on_arrival_miles: float = 0.0


@dataclass
class FuelPlan:
    fuel_stops: list[FuelStop]
    total_gallons: Decimal
    total_cost: Decimal


def _gallons(miles: float) -> Decimal:
    return (Decimal(str(miles)) / MILES_PER_GALLON).quantize(Decimal("0.001"), ROUND_HALF_UP)


def _price(fuel_stop: FuelStop) -> Decimal:
    return fuel_stop.stop.truckstop.retail_price


def _fuel_stops_merge_small_savings(
    plan: list[FuelStop], *, min_saving: Decimal, tank_range_miles: float
) -> list[FuelStop]:
    """
    Drop stops that aren't worth the time: if buying a stop's fuel at the previous
    stop instead costs less than `min_saving` extra (and fits in the tank), merge them.
    The rest of the plan doesn't change: the truck leaves the dropped stop with the
    same fuel it would have had after buying there.
    """
    plan = list(plan)
    i = 1
    while i < len(plan):
        previous, current = plan[i - 1], plan[i]
        extra_cost = current.gallons * (_price(previous) - _price(current))
        fuel_after_merge = previous.fuel_on_arrival_miles + float(
            (previous.gallons + current.gallons) * MILES_PER_GALLON
        )
        if extra_cost < min_saving and fuel_after_merge <= tank_range_miles + 1e-6:
            previous.gallons += current.gallons
            previous.cost = (previous.gallons * _price(previous)).quantize(CENTS, ROUND_HALF_UP)
            del plan[i]
        else:
            i += 1
    return plan


def fuel_plan_build(
    *,
    stops: list,
    total_miles: float,
    tank_range_miles: float = TANK_RANGE_MILES,
    min_saving_per_stop: Decimal = MIN_SAVING_PER_STOP,
) -> FuelPlan:
    """
    Greedy plan for the cheapest fuel. The truck starts with a full tank.

    At each stop (starting at mile 0):
    - If a cheaper station is reachable, buy just enough fuel to get there.
    - Otherwise, if the destination is reachable, buy just enough to finish.
    - Otherwise, fill up and drive to the cheapest reachable station.

    Then stops that save less than `min_saving_per_stop` are merged into the
    previous one, so the driver doesn't stop twice in 20 miles to save a few cents.

    `stops` must be sorted by `mile_marker`; each has `.truckstop.retail_price`.
    """
    stops = [s for s in stops if 0 < s.mile_marker < total_miles]

    position = 0.0
    price = Decimal("0")  # fuel already in the tank at the start is "free"
    fuel_miles = tank_range_miles  # starts full
    current = None  # None means "at the starting point"
    plan: list[FuelStop] = []

    def buy(miles: float):
        if current is None or miles <= 0:
            return
        gallons = _gallons(miles)
        cost = (gallons * price).quantize(CENTS, ROUND_HALF_UP)
        if plan and plan[-1].stop is current:
            plan[-1].gallons += gallons
            plan[-1].cost += cost
        else:
            plan.append(
                FuelStop(
                    stop=current, gallons=gallons, cost=cost, fuel_on_arrival_miles=fuel_miles
                )
            )

    while True:
        reachable = [s for s in stops if position < s.mile_marker <= position + tank_range_miles]
        cheaper = next((s for s in reachable if s.truckstop.retail_price < price), None)

        if cheaper:
            needed = cheaper.mile_marker - position
            if needed > fuel_miles:
                buy(needed - fuel_miles)
                fuel_miles = needed
            fuel_miles -= needed
            position, price, current = cheaper.mile_marker, cheaper.truckstop.retail_price, cheaper
            continue

        to_destination = total_miles - position
        if to_destination <= tank_range_miles:
            if to_destination > fuel_miles:
                buy(to_destination - fuel_miles)
            break

        if not reachable:
            raise ApplicationError(
                "No fuel station within range: the route cannot be completed.",
                extra={"stuck_at_mile": round(position, 1)},
            )

        buy(tank_range_miles - fuel_miles)
        fuel_miles = tank_range_miles
        # Cheapest reachable station; on a tie, the farthest one
        best = min(reachable, key=lambda s: (s.truckstop.retail_price, -s.mile_marker))
        fuel_miles -= best.mile_marker - position
        position, price, current = best.mile_marker, best.truckstop.retail_price, best

    plan = _fuel_stops_merge_small_savings(
        plan, min_saving=min_saving_per_stop, tank_range_miles=tank_range_miles
    )

    return FuelPlan(
        fuel_stops=plan,
        total_gallons=sum((f.gallons for f in plan), Decimal("0")),
        total_cost=sum((f.cost for f in plan), Decimal("0")),
    )
