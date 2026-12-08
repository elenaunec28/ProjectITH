from datetime import timedelta

from django.utils import timezone
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.listings.models import Listing


VIEW_COUNT_INTERVAL = timedelta(days=1)


class SearchHistory(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='search_history',
        verbose_name=_('user'),
    )
    keyword = models.CharField(_('keyword'), max_length=255)
    searched_at = models.DateTimeField(_('searched at'), auto_now_add=True)

    class Meta:
        verbose_name = _('search query')
        verbose_name_plural = _('search history')
        ordering = ['-searched_at']
        indexes = [
            models.Index(fields=['keyword'], name='search_keyword_idx'),
        ]

    def __str__(self):
        return self.keyword

    def save(self, *args, **kwargs):
        self.keyword = self.keyword.strip().lower()
        super().save(*args, **kwargs)


class ViewHistory(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='view_history',
        verbose_name=_('user'),
    )
    listing = models.ForeignKey(
        Listing,
        on_delete=models.CASCADE,
        related_name='views',
        verbose_name=_('listing'),
    )
    viewed_at = models.DateTimeField(_('viewed at'), auto_now_add=True)
    ip_address = models.GenericIPAddressField(_('IP address'), null=True, blank=True)

    class Meta:
        verbose_name = _('listing view')
        verbose_name_plural = _('view history')
        ordering = ['-viewed_at']
        indexes = [
            models.Index(fields=['listing', 'viewed_at'], name='view_listing_date_idx'),
        ]

    def __str__(self):
        return f'View #{self.pk} of listing {self.listing_id}'

    @classmethod
    def record(cls, listing, request):
        """Просмотр сохраняется в историю, кроме просмотров владельца
        и повторных просмотров тем же посетителем за короткое время."""
        user = request.user if request.user.is_authenticated else None
        ip_address = request.META.get('REMOTE_ADDR')

        recent_views = cls.objects.filter(
            listing=listing,
            viewed_at__gte=timezone.now() - VIEW_COUNT_INTERVAL,
        )
        if user:
            recent_views = recent_views.filter(user=user)
        else:
            recent_views = recent_views.filter(user__isnull=True, ip_address=ip_address)

        if not recent_views.exists():
            cls.objects.create(listing=listing, user=user, ip_address=ip_address)