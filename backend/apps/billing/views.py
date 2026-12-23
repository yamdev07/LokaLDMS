from django.db.models import Sum
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsInternalStaff, role_required
from apps.accounts.services import record_audit
from apps.reservations.models import Reservation
from apps.reservations.services import confirm_reservation

from .financials import compute_amounts, reservation_financials
from .reports import dashboard_metrics
from .models import ExtraCharge, Invoice, Payment, Quote
from .serializers import (
    ExtraChargeSerializer,
    InvoiceSerializer,
    PaymentSerializer,
    QuoteSerializer,
)

Finance = role_required(Role.Code.AGENT, Role.Code.CAISSE, Role.Code.GERANT)
Cashier = role_required(Role.Code.CAISSE, Role.Code.GERANT)
Gerant = role_required(Role.Code.GERANT)
FINANCE_ROLE_SET = {Role.Code.AGENT, Role.Code.CAISSE, Role.Code.GERANT}


class FinanceOrClientRead(BasePermission):
    """Lecture des pièces financières : rôles finance, ou client pour ses propres pièces.

    Les rôles terrain (magasinier, livreur) n'accèdent pas aux données financières (T06).
    """

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.is_superuser or user.role_codes.intersection(FINANCE_ROLE_SET):
            return True
        return not user.is_staff_member  # client self-service (filtré par get_queryset)


class _ClientScopedMixin:
    """Lecture : rôles finance = tout ; client = ses propres pièces."""

    write_permission = Finance

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [FinanceOrClientRead()]
        return [self.write_permission()]

    def _scope(self, qs):
        user = self.request.user
        if not user.is_staff_member:
            return qs.filter(reservation__client__user=user)
        return qs


class QuoteViewSet(_ClientScopedMixin, viewsets.ModelViewSet):
    serializer_class = QuoteSerializer
    filterset_fields = ["reservation", "status"]
    ordering_fields = ["issued_at"]

    def get_queryset(self):
        return self._scope(Quote.objects.select_related("reservation").all())

    def perform_create(self, serializer):
        reservation = serializer.validated_data["reservation"]
        amounts = compute_amounts(reservation.total_location)
        quote = serializer.save(
            total_location=amounts["total_location"],
            deposit_rate=amounts["deposit_rate"],
            deposit_amount=amounts["deposit_amount"],
            caution_multiplier=amounts["caution_multiplier"],
            caution_amount=amounts["caution_amount"],
            created_by=self.request.user,
        )
        record_audit(request=self.request, action="quote.create", entity=quote,
                     after={"number": quote.number, "total": quote.total_location})

    @action(detail=True, methods=["post"], permission_classes=[Finance])
    def send(self, request, pk=None):
        quote = self.get_object()
        quote.status = Quote.Status.SENT
        quote.save(update_fields=["status"])
        return Response(QuoteSerializer(quote).data)

    @action(detail=True, methods=["post"], permission_classes=[Finance])
    def accept(self, request, pk=None):
        """Accepte le devis et confirme la réservation (contrôle de disponibilité)."""
        from django.utils import timezone

        quote = self.get_object()
        confirm_reservation(quote.reservation, request=request)
        quote.status = Quote.Status.ACCEPTED
        quote.accepted_at = timezone.now()
        quote.save(update_fields=["status", "accepted_at"])
        record_audit(request=request, action="quote.accept", entity=quote,
                     after={"number": quote.number})
        return Response(QuoteSerializer(quote).data)


class ExtraChargeViewSet(_ClientScopedMixin, viewsets.ModelViewSet):
    serializer_class = ExtraChargeSerializer
    filterset_fields = ["reservation", "kind", "validated"]

    def get_queryset(self):
        return self._scope(ExtraCharge.objects.select_related("reservation").all())

    def perform_create(self, serializer):
        charge = serializer.save(created_by=self.request.user)
        record_audit(request=self.request, action="extracharge.create", entity=charge,
                     after={"kind": charge.kind, "amount": charge.amount})

    @action(detail=True, methods=["post"], permission_classes=[Gerant])
    def validate_charge(self, request, pk=None):
        """Validation d'un frais par le gérant (avant facturation)."""
        charge = self.get_object()
        charge.validated = True
        charge.save(update_fields=["validated"])
        record_audit(request=request, action="extracharge.validate", entity=charge,
                     after={"validated": True})
        return Response(ExtraChargeSerializer(charge).data)


class InvoiceViewSet(_ClientScopedMixin, viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer
    write_permission = Cashier
    filterset_fields = ["reservation", "status"]
    ordering_fields = ["issued_at"]

    def get_queryset(self):
        return self._scope(Invoice.objects.select_related("reservation").all())

    def create(self, request, *args, **kwargs):
        reservation = get_object_or_404(Reservation, pk=request.data.get("reservation"))
        total_location = reservation.total_location
        extra_total = (
            reservation.extra_charges.filter(validated=True).aggregate(s=Sum("amount"))["s"] or 0
        )
        invoice = Invoice.objects.create(
            reservation=reservation,
            total_location=total_location,
            extra_total=extra_total,
            total=total_location + extra_total,
            created_by=request.user,
        )
        record_audit(request=request, action="invoice.create", entity=invoice,
                     after={"number": invoice.number, "total": invoice.total})
        return Response(InvoiceSerializer(invoice).data, status=201)


class PaymentViewSet(_ClientScopedMixin, viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    write_permission = Cashier
    filterset_fields = ["reservation", "kind", "method"]
    search_fields = ["receipt_number", "reference"]
    ordering_fields = ["created_at"]

    def get_queryset(self):
        return self._scope(Payment.objects.select_related("reservation", "actor").all())

    def perform_create(self, serializer):
        payment = serializer.save(actor=self.request.user)
        record_audit(request=self.request, action=f"payment.{payment.kind}", entity=payment,
                     after={"receipt": payment.receipt_number, "amount": payment.amount,
                            "method": payment.method}, justification=payment.reference)

    @action(detail=True, methods=["post"], permission_classes=[Cashier])
    def reverse(self, request, pk=None):
        """Annulation/restitution : mouvement inverse tracé."""
        original = self.get_object()
        if original.is_reversal:
            from rest_framework.exceptions import ValidationError

            raise ValidationError("Un mouvement d'annulation ne peut pas être annulé.")
        reversal = Payment.objects.create(
            reservation=original.reservation,
            kind=original.kind,
            method=original.method,
            amount=original.amount,
            reference=original.reference,
            is_reversal=True,
            reverses=original,
            actor=request.user,
            note=f"Annulation du reçu {original.receipt_number}",
        )
        record_audit(request=request, action="payment.reverse", entity=reversal,
                     before={"reverses": original.receipt_number},
                     after={"receipt": reversal.receipt_number})
        return Response(PaymentSerializer(reversal).data, status=201)


class FinancialSummaryView(APIView):
    """Synthèse financière d'une réservation (montants, encaissements, caution)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, reservation_id):
        reservation = get_object_or_404(Reservation, pk=reservation_id)
        user = request.user
        is_finance = user.is_superuser or user.role_codes.intersection(FINANCE_ROLE_SET)
        is_owner = reservation.client.user_id == user.id
        if not (is_finance or is_owner):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Accès refusé.")
        return Response(reservation_financials(reservation))


class DashboardView(APIView):
    """Tableau de bord interne : locations à venir, CA hors caution, impayés, stock critique."""

    permission_classes = [IsInternalStaff]

    def get(self, request):
        return Response(dashboard_metrics())
