"""Calculs financiers en FCFA entiers (Section 06)."""
from __future__ import annotations

import math

from django.conf import settings
from django.db.models import Sum


def round_fcfa(value: float) -> int:
    """Arrondi commercial au FCFA entier (demi vers le haut)."""
    return int(math.floor(value + 0.5))


def compute_amounts(
    total_location: int, deposit_rate: float | None = None, caution_multiplier: float | None = None
) -> dict:
    rules = settings.BUSINESS_RULES
    deposit_rate = rules["DEPOSIT_RATE"] if deposit_rate is None else deposit_rate
    caution_multiplier = (
        rules["CAUTION_MULTIPLIER"] if caution_multiplier is None else caution_multiplier
    )
    deposit = round_fcfa(total_location * deposit_rate)
    caution = round_fcfa(total_location * caution_multiplier)
    balance = total_location - deposit
    return {
        "total_location": total_location,
        "deposit_rate": deposit_rate,
        "deposit_amount": deposit,
        "balance_amount": balance,
        "caution_multiplier": caution_multiplier,
        "caution_amount": caution,
        # Montant à régler à la prise en charge : solde + caution.
        "pickup_total": balance + caution,
    }


def reservation_financials(reservation) -> dict:
    """Synthèse financière d'une réservation (CA et registre de caution distincts)."""
    total_location = reservation.total_location
    amounts = compute_amounts(total_location)

    extra_total = (
        reservation.extra_charges.filter(validated=True).aggregate(s=Sum("amount"))["s"] or 0
    )
    invoiced_total = total_location + extra_total

    payments = list(reservation.payments.all())

    def net(kinds) -> int:
        total = 0
        for p in payments:
            if p.kind in kinds:
                total += -p.amount if p.is_reversal else p.amount
        return total

    deposit_paid = net(["deposit"])
    balance_paid = net(["balance"])
    fee_paid = net(["fee"])
    penalty_paid = net(["penalty"])
    refund_out = net(["refund"])
    revenue_collected = deposit_paid + balance_paid + fee_paid + penalty_paid - refund_out
    balance_due = invoiced_total - revenue_collected

    caution_in = net(["caution_in"])
    caution_refunded = net(["caution_refund"])
    caution_retained = net(["caution_retained"])
    caution_held = caution_in - caution_refunded - caution_retained

    return {
        **amounts,
        "extra_total": extra_total,
        "invoiced_total": invoiced_total,
        "deposit_paid": deposit_paid,
        "balance_paid": balance_paid,
        "fee_paid": fee_paid,
        "penalty_paid": penalty_paid,
        "refund_out": refund_out,
        "revenue_collected": revenue_collected,
        "balance_due": balance_due,
        "caution": {
            "due": amounts["caution_amount"],
            "received": caution_in,
            "refunded": caution_refunded,
            "retained": caution_retained,
            "held": caution_held,
        },
    }
