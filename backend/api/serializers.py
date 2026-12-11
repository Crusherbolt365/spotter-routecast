from datetime import timedelta, timezone
import math
from django.utils import timezone as clock
from rest_framework import serializers


class PlanInput(serializers.Serializer):
    origin = serializers.CharField(min_length=2, max_length=180)
    destination = serializers.CharField(min_length=2, max_length=180)
    departure = serializers.CharField()
    load_lb = serializers.FloatField(min_value=0, max_value=100000)
    spacing_mi = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_load_lb(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError("Load must be a finite number of pounds.")
        return value

    def validate_departure(self, value):
        from datetime import datetime

        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise serializers.ValidationError("Use an ISO date/time with UTC offset.") from exc
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise serializers.ValidationError("Departure must include a UTC offset.")
        dt = dt.astimezone(timezone.utc)
        now = clock.now()
        if not now - timedelta(hours=1) <= dt <= now + timedelta(days=13):
            raise serializers.ValidationError("Choose a departure between now minus one hour and 13 days ahead.")
        return dt

    def validate(self, attrs):
        if attrs["origin"].strip().casefold() == attrs["destination"].strip().casefold():
            raise serializers.ValidationError("Choose different origin and destination locations.")
        return attrs
