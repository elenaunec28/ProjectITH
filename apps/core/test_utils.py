from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.bookings.models import Booking, BookingStatus
from apps.listings.models import Listing, PropertyType

User = get_user_model()

DEFAULT_PASSWORD = 'StrongPass123!'


def create_user(email='anna@mail.de', username='anna', password=DEFAULT_PASSWORD, **kwargs):
    kwargs.setdefault('first_name', 'Anna')
    kwargs.setdefault('last_name', 'Schmidt')
    return User.objects.create_user(email=email, username=username, password=password, **kwargs)


def create_listing(owner, **kwargs):
    data = {
        'title': 'Cozy flat',
        'description': 'Nice flat with balcony',
        'city': 'Berlin',
        'district': 'Mitte',
        'price': Decimal('80.00'),
        'rooms': 2,
        'property_type': PropertyType.APARTMENT,
    }
    data.update(kwargs)
    return Listing.objects.create(owner=owner, **data)


def days_from_today(days):
    return timezone.localdate() + timedelta(days=days)


def create_booking(tenant, listing, start_in=10, nights=3, status=BookingStatus.PENDING):
    start = days_from_today(start_in)
    return Booking.objects.create(
        tenant=tenant,
        listing=listing,
        start_date=start,
        end_date=start + timedelta(days=nights),
        status=status,
    )