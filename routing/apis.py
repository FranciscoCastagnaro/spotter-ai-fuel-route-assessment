from django.urls import reverse
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from routing.serializers import route_plan_serialize
from routing.services.route_plans import route_plan_create


class RoutePlanCreateApi(APIView):
    class InputSerializer(serializers.Serializer):
        start = serializers.CharField(max_length=255)
        finish = serializers.CharField(max_length=255)

    def post(self, request):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        plan = route_plan_create(**serializer.validated_data)

        map_url = request.build_absolute_uri(
            reverse("routing:plan-map", kwargs={"plan_id": plan.plan_id})
        )
        # The output is complex (nested + GeoJSON), so it uses a serializer function,
        # as the styleguide suggests for "advanced serialization".
        data = route_plan_serialize(plan, map_url=map_url)

        return Response(data, status=status.HTTP_200_OK)
