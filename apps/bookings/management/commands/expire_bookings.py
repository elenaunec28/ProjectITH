from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from apps.bookings.models import PENDING_RESPONSE_TIME, Booking, BookingStatus


class Command(BaseCommand):
    help = 'Mark pending bookings that were not answered in time as expired.'

    def handle(self, *args, **options):
        cutoff = timezone.now() - PENDING_RESPONSE_TIME
        count = (
            Booking.objects
            .filter(status=BookingStatus.PENDING)
            .filter(Q(created_at__lte=cutoff) | Q(start_date__lt=timezone.localdate()))
            .update(status=BookingStatus.EXPIRED, updated_at=timezone.now())
        )
        self.stdout.write(self.style.SUCCESS(f'Expired bookings: {count}'))