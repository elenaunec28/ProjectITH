from django.db import transaction
from django.db.models import Avg, Count, Q
from django.db.models.functions import Round
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from apps.analytics.models import ViewHistory, SearchHistory
from apps.bookings.models import BookingStatus, blocking_bookings_q

from .models import Listing
from .permissions import IsListingOwnerOrReadOnly
from .serializers import ListingDetailSerializer, ListingSerializer
from .filters import ListingFilter

class ListingViewSet(viewsets.ModelViewSet):
    """Объявления о жилье. Смотреть и искать может любой;
    создавать — вошедший пользователь; изменять, удалять и выключать — только владелец."""
    permission_classes = [IsAuthenticatedOrReadOnly, IsListingOwnerOrReadOnly]
    filterset_class = ListingFilter
    search_fields = ['title', 'description']
    ordering_fields = ['price', 'created_at', 'views_count', 'reviews_count']
    ordering = ['-created_at']

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ListingDetailSerializer
        return ListingSerializer

    def get_queryset(self):
        queryset = Listing.objects.select_related('owner')

        if self.action == 'list':
            queryset = queryset.annotate(
                views_count=Count('views', distinct=True),
                reviews_count=Count('bookings__review', distinct=True),
            )
        elif self.action == 'retrieve':
            queryset = queryset.annotate(
                avg_rating=Round(Avg('bookings__review__rating'), 1),
                reviews_count=Count('bookings__review'),
            )

        user = self.request.user
        if user.is_authenticated:
            return queryset.filter(Q(is_active=True) | Q(owner=user))
        return queryset.filter(is_active=True)

    def list(self, request, *args, **kwargs):
        """Список активных объявлений с поиском, фильтрами и сортировкой.
        Поисковые запросы сохраняются в историю."""
        keyword = request.query_params.get('search', '').strip()
        if keyword and 'page' not in request.query_params:
            SearchHistory.objects.create(
                keyword=keyword,
                user=request.user if request.user.is_authenticated else None,
            )
        return super().list(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        """Объявление со средним рейтингом. Просмотр сохраняется в историю, кроме просмотров владельца."""
        listing = self.get_object()
        user = request.user
        is_owner = user.is_authenticated and listing.owner_id == user.id
        if not is_owner:
            ViewHistory.objects.create(
                listing=listing,
                user=user if user.is_authenticated else None,
            )
        return Response(self.get_serializer(listing).data)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def perform_destroy(self, instance):
        with transaction.atomic():
            Listing.objects.select_for_update().get(pk=instance.pk)

            has_active_bookings = instance.bookings.filter(
                blocking_bookings_q(),
                end_date__gte=timezone.localdate(),
            ).exists()
            if has_active_bookings:
                raise ValidationError(
                    _('This listing has active bookings and cannot be deleted. Deactivate it instead.')
                )

            instance.delete()

    @action(detail=True, methods=['post'])
    def toggle_active(self, request, pk=None):
        """Включить или выключить объявление. Только владелец."""
        listing = self.get_object()
        listing.is_active = not listing.is_active
        listing.save(update_fields=['is_active', 'updated_at'])
        return Response(self.get_serializer(listing).data)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def my(self, request):
        """Все объявления текущего пользователя, включая неактивные."""
        listings = Listing.objects.filter(owner=request.user)
        page = self.paginate_queryset(listings)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)