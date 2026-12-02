from rest_framework import serializers

from .models import Listing


class ListingSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source='owner.username', read_only=True)
    """Property listing. The owner is set automatically to the current user."""

    class Meta:
        model = Listing
        fields = [
            'id',
            'owner_name',
            'title',
            'description',
            'city',
            'district',
            'address',
            'price',
            'rooms',
            'property_type',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'is_active', 'created_at', 'updated_at']


class ListingDetailSerializer(ListingSerializer):
    """Full listing details with average rating and number of reviews."""
    avg_rating = serializers.FloatField(read_only=True)
    reviews_count = serializers.IntegerField(read_only=True)

    class Meta(ListingSerializer.Meta):
        fields = ListingSerializer.Meta.fields + ['avg_rating', 'reviews_count']