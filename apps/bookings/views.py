from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError

from .models import Booking, BookingStatus
from .permissions import IsBookingTenant, IsBookingListingOwner
from .serializers import BookingSerializer

from apps.listings.models import Listing

class BookingViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """Bookings where the current user is the tenant or the listing owner.
    Use ?state=active or ?state=completed to filter."""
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
            queryset = queryset.filter(
                status__in=[BookingStatus.PENDING, BookingStatus.CONFIRMED],
                end_date__gte=today,
            )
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

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsBookingTenant])
    def cancel(self, request, pk=None):
        """Cancel the booking. Only the tenant can cancel, and only before the check-in date."""
        booking = self.get_object()
        if booking.status not in [BookingStatus.PENDING, BookingStatus.CONFIRMED]:
            return Response(
                {'detail': _('This booking cannot be cancelled.')},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if timezone.localdate() >= booking.start_date:
            return Response(
                {'detail': _('Bookings can be cancelled only before the check-in date.')},
                status=status.HTTP_400_BAD_REQUEST,
            )

        booking.status = BookingStatus.CANCELLED
        booking.cancelled_at = timezone.now()
        booking.save(update_fields=['status', 'cancelled_at', 'updated_at'])
        return Response(self.get_serializer(booking).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsBookingListingOwner])
    def confirm(self, request, pk=None):
        """Confirm a pending booking. Only the listing owner can confirm."""
        booking = self.get_object()

        if booking.status != BookingStatus.PENDING:
            return Response(
                {'detail': _('Only pending bookings can be confirmed.')},
                status=status.HTTP_400_BAD_REQUEST,
            )

        booking.status = BookingStatus.CONFIRMED
        booking.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(booking).data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsBookingListingOwner])
    def reject(self, request, pk=None):
        """Reject a pending booking. Only the listing owner can reject."""
        booking = self.get_object()  

        if booking.status != BookingStatus.PENDING:
            return Response(
                {'detail': _('Only pending bookings can be rejected.')},
                status=status.HTTP_400_BAD_REQUEST,
            )

        booking.status = BookingStatus.REJECTED
        booking.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(booking).data)