from django.contrib import admin

from .models import SearchHistory, ViewHistory


@admin.register(SearchHistory)
class SearchHistoryAdmin(admin.ModelAdmin):
    list_display = ('keyword', 'user', 'searched_at')
    list_filter = ('searched_at',)
    search_fields = ('keyword', 'user__email')
    list_select_related = ('user',)


@admin.register(ViewHistory)
class ViewHistoryAdmin(admin.ModelAdmin):
    list_display = ('listing', 'user', 'ip_address', 'viewed_at')
    list_filter = ('viewed_at',)
    search_fields = ('listing__title', 'user__email', 'ip_address')
    list_select_related = ('listing', 'user')
