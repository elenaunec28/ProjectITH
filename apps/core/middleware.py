from django.http import JsonResponse
from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

SAFE_METHODS = ('GET', 'HEAD', 'OPTIONS')


class AuthRequiredMiddleware:
    """Не пускает неавторизованные запросы к закрытым адресам API ещё до view."""

    PROTECTED_PATHS = ('/api/bookings/', '/api/users/me/')
    WRITE_PROTECTED_PATHS = ('/api/listings/', '/api/reviews/')

    def __init__(self, get_response):
        self.get_response = get_response
        self.jwt_authentication = JWTAuthentication()

    def __call__(self, request):
        if self.requires_authentication(request) and not self.is_authenticated(request):
            response = JsonResponse(
                {'detail': str(_('Authentication credentials were not provided.'))},
                status=401,
            )
            response['WWW-Authenticate'] = 'Bearer realm="api"'
            return response
        return self.get_response(request)

    def requires_authentication(self, request):
        if request.path.startswith(self.PROTECTED_PATHS):
            return True
        return request.path.startswith(self.WRITE_PROTECTED_PATHS) and request.method not in SAFE_METHODS

    def is_authenticated(self, request):
        if request.user.is_authenticated:
            return True
        try:
            return self.jwt_authentication.authenticate(request) is not None
        except (InvalidToken, AuthenticationFailed):
            return False
