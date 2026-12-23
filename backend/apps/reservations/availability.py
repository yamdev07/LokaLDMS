"""Moteur de disponibilité (Section 04).

Disponibilité sur un créneau = stock planifiable (serviceable)
− pic des quantités engagées qui se chevauchent à chaque instant.

Les packs sont décomposés en leurs articles composants. Les réservations
engageantes sont les options actives et les réservations confirmées.
"""
from __future__ import annotations

from collections import defaultdict

from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Article, PackComponent

from .models import Reservation, ReservationLine


def expand_line_needs(items: list[dict]) -> dict[int, int]:
    """Transforme des lignes (article/pack + quantité) en besoins par article.

    `items` : liste de {"article": id | None, "pack": id | None, "quantity": int}.
    """
    needs: dict[int, int] = defaultdict(int)
    pack_ids = [it["pack"] for it in items if it.get("pack")]
    components_by_pack: dict[int, list[tuple[int, int]]] = defaultdict(list)
    if pack_ids:
        for pc in PackComponent.objects.filter(pack_id__in=pack_ids):
            components_by_pack[pc.pack_id].append((pc.article_id, pc.quantity))

    for it in items:
        qty = int(it.get("quantity") or 0)
        if qty <= 0:
            continue
        if it.get("article"):
            needs[int(it["article"])] += qty
        elif it.get("pack"):
            for article_id, comp_qty in components_by_pack.get(int(it["pack"]), []):
                needs[article_id] += qty * comp_qty
    return dict(needs)


def expand_reservation_needs(reservation: Reservation) -> dict[int, int]:
    items = [
        {"article": ln.article_id, "pack": ln.pack_id, "quantity": ln.quantity}
        for ln in reservation.lines.all()
    ]
    return expand_line_needs(items)


def _committing_filter() -> Q:
    now = timezone.now()
    return Q(reservation__status=Reservation.Status.CONFIRMED) | Q(
        reservation__status=Reservation.Status.OPTION,
        reservation__option_expires_at__gt=now,
    )


def article_committed_intervals(
    article_id: int, window_start, window_end, exclude_reservation_id=None
) -> list[tuple]:
    """Intervalles (début, fin, quantité) engagés pour un article sur la fenêtre."""
    lines = (
        ReservationLine.objects.filter(
            Q(article_id=article_id) | Q(pack__components__article_id=article_id)
        )
        .filter(_committing_filter())
        .filter(
            reservation__start__lt=window_end,
            reservation__end__gt=window_start,
        )
        .select_related("reservation")
        .distinct()
    )
    if exclude_reservation_id:
        lines = lines.exclude(reservation_id=exclude_reservation_id)

    # Quantité de l'article apportée par chaque ligne (directe ou via pack).
    comp_cache: dict[int, int] = {}
    intervals = []
    for line in lines:
        if line.article_id == article_id:
            qty = line.quantity
        else:
            comp_qty = comp_cache.get(line.pack_id)
            if comp_qty is None:
                comp_qty = (
                    PackComponent.objects.filter(
                        pack_id=line.pack_id, article_id=article_id
                    )
                    .values_list("quantity", flat=True)
                    .first()
                    or 0
                )
                comp_cache[line.pack_id] = comp_qty
            qty = line.quantity * comp_qty
        if qty > 0:
            intervals.append((line.reservation.start, line.reservation.end, qty))
    return intervals


def peak_overlap(intervals: list[tuple], window_start, window_end) -> int:
    """Pic d'engagement simultané dans [window_start, window_end) par balayage."""
    points = []
    for start, end, qty in intervals:
        s = max(start, window_start)
        e = min(end, window_end)
        if s >= e:
            continue
        points.append((s, qty))
        points.append((e, -qty))
    # À temps égal, traiter les fins (-qty) avant les débuts (+qty) : intervalles demi-ouverts.
    points.sort(key=lambda p: (p[0], p[1]))
    current = peak = 0
    for _, delta in points:
        current += delta
        peak = max(peak, current)
    return peak


def article_availability(article: Article, start, end, exclude_reservation_id=None) -> int:
    stock = getattr(article, "stock", None)
    base = stock.serviceable if stock else 0
    intervals = article_committed_intervals(article.id, start, end, exclude_reservation_id)
    return base - peak_overlap(intervals, start, end)


def check_availability(
    needs: dict[int, int], start, end, exclude_reservation_id=None
) -> list[dict]:
    """Retourne la liste des ruptures : article, demandé, disponible."""
    shortages = []
    articles = Article.objects.select_related("stock").filter(id__in=needs.keys())
    by_id = {a.id: a for a in articles}
    for article_id, qty in needs.items():
        article = by_id.get(article_id)
        if article is None:
            continue
        available = article_availability(article, start, end, exclude_reservation_id)
        if available < qty:
            shortages.append(
                {
                    "article": article.id,
                    "reference": article.reference,
                    "name": article.name,
                    "requested": qty,
                    "available": available,
                }
            )
    return shortages
