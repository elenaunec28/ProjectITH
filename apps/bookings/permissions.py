from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import BasePermission


class IsBookingTenant(BasePermission):
    message = _('Only the tenant can perform this action.')

    def has_object_permission(self, request, view, obj):
        return obj.tenant_id == request.user.id


class IsBookingListingOwner(BasePermission):
    message = _('Only the listing owner can perform this action.')

    def has_object_permission(self, request, view, obj):
        return obj.listing.owner_id == request.user.id