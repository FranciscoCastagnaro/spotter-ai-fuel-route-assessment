"""Reads the US Census Gazetteer files (places + county subdivisions) into a city lookup."""

import csv
import re
import unicodedata
from collections.abc import Iterator

# Gazetteer names end with a type: "Gila Bend town", "Tomah city", "Big Cabin CDP"
LSAD_TOKEN = re.compile(r"^(\(.*\)|[a-z].*|CDP)$")

CityKey = tuple[str, str]  # (state, normalized city name)
Coords = tuple[float, float]  # (lat, lon)


def _strip_lsad(name: str) -> str:
    tokens = name.split()
    while len(tokens) > 1 and LSAD_TOKEN.match(tokens[-1]):
        tokens.pop()
    return " ".join(tokens)


def city_name_normalize(name: str) -> str:
    # "Cañon City" -> "canoncity", "Saint Johns" -> "stjohns", "Mc Calla" -> "mccalla"
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    name = name.lower().replace(".", "")
    name = re.sub(r"\bsaint\b", "st", name)
    name = re.sub(r"\bfort\b", "ft", name)
    name = re.sub(r"\bmount\b", "mt", name)
    return re.sub(r"[^a-z0-9]", "", name)


def _gazetteer_read(path: str) -> Iterator[tuple[str, str, Coords]]:
    # 2025 Gazetteer files are pipe-delimited
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.DictReader(f, delimiter="|")
        reader.fieldnames = [h.strip() for h in reader.fieldnames]
        for row in reader:
            coords = (float(row["INTPTLAT"]), float(row["INTPTLONG"]))
            yield row["USPS"], _strip_lsad(row["NAME"]), coords


def gazetteer_lookup_build(*, paths: list[str]) -> dict[CityKey, Coords]:
    entries = [entry for path in paths for entry in _gazetteer_read(path)]
    lookup: dict[CityKey, Coords] = {}
    # Exact names first (places before county subdivisions)...
    for state, name, coords in entries:
        lookup.setdefault((state, city_name_normalize(name)), coords)
    # ...then aliases: "Augusta-Richmond County" -> "Augusta", "Boise City" -> "Boise"
    for state, name, coords in entries:
        for alias in (name.split("-")[0], re.sub(r" City$", "", name)):
            lookup.setdefault((state, city_name_normalize(alias)), coords)
    return lookup
