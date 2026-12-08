from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .models import Booking, BookingStatus, blocking_bookings_q
from .permissions import IsBookingParticipant, IsBookingListingOwner
from .serializers import BookingSerializer

from apps.listings.models import Listing

class BookingViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Бронирования, где текущий пользователь — арендатор или владелец объявления.
    Фильтр: ?state=active или ?state=completed."""
    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def get_queryset(self):
        user = self.request.user
        queryset = Booking.objects.select_related('listing', 'tenant').filter(
            Q(tenant=user) | Q(listing__owner=user)
        )

        state = self.request.query_params.get('state')
        today = timezone.localdate()
        if state == 'active':
            queryset = queryset.filter(blocking_bookings_q(), end_date__gte=today)
        elif state == 'completed':
            queryset = queryset.filter(status=BookingStatus.CONFIRMED, end_date__lt=today)

        return queryset

    def perform_create(self, serializer):
        listing_id = serializer.validated_data['listing'].pk

        with transaction.atomic():
            listing = Listing.objects.select_for_update().filter(pk=listing_id).first()
            if listing is None or not listing.is_active:
                raise ValidationError(_('This listing is not available.'))

            booking = Booking(tenant=self.request.user, **serializer.validated_data)
            if booking.get_overlapping_bookings().exists():
                raise ValidationError(_('These dates are already booked.'))

            serializer.save(tenant=self.request.user)

    def get_locked_booking(self):
        booking = self.get_object()
        return Booking.objects.select_related('listing').select_for_update().get(pk=booking.pk)

    def error_response(self, message):
        return Response({'detail': message}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsBookingParticipant])
    def cancel(self, request, pk=None):
        """Отменить бронирование до дня заезда. Арендатор может отменить ожидающее или подтверждённое,
        владелец — только подтверждённое."""
        with transaction.atomic():
            booking = self.get_locked_booking()
            is_tenant = booking.tenant_id == request.user.id
            allowed = [BookingStatus.PENDING, BookingStatus.CONFIRMED] if is_tenant else [BookingStatus.CONFIRMED]

            if booking.status not in allowed or booking.is_pending_expired:
                return self.error_response(_('This booking cannot be cancelled.'))
            if timezone.localdate() >= booking.start_date:
                return self.error_response(_('Bookings can be cancelled only before the check-in date.'))

            booking.status = BookingStatus.CANCELLED
            booking.cancelled_at = timezone.now()
            booking.save(update_fields=['status', 'cancelled_at', 'updated_at'])

        return Response(self.get_serializer(booking).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsBookingListingOwner])
    def confirm(self, request, pk=None):
        """Подтвердить ожидающее бронирование. Только владелец объявления,
        до даты заезда и в течение 48 часов после заявки."""
        with transaction.atomic():
            booking = self.get_locked_booking()

            if booking.status != BookingStatus.PENDING:
                return self.error_response(_('Only pending bookings can be confirmed.'))
            if booking.start_date < timezone.localdate():
                return self.error_response(_('The check-in date has already passed.'))
            if booking.is_pending_expired:
                return self.error_response(_('This booking request has expired.'))

            booking.status = BookingStatus.CONFIRMED
            booking.save(update_fields=['status', 'updated_at'])

        return Response(self.get_serializer(booking).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsBookingListingOwner])
    def reject(self, request, pk=None):
        """Отклонить ожидающее бронирование. Только владелец объявления."""
        with transaction.atomic():
            booking = self.get_locked_booking()

            if booking.status != BookingStatus.PENDING:
                return self.error_response(_('Only pending bookings can be rejected.'))

            booking.status = BookingStatus.REJECTED
            booking.save(update_fields=['status', 'updated_at'])

        return Response(self.get_serializer(booking).data)