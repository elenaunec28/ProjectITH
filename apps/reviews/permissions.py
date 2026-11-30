from django.utils.translation import gettext_lazy as _
from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsReviewAuthorOrReadOnly(BasePermission):
    message = _('Only the author can modify this review.')

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.booking.tenant_id == request.user.id