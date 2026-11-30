from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from django.db import transaction

from .models import Booking
from apps.listings.models import Listing


class BookingSerializer(serializers.ModelSerializer):
    listing_title = serializers.CharField(source='listing.title', read_only=True)
    tenant_name = serializers.CharField(source='tenant.username', read_only=True)

    class Meta:
        model = Booking
        fields = [
            'id',
            'listing',
            'listing_title',
            'tenant_name',
            'start_date',
            'end_date',
            'total_price',
            'status',
            'cancelled_at',
            'created_at',
        ]
        read_only_fields = ['id', 'total_price', 'status', 'cancelled_at', 'created_at']

    def validate(self, attrs):
        if self.instance is not None:
            return attrs

        if attrs['end_date'] <= attrs['start_date']:
            raise serializers.ValidationError(
                {'end_date': _('Check-out date must be after check-in date.')}
            )

        Booking(tenant=self.context['request'].user, **attrs).clean()
        return attrs

    def create(self, validated_data):
        with transaction.atomic():
            Listing.objects.select_for_update().get(pk=validated_data['listing'].pk)

            booking = Booking(**validated_data)
            if booking.get_overlapping_bookings().exists():
                raise serializers.ValidationError(_('These dates are already booked.'))

            booking.save()
            return booking