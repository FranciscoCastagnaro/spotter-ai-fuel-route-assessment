from django.urls import path

from routing.apis import RoutePlanCreateApi
from routing.views import route_plan_map_view

app_name = "routing"

urlpatterns = [
    path("plans/", RoutePlanCreateApi.as_view(), name="plan-create"),
    path("plans/<str:plan_id>/map/", route_plan_map_view, name="plan-map"),
]
