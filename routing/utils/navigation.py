"""Deep links that open the trip in a navigation app. No API key needed."""

from urllib.parse import urlencode

GOOGLE_MAPS_DIR_URL = "https://www.google.com/maps/dir/"
WAZE_URL = "https://waze.com/ul"
# Google Maps accepts up to 9 waypoints per link (3 in some mobile browsers),
# so longer trips are split into several consecutive links.
GOOGLE_MAPS_MAX_WAYPOINTS = 9


def truckstop_search_text(truckstop) -> str:
    # The CSV addresses are highway exits ("I-57, EXIT 53"), which Google Maps
    # resolves to the real station, much more precisely than our city coordinates.
    text = f"{truckstop.name}, {truckstop.address}, {truckstop.city}, {truckstop.state}"
    return text.replace("|", " ")


def google_maps_directions_urls(*, origin: str, destination: str, waypoints: list[str]) -> list[str]:
    """One link for the whole trip, or several consecutive ones if there are many stops."""
    urls = []
    legs = [waypoints[i:i + GOOGLE_MAPS_MAX_WAYPOINTS] for i in
            range(0, len(waypoints), GOOGLE_MAPS_MAX_WAYPOINTS)] or [[]]
    leg_origin = origin
    for index, leg in enumerate(legs):
        is_last = index == len(legs) - 1
        leg_destination = destination if is_last else leg[-1]
        leg_waypoints = leg if is_last else leg[:-1]
        params = {
            "api": 1,
            "origin": leg_origin,
            "destination": leg_destination,
            "travelmode": "driving",
        }
        if leg_waypoints:
            params["waypoints"] = "|".join(leg_waypoints)
        urls.append(f"{GOOGLE_MAPS_DIR_URL}?{urlencode(params)}")
        leg_origin = leg_destination
    return urls


def google_maps_navigate_url(*, destination: str) -> str:
    """Turn-by-turn navigation from the driver's current location to one stop."""
    params = {"api": 1, "destination": destination, "travelmode": "driving", "dir_action": "navigate"}
    return f"{GOOGLE_MAPS_DIR_URL}?{urlencode(params)}"


def waze_navigate_url(*, destination: str) -> str:
    """Waze only supports a single destination, so this is per stop."""
    return f"{WAZE_URL}?{urlencode({'q': destination, 'navigate': 'yes'})}"
