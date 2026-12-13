from django.db import models

from core.models import BaseModel


class Truckstop(BaseModel):
    opis_id = models.IntegerField(unique=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    retail_price = models.DecimalField(max_digits=6, decimal_places=3)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["latitude", "longitude"])]
        constraints = [
            models.CheckConstraint(
                name="truckstop_retail_price_positive",
                condition=models.Q(retail_price__gt=0),
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.city}, {self.state}) ${self.retail_price}"

    @property
    def is_geocoded(self) -> bool:
        return self.latitude is not None and self.longitude is not None
