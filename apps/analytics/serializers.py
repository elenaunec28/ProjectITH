from rest_framework import serializers


class PopularSearchSerializer(serializers.Serializer):
    """Search keyword and how many times it was searched."""
    keyword = serializers.CharField()
    count = serializers.IntegerField()