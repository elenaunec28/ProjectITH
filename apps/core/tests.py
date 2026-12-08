from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.core.test_utils import DEFAULT_PASSWORD, create_listing, create_user


class AuthRequiredMiddlewareTests(APITestCase):

    def setUp(self):
        self.user = create_user()
        self.listing = create_listing(self.user)

    def test_anonymous_cannot_access_bookings(self):
        response = self.client.get(reverse('booking-list'))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_anonymous_can_read_listings(self):
        response = self.client.get(reverse('listing-list'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_anonymous_cannot_delete_listing(self):
        response = self.client.delete(reverse('listing-detail', args=[self.listing.pk]))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_jwt_token_passes_middleware(self):
        login = self.client.post(reverse('login'), {'email': self.user.email, 'password': DEFAULT_PASSWORD})
        token = login.data['access']

        response = self.client.get(reverse('booking-list'), HTTP_AUTHORIZATION=f'Bearer {token}')

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_invalid_token_is_rejected(self):
        response = self.client.get(reverse('booking-list'), HTTP_AUTHORIZATION='Bearer wrong-token')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)