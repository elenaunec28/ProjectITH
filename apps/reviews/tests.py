from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.bookings.models import BookingStatus
from apps.core.test_utils import create_booking, create_listing, create_user
from apps.reviews.models import Review


class ReviewTests(APITestCase):

    def setUp(self):
        self.owner = create_user()
        self.tenant = create_user(email='boris@mail.de', username='boris')
        self.stranger = create_user(email='clara@mail.de', username='clara')
        self.listing = create_listing(self.owner)
        self.past_booking = create_booking(
            self.tenant, self.listing, start_in=-10, status=BookingStatus.CONFIRMED,
        )
        self.url = reverse('review-list')

    def post_review(self, booking, user, rating=5):
        self.client.force_authenticate(user)
        return self.client.post(self.url, {'booking': booking.pk, 'rating': rating, 'text': 'Great!'})

    def test_tenant_can_review_after_stay(self):
        response = self.post_review(self.past_booking, self.tenant)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['author_name'], 'boris')

    def test_cannot_review_someone_elses_booking(self):
        response = self.post_review(self.past_booking, self.stranger)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_review_before_stay(self):
        future_booking = create_booking(
            self.tenant, self.listing, start_in=10, status=BookingStatus.CONFIRMED,
        )
        response = self.post_review(future_booking, self.tenant)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_review_unconfirmed_booking(self):
        self.past_booking.status = BookingStatus.REJECTED
        self.past_booking.save()
        response = self.post_review(self.past_booking, self.tenant)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rating_must_be_between_1_and_5(self):
        response = self.post_review(self.past_booking, self.tenant, rating=6)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_only_one_review_per_booking(self):
        self.post_review(self.past_booking, self.tenant)
        response = self.post_review(self.past_booking, self.tenant)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_anyone_can_read_reviews_of_listing(self):
        Review.objects.create(booking=self.past_booking, rating=5)
        response = self.client.get(self.url, {'listing': self.listing.pk})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)

    def test_author_cannot_delete_review(self):
        review = Review.objects.create(booking=self.past_booking, rating=5)
        self.client.force_authenticate(self.tenant)
        response = self.client.delete(reverse('review-detail', args=[review.pk]))

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_author_can_edit_review(self):
        review = Review.objects.create(booking=self.past_booking, rating=5)
        self.client.force_authenticate(self.tenant)
        response = self.client.patch(reverse('review-detail', args=[review.pk]), {'rating': 4})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        review.refresh_from_db()
        self.assertEqual(review.rating, 4)

    def test_other_user_cannot_edit_review(self):
        review = Review.objects.create(booking=self.past_booking, rating=5)
        self.client.force_authenticate(self.stranger)
        response = self.client.patch(reverse('review-detail', args=[review.pk]), {'rating': 1})

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cannot_review_after_review_period(self):
        old_booking = create_booking(
            self.tenant, self.listing, start_in=-60, status=BookingStatus.CONFIRMED,
        )
        response = self.post_review(old_booking, self.tenant)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
