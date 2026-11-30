from django.db.models import Avg, Count, Q
from django.db.models.functions import Round
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from apps.analytics.models import ViewHistory
from apps.bookings.models import BookingStatus

from .models import Listing
from .permissions import IsListingOwnerOrReadOnly
from .serializers import ListingDetailSerializer, ListingSerializer


class ListingViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticatedOrReadOnly, IsListingOwnerOrReadOnly]

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ListingDetailSerializer
        return ListingSerializer

    def get_queryset(self):
        queryset = Listing.objects.select_related('owner')

        if self.action == 'retrieve':
            queryset = queryset.annotate(
                avg_rating=Round(Avg('bookings__review__rating'), 1),
                reviews_count=Count('bookings__review'),
            )

        user = self.request.user
        if user.is_authenticated:
            return queryset.filter(Q(is_active=True) | Q(owner=user))
        return queryset.filter(is_active=True)

    def retrieve(self, request, *args, **kwargs):
        listing = self.get_object()
        ViewHistory.objects.create(
            listing=listing,
            user=request.user if request.user.is_authenticated else None,
        )
        return Response(self.get_serializer(listing).data)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def perform_destroy(self, instance):
        has_active_bookings = instance.bookings.filter(
            status__in=[BookingStatus.PENDING, BookingStatus.CONFIRMED],
            end_date__gte=timezone.localdate(),
        ).exists()
        if has_active_bookings:
            raise ValidationError(
                _('This listing has active bookings and cannot be deleted. Deactivate it instead.')
            )
        instance.delete()

    @action(detail=True, methods=['post'])
    def toggle_active(self, request, pk=None):
        listing = self.get_object()
        listing.is_active = not listing.is_active
        listing.save(update_fields=['is_active', 'updated_at'])
        return Response(self.get_serializer(listing).data)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def my(self, request):
        listings = Listing.objects.filter(owner=request.user)
        page = self.paginate_queryset(listings)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)