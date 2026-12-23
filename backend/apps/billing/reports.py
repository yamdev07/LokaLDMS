"""Indicateurs du tableau de bord interne (Section 08)."""
from __future__ import annotations

from django.db.models import Count, F, Sum
from django.utils import timezone

from apps.inventory.models import Stock
from apps.reservations.models import Reservation

from .financials import reservation_financials
from .models import Payment


def _net_sum(qs, kinds) -> int:
    pos = qs.filter(kind__in=kinds, is_reversal=False).aggregate(s=Sum("amount"))["s"] or 0
    neg = qs.filter(kind__in=kinds, is_reversal=True).aggregate(s=Sum("amount"))["s"] or 0
    return pos - neg


def dashboard_metrics() -> dict:
    now = timezone.now()
    payments = Payment.objects.all()

    # Chiffre d'affaires encaissé (hors caution)
    revenue_total = _net_sum(payments, Payment.REVENUE_IN_KINDS)
    revenue_month = _net_sum(
        payments.filter(created_at__year=now.year, created_at__month=now.month),
        Payment.REVENUE_IN_KINDS,
    )

    # Registre de caution
    caution_held = (
        _net_sum(payments, ["caution_in"])
        - _net_sum(payments, ["caution_refund"])
        - _net_sum(payments, ["caution_retained"])
    )

    # Locations à venir (confirmées)
    upcoming_qs = (
        Reservation.objects.filter(status=Reservation.Status.CONFIRMED, start__gte=now)
        .select_related("client")
        .order_by("start")
    )
    # Retards : échéance passée, matériel non revenu/contrôlé
    late_qs = (
        Reservation.objects.filter(end__lt=now, status=Reservation.Status.CONFIRMED)
        .exclude(
            logistics_status__in=[
                Reservation.LogisticsStatus.RETURNED,
                Reservation.LogisticsStatus.CONTROLLED,
            ]
        )
        .select_related("client")
        .order_by("end")
    )

    # Stock critique
    stock_qs = (
        Stock.objects.filter(low_threshold__gt=0, usable__lte=F("low_threshold"))
        .select_related("article")
        .order_by("usable")
    )

    # Impayés (réservations actives avec solde dû)
    unpaid_amount = 0
    unpaid_count = 0
    active = Reservation.objects.filter(
        status__in=[Reservation.Status.CONFIRMED]
    ).prefetch_related("lines", "payments", "extra_charges")
    for res in active:
        due = reservation_financials(res)["balance_due"]
        if due > 0:
            unpaid_count += 1
            unpaid_amount += due

    counts_by_status = {
        row["status"]: row["n"]
        for row in Reservation.objects.values("status").annotate(n=Count("id"))
    }

    def brief(res):
        return {
            "id": res.id, "code": res.code, "client": res.client.name,
            "start": res.start, "end": res.end,
            "logistics_status": res.logistics_status,
        }

    return {
        "revenue_total": revenue_total,
        "revenue_month": revenue_month,
        "caution_held": caution_held,
        "upcoming_count": upcoming_qs.count(),
        "upcoming": [brief(r) for r in upcoming_qs[:8]],
        "late_count": late_qs.count(),
        "late": [brief(r) for r in late_qs[:8]],
        "stock_critical_count": stock_qs.count(),
        "stock_critical": [
            {"article": s.article.name, "reference": s.article.reference,
             "usable": s.usable, "threshold": s.low_threshold}
            for s in stock_qs[:8]
        ],
        "unpaid_count": unpaid_count,
        "unpaid_amount": unpaid_amount,
        "counts_by_status": counts_by_status,
    }
