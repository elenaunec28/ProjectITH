from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from .models import Review
from .permissions import IsReviewAuthorOrReadOnly
from .serializers import ReviewSerializer


class ReviewViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Reviews of listings. Use ?listing=<id> to filter.
    Reviews cannot be deleted; the author can edit a review within 30 days after check-out."""
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsReviewAuthorOrReadOnly]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def get_queryset(self):
        queryset = Review.objects.select_related('booking__tenant')
        listing_id = self.request.query_params.get('listing')
        if listing_id and listing_id.isdigit():
            queryset = queryset.filter(booking__listing_id=listing_id)
        return queryset