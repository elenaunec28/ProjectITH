import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from faker import Faker

from apps.analytics.models import SearchHistory, ViewHistory
from apps.bookings.models import Booking, BookingStatus
from apps.listings.models import Listing, PropertyType
from apps.reviews.models import Review

User = get_user_model()

PASSWORD = 'DemoPass123!'
DEMO_EMAIL_DOMAIN = '@example.com'

CITIES = {
    'Berlin': ['Mitte', 'Kreuzberg', 'Pankow', 'Charlottenburg', 'Neukölln'],
    'Munich': ['Schwabing', 'Maxvorstadt', 'Bogenhausen', 'Sendling'],
    'Hamburg': ['HafenCity', 'St. Pauli', 'Altona', 'Eimsbüttel'],
    'Cologne': ['Altstadt', 'Ehrenfeld', 'Deutz'],
    'Frankfurt': ['Sachsenhausen', 'Bornheim', 'Westend'],
}

PRICE_RANGES = {
    PropertyType.ROOM: (30, 60),
    PropertyType.STUDIO: (50, 90),
    PropertyType.APARTMENT: (70, 160),
    PropertyType.HOUSE: (140, 260),
}

ROOMS_RANGES = {
    PropertyType.ROOM: (1, 1),
    PropertyType.STUDIO: (1, 1),
    PropertyType.APARTMENT: (2, 4),
    PropertyType.HOUSE: (3, 6),
}

ADJECTIVES = ['Cozy', 'Bright', 'Modern', 'Spacious', 'Charming', 'Quiet']
FEATURES = ['balcony', 'garden', 'parking', 'wifi', 'washing machine', 'dishwasher']
SEARCH_KEYWORDS = ['berlin', 'balcony', 'munich', 'garden', 'hamburg', 'studio', 'parking']


class Command(BaseCommand):
    help = 'Fill the database with fake users, listings, bookings, reviews and analytics.'

    def add_arguments(self, parser):
        parser.add_argument('--users', type=int, default=8, help='Number of users.')
        parser.add_argument('--listings', type=int, default=20, help='Number of listings.')
        parser.add_argument('--reset', action='store_true', help='Delete existing demo data first.')

    def handle(self, *args, **options):
        demo_users = User.objects.filter(email__endswith=DEMO_EMAIL_DOMAIN)

        if demo_users.exists() and not options['reset']:
            self.stdout.write(self.style.WARNING('Demo data already exists. Use --reset to recreate it.'))
            return

        Faker.seed(42)
        random.seed(42)
        self.fake = Faker('de_DE')
        self.today = timezone.localdate()

        with transaction.atomic():
            if options['reset']:
                self.delete_demo_data(demo_users)

            users = self.create_users(options['users'])
            listings = self.create_listings(users, options['listings'])
            self.create_bookings(users, listings)
            self.create_analytics(users, listings)

        self.stdout.write(self.style.SUCCESS(
            f'Created {len(users)} users and {len(listings)} listings.'
        ))
        self.stdout.write(f'Example login: {users[0].email} / {PASSWORD}')

    def delete_demo_data(self, users):
        Review.objects.filter(
            Q(booking__tenant__in=users) | Q(booking__listing__owner__in=users)
        ).delete()
        Booking.objects.filter(Q(tenant__in=users) | Q(listing__owner__in=users)).delete()
        ViewHistory.objects.filter(Q(user__in=users) | Q(listing__owner__in=users)).delete()
        SearchHistory.objects.filter(user__in=users).delete()
        Listing.all_objects.filter(owner__in=users).hard_delete()
        users.delete()

    def create_users(self, count):
        users = []
        for _ in range(count):
            username = self.fake.unique.user_name()
            users.append(User.objects.create_user(
                email=f'{username}{DEMO_EMAIL_DOMAIN}',
                username=username,
                password=PASSWORD,
                first_name=self.fake.first_name(),
                last_name=self.fake.last_name(),
            ))
        return users

    def create_listings(self, users, count):
        listings = []
        for _ in range(count):
            city = random.choice(list(CITIES))
            district = random.choice(CITIES[city])
            property_type = random.choice(list(PropertyType))
            features = random.sample(FEATURES, k=2)

            listings.append(Listing.objects.create(
                owner=random.choice(users),
                title=f'{random.choice(ADJECTIVES)} {property_type.label.lower()} in {district}',
                description=f'{self.fake.paragraph(nb_sentences=3)} Features: {", ".join(features)}.',
                city=city,
                district=district,
                price=Decimal(random.randint(*PRICE_RANGES[property_type])),
                rooms=random.randint(*ROOMS_RANGES[property_type]),
                property_type=property_type,
            ))
        return listings

    def create_bookings(self, users, listings):
        for listing in listings:
            tenants = [user for user in users if user != listing.owner]
            cursor = self.today - timedelta(days=random.randint(60, 90))

            for _ in range(random.randint(1, 4)):
                start = cursor + timedelta(days=random.randint(1, 15))
                end = start + timedelta(days=random.randint(2, 6))
                status = self.pick_status(end)

                booking = Booking.objects.create(
                    tenant=random.choice(tenants),
                    listing=listing,
                    start_date=start,
                    end_date=end,
                    status=status,
                    cancelled_at=timezone.now() if status == BookingStatus.CANCELLED else None,
                )

                if end < self.today and status == BookingStatus.CONFIRMED and random.random() < 0.8:
                    Review.objects.create(
                        booking=booking,
                        rating=random.randint(3, 5),
                        text=self.fake.sentence(nb_words=10),
                    )

                cursor = end

    def pick_status(self, end):
        if end < self.today:
            return random.choices(
                [BookingStatus.CONFIRMED, BookingStatus.CANCELLED, BookingStatus.REJECTED],
                weights=[8, 1, 1],
            )[0]
        return random.choices(
            [BookingStatus.PENDING, BookingStatus.CONFIRMED, BookingStatus.CANCELLED],
            weights=[4, 5, 1],
        )[0]

    def create_analytics(self, users, listings):
        views = [
            ViewHistory(listing=listing, user=random.choice(users))
            for listing in listings
            for _ in range(random.randint(0, 30))
        ]
        ViewHistory.objects.bulk_create(views)

        searches = [
            SearchHistory(keyword=keyword, user=random.choice(users))
            for keyword in SEARCH_KEYWORDS
            for _ in range(random.randint(1, 12))
        ]
        SearchHistory.objects.bulk_create(searches)