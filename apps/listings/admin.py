from django.contrib import admin

from .models import Listing


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'city', 'district', 'price', 'rooms', 'property_type', 'is_active', 'deleted_at')
    list_filter = ('is_active', 'property_type', 'city')
    search_fields = ('title', 'description', 'city', 'district', 'owner__email')
    list_select_related = ('owner',)
    readonly_fields = ('created_at', 'updated_at', 'deleted_at')
    actions = ['restore_listings']

    def get_queryset(self, request):
        return Listing.all_objects.select_related('owner')

    @admin.action(description='Restore selected listings')
    def restore_listings(self, request, queryset):
        restored = queryset.update(deleted_at=None)
        self.message_user(request, f'Restored listings: {restored}')
