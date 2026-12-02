from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.analytics.models import SearchHistory, ViewHistory
from apps.core.test_utils import create_listing, create_user


class AnalyticsTests(APITestCase):

    def test_keyword_is_normalized(self):
        search = SearchHistory.objects.create(keyword='  Berlin ')

        self.assertEqual(search.keyword, 'berlin')

    def test_popular_searches_sorted_by_count(self):
        for keyword in ['berlin', 'berlin', 'berlin', 'munich']:
            SearchHistory.objects.create(keyword=keyword)

        response = self.client.get(reverse('popular-searches'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0], {'keyword': 'berlin', 'count': 3})
        self.assertEqual(response.data[1], {'keyword': 'munich', 'count': 1})

    def test_popular_listings_sorted_by_views(self):
        owner = create_user()
        less_viewed = create_listing(owner, title='Less viewed')
        most_viewed = create_listing(owner, title='Most viewed')
        ViewHistory.objects.create(listing=less_viewed)
        for _ in range(3):
            ViewHistory.objects.create(listing=most_viewed)

        response = self.client.get(reverse('popular-listings'))
        ids = [item['id'] for item in response.data['results']]

        self.assertEqual(ids, [most_viewed.pk, less_viewed.pk])