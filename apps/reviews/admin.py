from django.contrib import admin

from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'author', 'listing', 'rating', 'created_at')
    list_filter = ('rating',)
    search_fields = ('text', 'booking__tenant__email', 'booking__listing__title')
    list_select_related = ('booking__tenant', 'booking__listing')
    readonly_fields = ('created_at',)

    @admin.display(description='Author')
    def author(self, obj):
        return obj.booking.tenant

    @admin.display(description='Listing')
    def listing(self, obj):
        return obj.booking.listing
