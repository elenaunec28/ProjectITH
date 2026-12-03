from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import BasePermission


class IsBookingParticipant(BasePermission):
    message = _('Only the tenant or the listing owner can perform this action.')

    def has_object_permission(self, request, view, obj):
        return request.user.id in (obj.tenant_id, obj.listing.owner_id)


class IsBookingListingOwner(BasePermission):
    message = _('Only the listing owner can perform this action.')

    def has_object_permission(self, request, view, obj):
        return obj.listing.owner_id == request.user.id