from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('id', 'listing', 'tenant', 'start_date', 'end_date', 'status', 'total_price', 'created_at')
    list_filter = ('status',)
    search_fields = ('listing__title', 'tenant__email')
    list_select_related = ('listing', 'tenant')
    readonly_fields = ('total_price', 'created_at', 'updated_at')
    date_hierarchy = 'start_date'
