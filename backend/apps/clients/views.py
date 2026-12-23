from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.permissions import IsInternalStaff
from apps.accounts.services import record_audit

from .models import Client
from .serializers import ClientSerializer

WRITE_ROLES = (Role.Code.AGENT, Role.Code.GERANT, Role.Code.CAISSE)


class ClientViewSet(viewsets.ModelViewSet):
    """Fiches clients.

    - Membres internes : lecture.
    - Agent / caisse / gérant : création et modification.
    - Client self-service : accès uniquement à sa propre fiche (isolation).
    """

    serializer_class = ClientSerializer
    permission_classes = [IsInternalStaff]
    filterset_fields = ["type", "is_active", "is_professional_account", "payment_terms"]
    search_fields = ["name", "phone", "email", "contact_name", "professional_id"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        qs = Client.objects.select_related("user").all()
        user = self.request.user
        # Un client ne voit que sa propre fiche, même en changeant l'URL.
        if not user.is_staff_member:
            return qs.filter(user=user)
        return qs

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            from apps.accounts.permissions import role_required

            return [role_required(*WRITE_ROLES)()]
        return super().get_permissions()

    @action(detail=False, methods=["get"], url_path="check-duplicates")
    def check_duplicates(self, request):
        """Recherche de doublons avant création (par téléphone ou courriel)."""
        phone = request.query_params.get("phone", "").strip()
        email = request.query_params.get("email", "").strip()
        qs = Client.objects.none()
        if phone:
            qs = Client.objects.filter(phone=phone)
        if email:
            qs = qs | Client.objects.filter(email__iexact=email)
        return Response(ClientSerializer(qs.distinct(), many=True, context={"request": request}).data)

    def perform_create(self, serializer):
        client = serializer.save()
        record_audit(request=self.request, action="client.create", entity=client,
                     after={"name": client.name, "phone": client.phone})

    def perform_update(self, serializer):
        before = {"name": serializer.instance.name, "phone": serializer.instance.phone,
                  "payment_terms": serializer.instance.payment_terms}
        client = serializer.save()
        record_audit(request=self.request, action="client.update", entity=client,
                     before=before,
                     after={"name": client.name, "phone": client.phone,
                            "payment_terms": client.payment_terms})
