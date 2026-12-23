"""Transitions de réservation avec contrôle de disponibilité transactionnel."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.services import record_audit
from apps.inventory.models import Stock

from .availability import check_availability, expand_reservation_needs
from .models import Reservation


def _lock_and_check(reservation: Reservation):
    """Verrouille les stocks concernés puis vérifie la disponibilité (anti-concurrence)."""
    needs = expand_reservation_needs(reservation)
    # Verrou sur les lignes de stock : sérialise deux confirmations simultanées (T01).
    list(Stock.objects.select_for_update().filter(article_id__in=needs.keys()))
    shortages = check_availability(
        needs, reservation.start, reservation.end, exclude_reservation_id=reservation.id
    )
    if shortages:
        raise ValidationError({"disponibilite": shortages})
    return needs


@transaction.atomic
def confirm_reservation(reservation: Reservation, request=None) -> Reservation:
    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if reservation.status in (Reservation.Status.CONFIRMED, Reservation.Status.CLOSED):
        raise ValidationError("Réservation déjà confirmée ou clôturée.")
    if not reservation.lines.exists():
        raise ValidationError("Impossible de confirmer une réservation sans ligne.")
    _lock_and_check(reservation)
    before = {"status": reservation.status}
    reservation.status = Reservation.Status.CONFIRMED
    reservation.option_expires_at = None
    reservation.save(update_fields=["status", "option_expires_at", "updated_at"])
    record_audit(request=request, action="reservation.confirm", entity=reservation,
                 before=before, after={"status": reservation.status})
    return reservation


@transaction.atomic
def place_option(reservation: Reservation, hours: int | None = None, request=None) -> Reservation:
    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if reservation.status == Reservation.Status.CONFIRMED:
        raise ValidationError("Une réservation confirmée ne peut pas repasser en option.")
    _lock_and_check(reservation)
    hours = hours or settings.BUSINESS_RULES["OPTION_EXPIRY_HOURS"]
    before = {"status": reservation.status}
    reservation.status = Reservation.Status.OPTION
    reservation.option_expires_at = timezone.now() + timedelta(hours=hours)
    reservation.save(update_fields=["status", "option_expires_at", "updated_at"])
    record_audit(request=request, action="reservation.option", entity=reservation,
                 before=before, after={"status": reservation.status,
                                       "expires": reservation.option_expires_at.isoformat()})
    return reservation


def set_quote(reservation: Reservation, request=None) -> Reservation:
    before = {"status": reservation.status}
    reservation.status = Reservation.Status.QUOTE
    reservation.save(update_fields=["status", "updated_at"])
    record_audit(request=request, action="reservation.quote", entity=reservation,
                 before=before, after={"status": reservation.status})
    return reservation


def cancel_reservation(reservation: Reservation, reason: str = "", request=None) -> Reservation:
    if reservation.logistics_status in (
        Reservation.LogisticsStatus.OUT,
        Reservation.LogisticsStatus.PARTIAL_OUT,
    ):
        raise ValidationError("Annulation impossible : le matériel est déjà sorti.")
    before = {"status": reservation.status}
    reservation.status = Reservation.Status.CANCELLED
    reservation.save(update_fields=["status", "updated_at"])
    record_audit(request=request, action="reservation.cancel", entity=reservation,
                 before=before, after={"status": reservation.status}, justification=reason)
    return reservation
