"""Validation des sorties et retours : impact stock, facturation des anomalies."""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.services import record_audit
from apps.billing.financials import reservation_financials
from apps.billing.models import ExtraCharge
from apps.inventory.models import StockMovement
from apps.inventory.services import apply_movement, get_or_create_stock
from apps.reservations.models import Reservation


@transaction.atomic
def validate_departure(note, request=None, allow_unpaid: bool = False):
    """Valide un bon de sortie : contrôle du solde puis sortie physique du stock."""
    if note.validated:
        raise ValidationError("Ce bon de sortie est déjà validé.")
    if not note.lines.exists():
        raise ValidationError("Aucune ligne à sortir.")

    reservation = note.reservation
    client = reservation.client
    # Blocage de la sortie si le solde n'est pas acquitté (sauf compte pro ou autorisation).
    summary = reservation_financials(reservation)
    if summary["balance_due"] > 0 and not client.is_professional_account and not allow_unpaid:
        raise ValidationError(
            {"solde": f"Solde non acquitté ({summary['balance_due']} FCFA). "
                      "Sortie bloquée sauf compte professionnel ou autorisation validée."}
        )

    for line in note.lines.select_related("article"):
        stock = get_or_create_stock(line.article)
        apply_movement(
            stock=stock, type=StockMovement.Type.EXIT, quantity=line.quantity,
            reason=f"Sortie {note.number}", actor=_actor(request), reservation=reservation,
        )

    note.validated = True
    note.validated_at = timezone.now()
    note.save(update_fields=["validated", "validated_at"])

    reservation.logistics_status = Reservation.LogisticsStatus.OUT
    reservation.save(update_fields=["logistics_status", "updated_at"])

    record_audit(request=request, action="departure.validate", entity=note,
                 after={"number": note.number, "reservation": reservation.code})
    return note


@transaction.atomic
def validate_return(note, request=None):
    """Valide une fiche de retour : retour, contrôle, et facturation perte/casse."""
    if note.validated:
        raise ValidationError("Cette fiche de retour est déjà validée.")
    if not note.lines.exists():
        raise ValidationError("Aucune ligne de retour.")

    reservation = note.reservation
    actor = _actor(request)
    has_anomaly = False

    for line in note.lines.select_related("article"):
        stock = get_or_create_stock(line.article)
        returned_physically = line.quantity_returned + line.quantity_damaged
        if returned_physically > 0:
            apply_movement(stock=stock, type=StockMovement.Type.RETURN,
                           quantity=returned_physically, reason=f"Retour {note.number}",
                           actor=actor, reservation=reservation)
        if line.quantity_returned > 0:
            apply_movement(stock=stock, type=StockMovement.Type.CONTROL_OK,
                           quantity=line.quantity_returned, reason=f"Contrôle conforme {note.number}",
                           actor=actor, reservation=reservation)
        if line.quantity_damaged > 0:
            apply_movement(stock=stock, type=StockMovement.Type.OUT_OF_SERVICE,
                           quantity=line.quantity_damaged, reason=f"Casse {note.number}",
                           actor=actor, reservation=reservation)
        if line.quantity_lost > 0:
            apply_movement(stock=stock, type=StockMovement.Type.LOSS,
                           quantity=line.quantity_lost, reason=f"Perte {note.number}",
                           actor=actor, reservation=reservation)

        # Facturation au prix de remplacement (perte et casse).
        rv = line.article.replacement_value
        if line.quantity_lost > 0:
            has_anomaly = True
            ExtraCharge.objects.create(
                reservation=reservation, kind=ExtraCharge.Kind.LOSS,
                label=f"Perte {line.quantity_lost} × {line.article.name}",
                amount=line.quantity_lost * rv, created_by=actor,
            )
        if line.quantity_damaged > 0:
            has_anomaly = True
            ExtraCharge.objects.create(
                reservation=reservation, kind=ExtraCharge.Kind.DAMAGE,
                label=f"Casse {line.quantity_damaged} × {line.article.name}",
                amount=line.quantity_damaged * rv, created_by=actor,
            )

    note.validated = True
    note.validated_at = timezone.now()
    note.save(update_fields=["validated", "validated_at"])

    reservation.logistics_status = (
        Reservation.LogisticsStatus.DISPUTE if has_anomaly
        else Reservation.LogisticsStatus.CONTROLLED
    )
    reservation.save(update_fields=["logistics_status", "updated_at"])

    record_audit(request=request, action="return.validate", entity=note,
                 after={"number": note.number, "anomaly": has_anomaly})
    return note


def _actor(request):
    if request is None:
        return None
    user = getattr(request, "user", None)
    return user if user and user.is_authenticated else None
