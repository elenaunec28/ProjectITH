from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.bookings.models import Booking, BookingStatus, PENDING_RESPONSE_TIME
from apps.core.test_utils import create_booking, create_listing, create_user, days_from_today


class BookingCreateTests(APITestCase):

    def setUp(self):
        self.owner = create_user()
        self.tenant = create_user(email='boris@mail.de', username='boris')
        self.listing = create_listing(self.owner)
        self.url = reverse('booking-list')
        self.client.force_authenticate(self.tenant)

    def book(self, start_in, nights=3, user=None):
        if user:
            self.client.force_authenticate(user)
        return self.client.post(self.url, {
            'listing': self.listing.pk,
            'start_date': days_from_today(start_in).isoformat(),
            'end_date': days_from_today(start_in + nights).isoformat(),
        })

    def test_create_booking(self):
        response = self.book(start_in=10)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], BookingStatus.PENDING)
        self.assertEqual(response.data['total_price'], '240.00')
        self.assertEqual(Booking.objects.get().tenant, self.tenant)

    def test_cannot_book_in_the_past(self):
        response = self.book(start_in=-1)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_book_too_far_ahead(self):
        response = self.book(start_in=400)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_end_date_must_be_after_start_date(self):
        response = self.book(start_in=10, nights=0)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_book_own_listing(self):
        response = self.book(start_in=10, user=self.owner)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_book_inactive_listing(self):
        self.listing.is_active = False
        self.listing.save()
        response = self.book(start_in=10)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_book_overlapping_dates(self):
        create_booking(self.tenant, self.listing, start_in=10, nights=3)
        response = self.book(start_in=11, nights=3)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_can_book_when_checkin_equals_previous_checkout(self):
        create_booking(self.tenant, self.listing, start_in=10, nights=3)
        response = self.book(start_in=13, nights=3)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_expired_request_does_not_block_dates(self):
        old = create_booking(self.tenant, self.listing, start_in=10, nights=3)
        Booking.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - PENDING_RESPONSE_TIME - timedelta(hours=1)
        )
        response = self.book(start_in=10, nights=3)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_expire_command(self):
        old = create_booking(self.tenant, self.listing, start_in=10, nights=3)
        Booking.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - PENDING_RESPONSE_TIME - timedelta(hours=1)
        )
        call_command('expire_bookings')
        old.refresh_from_db()

        self.assertEqual(old.status, BookingStatus.EXPIRED)


class BookingActionTests(APITestCase):

    def setUp(self):
        self.owner = create_user()
        self.tenant = create_user(email='boris@mail.de', username='boris')
        self.stranger = create_user(email='clara@mail.de', username='clara')
        self.listing = create_listing(self.owner)
        self.booking = create_booking(self.tenant, self.listing)

    def action(self, name, user):
        self.client.force_authenticate(user)
        return self.client.post(reverse(f'booking-{name}', args=[self.booking.pk]))

    def test_owner_can_confirm(self):
        response = self.action('confirm', self.owner)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, BookingStatus.CONFIRMED)

    def test_tenant_cannot_confirm(self):
        response = self.action('confirm', self.tenant)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_can_reject(self):
        response = self.action('reject', self.owner)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, BookingStatus.REJECTED)

    def test_cannot_confirm_twice(self):
        self.action('confirm', self.owner)
        response = self.action('confirm', self.owner)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_tenant_can_cancel(self):
        response = self.action('cancel', self.tenant)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, BookingStatus.CANCELLED)
        self.assertIsNotNone(self.booking.cancelled_at)

    def test_owner_cannot_cancel_pending(self):
        response = self.action('cancel', self.owner)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_owner_can_cancel_confirmed(self):
        self.booking.status = BookingStatus.CONFIRMED
        self.booking.save()
        response = self.action('cancel', self.owner)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_cannot_confirm_after_checkin_date(self):
        self.booking.start_date = days_from_today(-1)
        self.booking.save()
        response = self.action('confirm', self.owner)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_confirm_expired_request(self):
        Booking.objects.filter(pk=self.booking.pk).update(
            created_at=timezone.now() - PENDING_RESPONSE_TIME - timedelta(hours=1)
        )
        response = self.action('confirm', self.owner)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_confirm_cancelled_booking(self):
        self.action('cancel', self.tenant)
        response = self.action('confirm', self.owner)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_stranger_cannot_see_booking(self):
        self.client.force_authenticate(self.stranger)
        response = self.client.get(reverse('booking-detail', args=[self.booking.pk]))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class BookingListTests(APITestCase):

    def setUp(self):
        owner = create_user()
        self.tenant = create_user(email='boris@mail.de', username='boris')
        listing = create_listing(owner)
        self.active = create_booking(self.tenant, listing, start_in=10)
        self.completed = create_booking(
            self.tenant, listing, start_in=-10, status=BookingStatus.CONFIRMED,
        )
        self.url = reverse('booking-list')
        self.client.force_authenticate(self.tenant)

    def result_ids(self, state):
        return [item['id'] for item in self.client.get(self.url, {'state': state}).data['results']]

    def test_active_bookings(self):
        self.assertEqual(self.result_ids('active'), [self.active.pk])

    def test_completed_bookings(self):
        self.assertEqual(self.result_ids('completed'), [self.completed.pk])