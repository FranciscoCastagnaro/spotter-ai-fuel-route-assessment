from django.http import Http404
from django.shortcuts import render

from routing.selectors import route_plan_get
from routing.serializers import route_plan_geojson_serialize, route_plan_navigation_serialize


def route_plan_map_view(request, plan_id: str):
    """Interactive Leaflet map for a plan computed by the API. Makes no external API calls."""
    plan = route_plan_get(plan_id=plan_id)
    if plan is None:
        raise Http404("Route plan not found or expired. Request it again from the API.")

    context = {
        "plan": plan,
        "geojson": route_plan_geojson_serialize(plan),
        "navigation": route_plan_navigation_serialize(plan),
    }
    return render(request, "routing/route_plan_map.html", context)
