from django.utils import timezone
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import Review, REVIEW_PERIOD


class ReviewSerializer(serializers.ModelSerializer):
    """Отзыв и оценка к завершённому бронированию. Один отзыв на бронирование;
    удалить нельзя, редактировать можно 30 дней после выезда."""
    author_name = serializers.CharField(source='booking.tenant.username', read_only=True)
    listing = serializers.IntegerField(source='booking.listing_id', read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'booking', 'listing', 'author_name', 'rating', 'text', 'created_at']
        read_only_fields = ['id', 'created_at']

    def validate_booking(self, booking):
        if self.instance is not None and booking != self.instance.booking:
            raise serializers.ValidationError(_('The booking of a review cannot be changed.'))
        if booking.tenant_id != self.context['request'].user.id:
            raise serializers.ValidationError(_('You can review only your own bookings.'))
        return booking

    def validate(self, attrs):
        if self.instance is not None:
            if self.instance.booking.end_date + REVIEW_PERIOD < timezone.localdate():
                raise serializers.ValidationError(_('The review can no longer be edited.'))
            return attrs

        review = Review(**attrs)
        try:
            review.clean()
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages)

        return attrs