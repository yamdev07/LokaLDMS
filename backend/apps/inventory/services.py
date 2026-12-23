"""Application des mouvements de stock avec transitions d'état contrôlées."""
from __future__ import annotations

from django.db import transaction
from rest_framework.exceptions import ValidationError

from .models import Stock, StockMovement

T = StockMovement.Type


def _take_from(stock: Stock, buckets: list[str], qty: int) -> None:
    """Retire `qty` unités en puisant dans `buckets` dans l'ordre donné."""
    available = sum(getattr(stock, b) for b in buckets)
    if available < qty:
        labels = ", ".join(buckets)
        raise ValidationError(
            f"Quantité insuffisante ({available} disponible(s) en [{labels}], {qty} demandé(s))."
        )
    remaining = qty
    for b in buckets:
        take = min(getattr(stock, b), remaining)
        setattr(stock, b, getattr(stock, b) - take)
        remaining -= take
        if remaining == 0:
            break


@transaction.atomic
def apply_movement(
    *, stock: Stock, type: str, quantity: int, reason: str = "", actor=None, reservation=None
) -> StockMovement:
    """Applique un mouvement et met à jour les buckets de façon atomique."""
    stock = Stock.objects.select_for_update().get(pk=stock.pk)

    if type == T.ADJUST:
        if stock.usable + quantity < 0:
            raise ValidationError("L'ajustement rendrait le stock utilisable négatif.")
        stock.usable += quantity
    else:
        if quantity <= 0:
            raise ValidationError("La quantité doit être strictement positive.")
        if type in (T.INITIAL, T.ENTRY):
            stock.usable += quantity
        elif type == T.EXIT:
            _take_from(stock, ["usable"], quantity)
            stock.out += quantity
        elif type == T.RETURN:
            _take_from(stock, ["out"], quantity)
            stock.in_control += quantity
        elif type == T.CONTROL_OK:
            _take_from(stock, ["in_control"], quantity)
            stock.usable += quantity
        elif type == T.TO_REPAIR:
            _take_from(stock, ["in_control", "usable"], quantity)
            stock.in_repair += quantity
        elif type == T.REPAIR_DONE:
            _take_from(stock, ["in_repair"], quantity)
            stock.usable += quantity
        elif type == T.LOSS:
            _take_from(stock, ["in_control", "out", "usable"], quantity)
            stock.lost += quantity
        elif type == T.OUT_OF_SERVICE:
            _take_from(stock, ["in_control", "usable"], quantity)
            stock.out_of_service += quantity
        else:
            raise ValidationError(f"Type de mouvement inconnu : {type}")

    stock.save()
    return StockMovement.objects.create(
        stock=stock, type=type, quantity=quantity, reason=reason,
        actor=actor, reservation=reservation,
    )


def get_or_create_stock(article) -> Stock:
    stock, _ = Stock.objects.get_or_create(article=article)
    return stock
