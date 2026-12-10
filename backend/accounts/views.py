from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .serializers import LoginSerializer, MeSerializer, PasswordChangeSerializer, RegistrationSerializer


class RegisterView(APIView):
    """POST /api/auth/register/ — a construction company applies; the site starts as `pending`."""

    permission_classes = [AllowAny]
    authentication_classes = []  # anonymous endpoint: no session, so no CSRF token is needed
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class LoginView(TokenObtainPairView):
    """POST /api/auth/login/ — returns access, refresh and role. Open to anonymous users by design."""

    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


class MeView(APIView):
    """GET /api/auth/me/ — the current user (JWT required by the project default)."""

    def get(self, request):
        return Response(MeSerializer(request.user).data)


class PasswordChangeView(APIView):
    """POST /api/auth/password/ {"old_password", "new_password", "new_password_confirm"} -> new {"access", "refresh"}.
    Throttled: the current password must not be guessable through it."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_change"

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.save())
