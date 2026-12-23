import base64

from django.conf import settings
from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.accounts.models import Role
from apps.accounts.permissions import IsInternalStaff, role_required
from apps.billing.financials import compute_amounts

from .availability import article_availability, check_availability, expand_line_needs
from .models import Reservation, SignatureRequest
from .serializers import (
    AvailabilityQuerySerializer,
    FicheSignSerializer,
    ReservationSerializer,
    ReservationWriteSerializer,
    SignatureRequestSerializer,
)
from .services import (
    cancel_reservation,
    confirm_reservation,
    place_option,
    set_quote,
)

from apps.catalog.models import Article

ManageReservation = role_required(Role.Code.AGENT, Role.Code.GERANT)
FINANCE_ROLES = {Role.Code.AGENT, Role.Code.CAISSE, Role.Code.GERANT}

# Champs financiers masqués aux rôles terrain (magasinier/livreur).
PLANNING_HIDDEN_FIELDS = ["total_location"]
PLANNING_HIDDEN_LINE_FIELDS = ["unit_price", "line_total"]


class ReservationViewSet(viewsets.ModelViewSet):
    """Réservations et planification.

    - Agent / gérant : création, modification, transitions.
    - Membres internes : lecture (magasinier/livreur sans montants financiers).
    - Client : accès uniquement à ses propres réservations.
    """

    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "logistics_status", "client"]
    search_fields = ["code", "client__name", "notes"]
    ordering_fields = ["start", "created_at"]

    def get_queryset(self):
        qs = (
            Reservation.objects.select_related("client", "event", "created_by")
            .prefetch_related("lines__article", "lines__pack")
            .all()
        )
        user = self.request.user
        if not user.is_staff_member:
            return qs.filter(client__user=user)
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return ReservationWriteSerializer
        return ReservationSerializer

    def _finance_visible(self) -> bool:
        user = self.request.user
        return bool(user.is_superuser or user.role_codes.intersection(FINANCE_ROLES))

    def get_serializer(self, *args, **kwargs):
        serializer = super().get_serializer(*args, **kwargs)
        # Masque les montants pour les rôles terrain en lecture.
        if (
            self.action in ("list", "retrieve")
            and self.request.user.is_staff_member
            and not self._finance_visible()
        ):
            for field in PLANNING_HIDDEN_FIELDS:
                serializer.fields.pop(field, None)
            lines = serializer.fields.get("lines")
            child = getattr(lines, "child", None)
            if child is not None:
                for field in PLANNING_HIDDEN_LINE_FIELDS:
                    child.fields.pop(field, None)
        return serializer

    def get_permissions(self):
        if self.action in (
            "create", "update", "partial_update", "destroy",
            "confirm", "option", "quote", "cancel", "signature",
        ):
            return [ManageReservation()]
        if self.action in ("availability", "calendar"):
            return [IsInternalStaff()]
        return [IsAuthenticated()]

    # ----- Transitions -----
    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        reservation = confirm_reservation(self.get_object(), request=request)
        return Response(ReservationSerializer(reservation, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def option(self, request, pk=None):
        hours = request.data.get("hours")
        reservation = place_option(
            self.get_object(), hours=int(hours) if hours else None, request=request
        )
        return Response(ReservationSerializer(reservation, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def quote(self, request, pk=None):
        reservation = set_quote(self.get_object(), request=request)
        return Response(ReservationSerializer(reservation, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        reservation = cancel_reservation(
            self.get_object(), reason=request.data.get("reason", ""), request=request
        )
        return Response(ReservationSerializer(reservation, context={"request": request}).data)

    # ----- Fiche à signer -----
    @action(detail=True, methods=["get", "post"], url_path="signature")
    def signature(self, request, pk=None):
        """État de la fiche à signer ; POST crée la demande (jeton) si absente."""
        reservation = self.get_object()
        sr = SignatureRequest.objects.filter(reservation=reservation).first()
        if request.method == "POST" and sr is None:
            sr = SignatureRequest.objects.create(reservation=reservation)
        if sr is None:
            return Response({"status": "none"})
        return Response(SignatureRequestSerializer(sr, context={"request": request}).data)

    # ----- Disponibilité et planning -----
    @action(detail=False, methods=["post"], url_path="availability")
    def availability(self, request):
        """Disponibilité d'un ensemble d'articles/packs sur un créneau."""
        query = AvailabilityQuerySerializer(data=request.data)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        needs = expand_line_needs(data["items"])
        exclude = data.get("exclude_reservation")
        shortages = check_availability(needs, data["start"], data["end"], exclude)
        per_article = {}
        for article in Article.objects.select_related("stock").filter(id__in=needs.keys()):
            per_article[article.id] = {
                "reference": article.reference,
                "name": article.name,
                "requested": needs[article.id],
                "available": article_availability(
                    article, data["start"], data["end"], exclude
                ),
            }
        return Response(
            {"ok": not shortages, "shortages": shortages, "articles": per_article}
        )

    @action(detail=False, methods=["get"], url_path="calendar")
    def calendar(self, request):
        """Réservations chevauchant un intervalle (planning)."""
        start = request.query_params.get("start")
        end = request.query_params.get("end")
        qs = self.get_queryset()
        if start:
            qs = qs.filter(end__gte=start)
        if end:
            qs = qs.filter(start__lte=end)
        qs = qs.exclude(
            status__in=[Reservation.Status.CANCELLED, Reservation.Status.REFUSED]
        )
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)


# ============================================================
# Fiche publique : le client remplit et signe via un lien à jeton
# ============================================================
def _fiche_payload(sr: SignatureRequest, request) -> dict:
    res = sr.reservation
    client = res.client
    event = res.event
    amounts = compute_amounts(res.total_location)
    rules = settings.BUSINESS_RULES
    signature_url = (
        request.build_absolute_uri(sr.signature.url) if sr.signature else None
    )
    return {
        "company": {
            "name": "Louange Divine Multiservices",
            "tagline": "Événementiel • Commerce",
        },
        "status": sr.status,
        "status_display": sr.get_status_display(),
        "signed_at": sr.signed_at,
        "signature_url": signature_url,
        "reservation": {
            "code": res.code,
            "status_display": res.get_status_display(),
            "start": res.start,
            "end": res.end,
            "total_location": res.total_location,
            "event": (
                {
                    "nature_display": event.get_nature_display(),
                    "date": event.date,
                    "address": event.address,
                    "guest_count": event.guest_count,
                }
                if event
                else None
            ),
            "lines": [
                {
                    "label": line.label,
                    "quantity": line.quantity,
                    "unit_price": line.unit_price,
                    "line_total": line.line_total,
                    "is_pack": line.is_pack,
                }
                for line in res.lines.all()
            ],
        },
        "financials": {
            "total_location": amounts["total_location"],
            "deposit_amount": amounts["deposit_amount"],
            "balance_amount": amounts["balance_amount"],
            "caution_amount": amounts["caution_amount"],
            "pickup_total": amounts["pickup_total"],
            "deposit_rate": amounts["deposit_rate"],
            "caution_multiplier": amounts["caution_multiplier"],
        },
        "rules": {
            "late_fee_rate": rules.get("LATE_FEE_RATE"),
            "unpaid_penalty_rate": rules.get("UNPAID_PENALTY_RATE"),
        },
        "signer": {
            "name": sr.signer_name or client.name,
            "phone": sr.signer_phone or client.phone,
            "email": sr.signer_email or client.email,
            "address": sr.signer_address or client.address,
        },
    }


class FichePublicView(APIView):
    """Consultation publique de la fiche (lien à jeton, sans compte)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, token):
        sr = get_object_or_404(
            SignatureRequest.objects.select_related("reservation__client", "reservation__event"),
            token=token,
        )
        return Response(_fiche_payload(sr, request))


class FicheSignView(APIView):
    """Le client remplit ses informations et signe (data URL PNG)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, token):
        sr = get_object_or_404(SignatureRequest, token=token)
        if sr.status == SignatureRequest.Status.SIGNED:
            return Response(
                {"detail": "Cette fiche a déjà été signée."}, status=409
            )
        serializer = FicheSignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        _, _, b64 = data["signature"].partition(",")
        try:
            raw = base64.b64decode(b64)
        except Exception:
            return Response({"signature": "Signature illisible."}, status=400)

        sr.signer_name = data["signer_name"]
        sr.signer_phone = data.get("signer_phone", "")
        sr.signer_email = data.get("signer_email", "")
        sr.signer_address = data.get("signer_address", "")
        sr.accepted_terms = True
        sr.signature.save(f"sign_{sr.token}.png", ContentFile(raw), save=False)
        sr.status = SignatureRequest.Status.SIGNED
        sr.signed_at = timezone.now()
        sr.signed_ip = request.META.get("REMOTE_ADDR")
        sr.save()

        # Le client est la source de ses coordonnées : on met à jour celles fournies.
        client = sr.reservation.client
        updated = []
        if data.get("signer_phone"):
            client.phone = data["signer_phone"]; updated.append("phone")
        if data.get("signer_email"):
            client.email = data["signer_email"]; updated.append("email")
        if data.get("signer_address"):
            client.address = data["signer_address"]; updated.append("address")
        if updated:
            client.save(update_fields=updated)

        return Response(_fiche_payload(sr, request))
