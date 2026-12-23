from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import AuditLog, Role, User
from .permissions import IsGerant
from .serializers import (
    AuditLogSerializer,
    LokaTokenObtainPairSerializer,
    RoleSerializer,
    UserSerializer,
    UserWriteSerializer,
)
from .services import record_audit


class LokaTokenObtainPairView(TokenObtainPairView):
    serializer_class = LokaTokenObtainPairSerializer


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """Liste des rôles disponibles (lecture seule)."""

    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [permissions.IsAuthenticated]


class UserViewSet(viewsets.ModelViewSet):
    """Gestion des comptes. Réservée au gérant ; chaque utilisateur accède à /users/me."""

    queryset = User.objects.prefetch_related("roles").all()
    permission_classes = [IsGerant]
    filterset_fields = ["is_active"]
    search_fields = ["username", "email", "first_name", "last_name", "phone"]
    ordering_fields = ["username", "date_joined"]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return UserWriteSerializer
        return UserSerializer

    def get_permissions(self):
        if self.action == "me":
            return [permissions.IsAuthenticated()]
        return super().get_permissions()

    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        """Profil de l'utilisateur connecté."""
        return Response(UserSerializer(request.user).data)

    def perform_create(self, serializer):
        user = serializer.save()
        record_audit(
            request=self.request,
            action="user.create",
            entity=user,
            after={"username": user.username, "roles": sorted(user.role_codes)},
        )

    def perform_update(self, serializer):
        before = {
            "is_active": serializer.instance.is_active,
            "roles": sorted(serializer.instance.role_codes),
        }
        user = serializer.save()
        record_audit(
            request=self.request,
            action="user.update",
            entity=user,
            before=before,
            after={"is_active": user.is_active, "roles": sorted(user.role_codes)},
        )


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Consultation du journal d'audit (gérant)."""

    queryset = AuditLog.objects.select_related("actor").all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsGerant]
    filterset_fields = ["action", "entity_type", "actor"]
    search_fields = ["entity_type", "entity_id", "action", "justification"]
    ordering_fields = ["created_at"]
