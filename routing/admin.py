from django.contrib import admin

from routing.models import Truckstop


@admin.register(Truckstop)
class TruckstopAdmin(admin.ModelAdmin):
    list_display = ("opis_id", "name", "city", "state", "retail_price", "latitude", "longitude")
    list_filter = ("state",)
    search_fields = ("name", "city", "opis_id")
