from datetime import timedelta
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db.models import Q, F
from django.utils.translation import gettext_lazy as _

from apps.listings.models import Listing


MAX_BOOKING_HORIZON = timedelta(days=360)
PENDING_RESPONSE_TIME = timedelta(hours=48)


class BookingStatus(models.TextChoices):
    PENDING = 'pending', _('Pending')
    CONFIRMED = 'confirmed', _('Confirmed')
    REJECTED = 'rejected', _('Rejected')
    CANCELLED = 'cancelled', _('Cancelled')
    EXPIRED = 'expired', _('Expired')

def blocking_bookings_q():
    """Брони, которые занимают даты: подтверждённые и ожидающие, на которые ещё можно ответить."""
    pending_cutoff = timezone.now() - PENDING_RESPONSE_TIME
    return Q(status=BookingStatus.CONFIRMED) | Q(
        status=BookingStatus.PENDING,
        created_at__gt=pending_cutoff,
        start_date__gte=timezone.localdate(),
    )


class Booking(models.Model):
    tenant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='bookings',
        verbose_name=_('tenant'))

    listing = models.ForeignKey(
        Listing,
        on_delete=models.PROTECT,
        related_name='bookings',
        verbose_name=_('listing'))

    start_date = models.DateField(_('check-in date'))
    end_date = models.DateField(_('check-out date'))

    total_price = models.DecimalField(
        _('total price'),
        max_digits=10,
        decimal_places=2,
        editable=False,
        blank=True,
        null=True,
    )

    status = models.CharField(
        _('status'),
        max_length=20,
        choices=BookingStatus.choices,
        default=BookingStatus.PENDING)

    cancelled_at = models.DateTimeField(_('cancelled at'), null=True, blank=True)
    created_at = models.DateTimeField(_('created at'), auto_now_add=True)
    updated_at = models.DateTimeField(_('updated at'), auto_now=True)

    class Meta:
        verbose_name = _('booking')
        verbose_name_plural = _('bookings')
        ordering = ['-created_at']
        indexes = [
            models.Index(
                fields=['listing', 'status', 'start_date', 'end_date'],
                name='booking_overlap_idx',
            ),
            models.Index(
                fields=['tenant', 'status', 'start_date'],
                name='booking_tenant_status_idx',
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gt=F('start_date')),
                name='booking_end_after_start',
                violation_error_message=_('Check-out date must be after check-in date.'),
            ),
            models.CheckConstraint(
                condition=Q(status__in=BookingStatus.values),
                name='booking_status_valid',
            ),
            models.CheckConstraint(
                condition=Q(total_price__gt=0),
                name='booking_total_price_positive',
            ),
            models.CheckConstraint(
                condition=(
                    Q(status=BookingStatus.CANCELLED, cancelled_at__isnull=False)
                    | (~Q(status=BookingStatus.CANCELLED) & Q(cancelled_at__isnull=True))
                ),
                name='booking_cancelled_at_matches_status',
            ),
        ]

    def __str__(self):
        return f'Booking #{self.pk} ({self.start_date} – {self.end_date})'

    @property
    def is_pending_expired(self):
        if self.status != BookingStatus.PENDING:
            return False
        return (
                self.start_date < timezone.localdate()
                or self.created_at <= timezone.now() - PENDING_RESPONSE_TIME
        )

    def get_overlapping_bookings(self):
        return Booking.objects.filter(
            blocking_bookings_q(),
            listing_id=self.listing_id,
            start_date__lt=self.end_date,
            end_date__gt=self.start_date,
        )

    def get_validation_errors(self, check_overlap=True):
        errors = []
        today = timezone.localdate()

        if self.start_date < today:
            errors.append(_('Check-in date cannot be in the past.'))

        if self.start_date > today + MAX_BOOKING_HORIZON:
            errors.append(
                _('Bookings can be made no more than %(days)s days in advance.')
                % {'days': MAX_BOOKING_HORIZON.days}
            )

        if not self.listing.is_active:
            errors.append(_('This listing is not available.'))

        if self.listing.owner_id == self.tenant_id:
            errors.append(_('You cannot book your own listing.'))

        if check_overlap and self.get_overlapping_bookings().exists():
            errors.append(_('These dates are already booked.'))

        return errors

    def clean(self):
        super().clean()

        if not self._state.adding:
            return
        if not (self.listing_id and self.start_date and self.end_date):
            return

        errors = self.get_validation_errors()
        if errors:
            raise ValidationError(errors)

    def calculate_total_price(self):
        nights = (self.end_date - self.start_date).days
        return self.listing.price * nights

    def save(self, *args, **kwargs):
        if self._state.adding:
            self.total_price = self.calculate_total_price()
        super().save(*args, **kwargs)