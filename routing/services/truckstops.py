import csv
import time
from dataclasses import dataclass, field
from decimal import Decimal

from django.db import transaction

from routing.integrations.census_gazetteer import city_name_normalize, gazetteer_lookup_build
from routing.integrations.nominatim import nominatim_city_geocode
from routing.models import Truckstop

US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL",
    "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE",
    "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD",
    "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}


@dataclass
class GeocodingResult:
    cities_total: int
    cities_matched_gazetteer: int
    stops_total: int
    stops_geocoded: int
    cities_not_found: list[tuple[str, str]] = field(default_factory=list)


@transaction.atomic
def truckstops_import_from_csv(*, csv_path: str) -> int:
    """
    Load the fuel prices CSV. The same truck stop appears in several rows
    (one per rack), so we keep a single row per OPIS ID with the lowest price.
    Safe to re-run: prices are updated, coordinates are never touched.
    """
    stops: dict[int, Truckstop] = {}

    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            opis_id = int(row["OPIS Truckstop ID"])
            price = Decimal(row["Retail Price"])

            current = stops.get(opis_id)
            if current is None or price < current.retail_price:
                stops[opis_id] = Truckstop(
                    opis_id=opis_id,
                    name=row["Truckstop Name"].strip(),
                    address=row["Address"].strip(),
                    city=row["City"].strip(),
                    state=row["State"].strip(),
                    retail_price=price,
                )

    Truckstop.objects.bulk_create(
        stops.values(),
        update_conflicts=True,
        unique_fields=["opis_id"],
        update_fields=["name", "address", "city", "state", "retail_price", "updated_at"],
    )
    return len(stops)


@transaction.atomic
def truckstops_geocode(
    *, places_path: str, cousubs_path: str | None = None, use_nominatim: bool = False
) -> GeocodingResult:
    """
    The CSV addresses are highway exits, so stops are geocoded by city + state:
    first offline with the Census Gazetteer, then (optionally) Nominatim for the leftovers.
    Routes are USA-only, so stops outside the USA get no coordinates.
    """
    paths = [p for p in (places_path, cousubs_path) if p]
    lookup = gazetteer_lookup_build(paths=paths)

    Truckstop.objects.exclude(state__in=US_STATES).update(latitude=None, longitude=None)
    stops = list(Truckstop.objects.filter(state__in=US_STATES))
    cities = {(s.state, s.city) for s in stops}

    coords: dict[tuple[str, str], tuple[float, float]] = {}
    for state, city in cities:
        hit = lookup.get((state, city_name_normalize(city)))
        if hit:
            coords[(state, city)] = hit
    matched_gazetteer = len(coords)

    if use_nominatim:
        for state, city in cities - coords.keys():
            hit = nominatim_city_geocode(city=city, state=state)
            if hit:
                coords[(state, city)] = hit
            time.sleep(1)  # Nominatim's usage policy: max 1 request per second

    to_update = []
    for stop in stops:
        hit = coords.get((stop.state, stop.city))
        if hit:
            stop.latitude, stop.longitude = hit
            to_update.append(stop)
    Truckstop.objects.bulk_update(to_update, ["latitude", "longitude"], batch_size=500)

    return GeocodingResult(
        cities_total=len(cities),
        cities_matched_gazetteer=matched_gazetteer,
        stops_total=len(stops),
        stops_geocoded=len(to_update),
        cities_not_found=sorted(cities - coords.keys()),
    )
