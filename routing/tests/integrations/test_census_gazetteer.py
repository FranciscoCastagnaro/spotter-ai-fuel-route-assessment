import tempfile

from django.test import SimpleTestCase

from routing.integrations.census_gazetteer import city_name_normalize, gazetteer_lookup_build

GAZETTEER = """USPS|GEOID|NAME|INTPTLAT|INTPTLONG    
GA|1|Augusta-Richmond County consolidated government (balance)|33.36|-82.07
CO|2|Cañon City city|38.44|-105.22
FL|3|St. Johns CDP|30.08|-81.55
TX|4|Hooks city|33.47|-94.28
"""


class CityNameNormalizeTests(SimpleTestCase):
    def test_spelling_variants_match(self):
        self.assertEqual(city_name_normalize("Saint Johns"), city_name_normalize("St. Johns"))
        self.assertEqual(city_name_normalize("Mc Calla"), city_name_normalize("McCalla"))
        self.assertEqual(city_name_normalize("Canon City"), city_name_normalize("Cañon City"))


class GazetteerLookupBuildTests(SimpleTestCase):
    def setUp(self):
        self.file = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8")
        self.file.write(GAZETTEER)
        self.file.close()
        self.lookup = gazetteer_lookup_build(paths=[self.file.name])

    def get(self, state, city):
        return self.lookup.get((state, city_name_normalize(city)))

    def test_strips_the_census_type_suffix(self):
        self.assertEqual(self.get("TX", "Hooks"), (33.47, -94.28))

    def test_matches_consolidated_cities_by_their_first_name(self):
        self.assertEqual(self.get("GA", "Augusta"), (33.36, -82.07))

    def test_matches_accents_and_abbreviations(self):
        self.assertEqual(self.get("CO", "Canon City"), (38.44, -105.22))
        self.assertEqual(self.get("FL", "Saint Johns"), (30.08, -81.55))

    def test_state_is_part_of_the_key(self):
        self.assertIsNone(self.get("OK", "Hooks"))
