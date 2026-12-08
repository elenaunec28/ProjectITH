from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.analytics.models import SearchHistory, ViewHistory
from apps.bookings.models import BookingStatus
from apps.core.test_utils import create_booking, create_listing, create_user
from apps.listings.models import Listing
from apps.reviews.models import Review


class ListingPermissionTests(APITestCase):

    def setUp(self):
        self.owner = create_user()
        self.other = create_user(email='boris@mail.de', username='boris')
        self.listing = create_listing(self.owner)
        self.list_url = reverse('listing-list')
        self.detail_url = reverse('listing-detail', args=[self.listing.pk])

    def test_anonymous_can_view_list(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_anonymous_cannot_create(self):
        response = self.client.post(self.list_url, {'title': 'Test'})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_sets_current_user_as_owner(self):
        self.client.force_login(self.other)
        data = {
            'title': 'Studio in Munich',
            'description': 'Small and bright',
            'city': 'Munich',
            'price': '60.00',
            'rooms': 1,
            'property_type': 'studio',
        }
        response = self.client.post(self.list_url, data)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        listing = Listing.objects.get(pk=response.data['id'])
        self.assertEqual(listing.owner, self.other)

    def test_price_must_be_positive(self):
        self.client.force_login(self.owner)
        data = {
            'title': 'Free flat', 'description': 'x', 'city': 'Berlin',
            'price': '0', 'rooms': 1, 'property_type': 'studio',
        }
        response = self.client.post(self.list_url, data)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_can_update(self):
        self.client.force_login(self.owner)
        response = self.client.patch(self.detail_url, {'title': 'New title'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.title, 'New title')

    def test_non_owner_cannot_update(self):
        self.client.force_login(self.other)
        response = self.client.patch(self.detail_url, {'title': 'Hacked'})

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_toggle_active(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse('listing-toggle-active', args=[self.listing.pk]))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.listing.refresh_from_db()
        self.assertFalse(self.listing.is_active)

    def test_non_owner_cannot_toggle_active(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse('listing-toggle-active', args=[self.listing.pk]))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_inactive_listing_hidden_from_others_but_visible_to_owner(self):
        self.listing.is_active = False
        self.listing.save()

        self.client.force_login(self.other)
        other_ids = [item['id'] for item in self.client.get(self.list_url).data['results']]
        self.client.force_login(self.owner)
        owner_ids = [item['id'] for item in self.client.get(self.list_url).data['results']]

        self.assertNotIn(self.listing.pk, other_ids)
        self.assertIn(self.listing.pk, owner_ids)

    def test_delete_is_soft(self):
        self.client.force_login(self.owner)
        response = self.client.delete(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Listing.objects.filter(pk=self.listing.pk).exists())
        self.assertIsNotNone(Listing.all_objects.get(pk=self.listing.pk).deleted_at)

    def test_cannot_delete_listing_with_active_booking(self):
        create_booking(self.other, self.listing)
        self.client.force_login(self.owner)
        response = self.client.delete(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Listing.objects.filter(pk=self.listing.pk).exists())


class ListingDetailTests(APITestCase):

    def setUp(self):
        self.owner = create_user()
        self.tenant = create_user(email='boris@mail.de', username='boris')
        self.listing = create_listing(self.owner)
        self.url = reverse('listing-detail', args=[self.listing.pk])

    def test_retrieve_records_view(self):
        self.client.get(self.url)

        self.assertEqual(ViewHistory.objects.filter(listing=self.listing).count(), 1)

    def test_retrieve_shows_average_rating(self):
        for rating in (5, 4):
            booking = create_booking(
                self.tenant, self.listing, start_in=-10 - rating * 5, status=BookingStatus.CONFIRMED,
            )
            Review.objects.create(booking=booking, rating=rating)

        response = self.client.get(self.url)

        self.assertEqual(response.data['avg_rating'], 4.5)
        self.assertEqual(response.data['reviews_count'], 2)

    def test_owner_view_is_not_counted(self):
        self.client.force_login(self.owner)
        self.client.get(self.url)

        self.assertEqual(ViewHistory.objects.count(), 0)

    def test_repeated_views_are_counted_once(self):
        self.client.get(self.url)
        self.client.get(self.url)
        self.client.get(self.url)

        self.assertEqual(ViewHistory.objects.filter(listing=self.listing).count(), 1)

class ListingFilterTests(APITestCase):

    def setUp(self):
        owner = create_user()
        self.berlin = create_listing(owner, city='Berlin', price=Decimal('50.00'), rooms=1)
        self.munich = create_listing(
            owner, city='Munich', price=Decimal('150.00'), rooms=3,
            title='Big house', description='Garden', property_type='house',
        )
        self.url = reverse('listing-list')

    def result_ids(self, params):
        return [item['id'] for item in self.client.get(self.url, params).data['results']]

    def test_filter_by_city_case_insensitive(self):
        self.assertEqual(self.result_ids({'city': 'berlin'}), [self.berlin.pk])

    def test_filter_by_price_range(self):
        self.assertEqual(self.result_ids({'min_price': 100, 'max_price': 200}), [self.munich.pk])

    def test_filter_by_rooms_range(self):
        self.assertEqual(self.result_ids({'min_rooms': 2}), [self.munich.pk])

    def test_filter_by_property_type(self):
        self.assertEqual(self.result_ids({'property_type': 'house'}), [self.munich.pk])

    def test_search_in_title_and_description(self):
        self.assertEqual(self.result_ids({'search': 'balcony'}), [self.berlin.pk])
        self.assertEqual(self.result_ids({'search': 'garden'}), [self.munich.pk])

    def test_ordering_by_price(self):
        self.assertEqual(self.result_ids({'ordering': 'price'}), [self.berlin.pk, self.munich.pk])
        self.assertEqual(self.result_ids({'ordering': '-price'}), [self.munich.pk, self.berlin.pk])

    def test_search_is_saved_to_history(self):
        self.client.get(self.url, {'search': '  Balcony '})

        self.assertEqual(SearchHistory.objects.count(), 1)
        self.assertEqual(SearchHistory.objects.first().keyword, 'balcony')