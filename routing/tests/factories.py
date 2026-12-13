from decimal import Decimal
from types import SimpleNamespace

from routing.models import Truckstop


def stop_on_route(name: str, mile: float, price: str) -> SimpleNamespace:
    """A lightweight stand-in for StopOnRoute, for the pure fuel-plan tests."""
    return SimpleNamespace(
        mile_marker=mile, truckstop=SimpleNamespace(name=name, retail_price=Decimal(price))
    )


def truckstop_create(**overrides) -> Truckstop:
    data = {
        "opis_id": Truckstop.objects.count() + 1,
        "name": "TEST TRUCK STOP",
        "address": "I-35, EXIT 1",
        "city": "Testville",
        "state": "TX",
        "retail_price": Decimal("3.000"),
        "latitude": None,
        "longitude": None,
    }
    data.update(overrides)
    stop = Truckstop(**data)
    stop.full_clean()
    stop.save()
    return stop
