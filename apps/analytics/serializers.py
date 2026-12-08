from rest_framework import serializers


class PopularSearchSerializer(serializers.Serializer):
    """Поисковый запрос и сколько раз его искали."""
    keyword = serializers.CharField()
    count = serializers.IntegerField()