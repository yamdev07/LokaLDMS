from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.permissions import IsInternalStaff, role_required
from apps.accounts.services import record_audit
from apps.reservations.availability import expand_reservation_needs
from apps.reservations.models import Reservation

from .models import DepartureNote, Incident, Mission, ReturnNote
from .serializers import (
    DepartureNoteSerializer,
    IncidentSerializer,
    MissionSerializer,
    ReturnNoteSerializer,
)
from .services import validate_departure, validate_return

Warehouse = role_required(Role.Code.MAGASINIER, Role.Code.GERANT)
Field = role_required(Role.Code.LIVREUR, Role.Code.MAGASINIER, Role.Code.GERANT)


class MissionViewSet(viewsets.ModelViewSet):
    """Missions terrain. Le livreur voit ses missions et confirme livraison/reprise."""

    serializer_class = MissionSerializer
    permission_classes = [IsInternalStaff]
    filterset_fields = ["reservation", "type", "status", "assignee"]
    ordering_fields = ["scheduled_at"]

    def get_queryset(self):
        qs = Mission.objects.select_related("reservation", "assignee").all()
        user = self.request.user
        # Un livreur « pur » ne voit que ses missions affectées.
        if user.role_codes == {Role.Code.LIVREUR}:
            return qs.filter(assignee=user)
        return qs

    def get_permissions(self):
        if self.action in ("create", "destroy"):
            return [Warehouse()]
        if self.action in ("update", "partial_update", "complete"):
            return [Field()]
        return [IsInternalStaff()]

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Confirme la réalisation d'une mission (livraison/reprise)."""
        mission = self.get_object()
        mission.status = Mission.Status.DONE
        mission.done_at = timezone.now()
        if "notes" in request.data:
            mission.notes = request.data["notes"]
        mission.save(update_fields=["status", "done_at", "notes"])
        record_audit(request=request, action="mission.complete", entity=mission,
                     after={"type": mission.type})
        return Response(MissionSerializer(mission).data)


class DepartureNoteViewSet(viewsets.ModelViewSet):
    serializer_class = DepartureNoteSerializer
    queryset = DepartureNote.objects.select_related("reservation").prefetch_related("lines__article")
    filterset_fields = ["reservation", "validated"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsInternalStaff()]
        return [Warehouse()]

    @action(detail=False, methods=["post"], url_path="generate")
    def generate(self, request):
        """Génère un bon de sortie à partir des besoins de la réservation (packs décomposés)."""
        reservation = Reservation.objects.get(pk=request.data["reservation"])
        needs = expand_reservation_needs(reservation)
        note = DepartureNote.objects.create(reservation=reservation, created_by=request.user)
        from apps.catalog.models import Article
        from .models import DepartureLine

        for article in Article.objects.filter(id__in=needs.keys()):
            DepartureLine.objects.create(note=note, article=article, quantity=needs[article.id])
        return Response(DepartureNoteSerializer(note).data, status=201)

    @action(detail=True, methods=["post"])
    def validate_note(self, request, pk=None):
        note = validate_departure(
            self.get_object(), request=request,
            allow_unpaid=bool(request.data.get("allow_unpaid")),
        )
        return Response(DepartureNoteSerializer(note).data)


class ReturnNoteViewSet(viewsets.ModelViewSet):
    serializer_class = ReturnNoteSerializer
    queryset = ReturnNote.objects.select_related("reservation").prefetch_related("lines__article")
    filterset_fields = ["reservation", "validated"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsInternalStaff()]
        return [Warehouse()]

    @action(detail=False, methods=["post"], url_path="generate")
    def generate(self, request):
        """Génère une fiche de retour pré-remplie (attendu = besoins de la réservation)."""
        reservation = Reservation.objects.get(pk=request.data["reservation"])
        needs = expand_reservation_needs(reservation)
        note = ReturnNote.objects.create(reservation=reservation, created_by=request.user)
        from apps.catalog.models import Article
        from .models import ReturnLine

        for article in Article.objects.filter(id__in=needs.keys()):
            ReturnLine.objects.create(
                note=note, article=article, quantity_expected=needs[article.id]
            )
        return Response(ReturnNoteSerializer(note).data, status=201)

    @action(detail=True, methods=["post"])
    def validate_note(self, request, pk=None):
        note = validate_return(self.get_object(), request=request)
        return Response(ReturnNoteSerializer(note).data)


class IncidentViewSet(viewsets.ModelViewSet):
    serializer_class = IncidentSerializer
    queryset = Incident.objects.select_related("reservation", "article").all()
    permission_classes = [IsInternalStaff]
    filterset_fields = ["reservation", "type", "status"]
    search_fields = ["description", "decision"]

    def perform_create(self, serializer):
        incident = serializer.save(created_by=self.request.user)
        record_audit(request=self.request, action="incident.create", entity=incident,
                     after={"type": incident.type})

    @action(detail=True, methods=["post"], permission_classes=[role_required(Role.Code.GERANT)])
    def decide(self, request, pk=None):
        """Décision du gérant sur un incident."""
        incident = self.get_object()
        incident.decision = request.data.get("decision", "")
        incident.status = request.data.get("status", Incident.Status.RESOLVED)
        if incident.status == Incident.Status.RESOLVED:
            incident.resolved_at = timezone.now()
        incident.save(update_fields=["decision", "status", "resolved_at"])
        record_audit(request=request, action="incident.decide", entity=incident,
                     after={"status": incident.status}, justification=incident.decision)
        return Response(IncidentSerializer(incident).data)
