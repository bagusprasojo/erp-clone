from django.contrib.auth import get_user_model
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.exceptions import AuthenticationFailed

from core.mixins import AuditTrailMixin

from .models import Role, Team
from .permissions import RBACPermission
from .serializers import RoleSerializer, TeamSerializer, TwoFactorSerializer, UserSerializer

User = get_user_model()


class RoleViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounts.roles"


class TeamViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = Team.objects.select_related("manager").all()
    serializer_class = TeamSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounts.teams"


class UserViewSet(AuditTrailMixin, viewsets.ModelViewSet):
    queryset = User.objects.select_related("role").prefetch_related("teams").all()
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated, RBACPermission]
    rbac_scope = "accounts.users"

    @action(detail=True, methods=["post"])
    def enable_2fa(self, request, pk=None):
        user = self.get_object()
        secret = user.enable_two_factor()
        return Response({"secret": secret})

    @action(detail=True, methods=["post"])
    def disable_2fa(self, request, pk=None):
        user = self.get_object()
        user.disable_two_factor()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["post"])
    def verify_otp(self, request):
        serializer = TwoFactorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        otp = serializer.validated_data["otp"]
        user = request.user
        if user.verify_otp(otp):
            return Response({"detail": "OTP valid."})
        return Response({"detail": "Invalid OTP."}, status=status.HTTP_400_BAD_REQUEST)


class MFAAwareTokenSerializer(TokenObtainPairSerializer):
    otp = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user
        if user.requires_mfa():
            otp = self.initial_data.get("otp")
            if not otp or not user.verify_otp(otp):
                raise AuthenticationFailed("Valid OTP required.")
        return data


class MFAAwareTokenView(TokenObtainPairView):
    serializer_class = MFAAwareTokenSerializer
