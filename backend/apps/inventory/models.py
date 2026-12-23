"""Stock par article et historique des mouvements (Section 04)."""
from django.conf import settings
from django.db import models

from apps.catalog.models import Article


class Stock(models.Model):
    """État physique du stock d'un article, réparti par bucket.

    La « quantité réservée » n'est pas stockée ici : elle est calculée par période
    à partir des réservations qui se chevauchent (moteur de disponibilité).
    """

    article = models.OneToOneField(
        Article, on_delete=models.CASCADE, related_name="stock"
    )
    usable = models.PositiveIntegerField("utilisable", default=0)
    out = models.PositiveIntegerField("sortie (en location)", default=0)
    in_control = models.PositiveIntegerField("en contrôle", default=0)
    in_repair = models.PositiveIntegerField("en réparation", default=0)
    lost = models.PositiveIntegerField("perdu", default=0)
    out_of_service = models.PositiveIntegerField("hors service", default=0)

    low_threshold = models.PositiveIntegerField(
        "seuil d'alerte stock faible", default=0
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "stock"
        verbose_name_plural = "stocks"

    def __str__(self) -> str:
        return f"Stock {self.article.reference} · utilisable {self.usable}"

    @property
    def total_owned(self) -> int:
        return (
            self.usable + self.out + self.in_control
            + self.in_repair + self.lost + self.out_of_service
        )

    @property
    def serviceable(self) -> int:
        """Base planifiable : unités en bon état qui tournent (hors réparation/perte/HS)."""
        return self.usable + self.out + self.in_control

    @property
    def is_low(self) -> bool:
        return self.low_threshold > 0 and self.usable <= self.low_threshold


class StockMovement(models.Model):
    """Mouvement de stock : trace toute variation d'état, avec motif et auteur."""

    class Type(models.TextChoices):
        INITIAL = "initial", "Stock initial"
        ENTRY = "entry", "Entrée"
        EXIT = "exit", "Sortie (location)"
        RETURN = "return", "Retour"
        CONTROL_OK = "control_ok", "Contrôle conforme (remise utilisable)"
        TO_REPAIR = "to_repair", "Mise en réparation"
        REPAIR_DONE = "repair_done", "Réparation terminée"
        LOSS = "loss", "Perte"
        OUT_OF_SERVICE = "out_of_service", "Hors service / casse"
        ADJUST = "adjust", "Ajustement motivé"

    stock = models.ForeignKey(
        Stock, on_delete=models.CASCADE, related_name="movements"
    )
    type = models.CharField(max_length=20, choices=Type.choices)
    quantity = models.IntegerField("quantité")
    reason = models.TextField("motif", blank=True)
    reservation = models.ForeignKey(
        "reservations.Reservation",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="stock_movements",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="stock_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "mouvement de stock"
        verbose_name_plural = "mouvements de stock"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["stock", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.get_type_display()} · {self.quantity} · {self.stock.article.reference}"
