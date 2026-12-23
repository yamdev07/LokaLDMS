"""Devis, factures, paiements, cautions et frais (Section 06)."""
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.reservations.models import Reservation


def _next_number(prefix: str, model, field: str = "number") -> str:
    year = timezone.localdate().year
    count = model.objects.filter(**{f"{field}__startswith": f"{prefix}-{year}-"}).count()
    return f"{prefix}-{year}-{count + 1:04d}"


class Quote(models.Model):
    """Devis : montants figés à l'émission (un devis accepté n'est pas altéré)."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Brouillon"
        SENT = "sent", "Envoyé"
        ACCEPTED = "accepted", "Accepté"
        REFUSED = "refused", "Refusé"
        EXPIRED = "expired", "Expiré"

    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="quotes")
    number = models.CharField(max_length=20, unique=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)

    total_location = models.PositiveIntegerField("total location TTC", default=0)
    deposit_rate = models.FloatField("taux d'acompte", default=0.30)
    deposit_amount = models.PositiveIntegerField("acompte", default=0)
    caution_multiplier = models.FloatField("multiplicateur caution", default=2.5)
    caution_amount = models.PositiveIntegerField("caution", default=0)

    issued_at = models.DateTimeField(auto_now_add=True)
    valid_until = models.DateField("valable jusqu'au", null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="quotes_created",
    )

    class Meta:
        verbose_name = "devis"
        verbose_name_plural = "devis"
        ordering = ["-issued_at"]

    def __str__(self) -> str:
        return self.number or f"Devis (brouillon) · {self.reservation.code}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = _next_number("DEV", Quote)
        super().save(*args, **kwargs)

    @property
    def balance_amount(self) -> int:
        return self.total_location - self.deposit_amount


class ExtraCharge(models.Model):
    """Frais supplémentaire (retard, perte, casse, nettoyage...) après validation."""

    class Kind(models.TextChoices):
        LATE = "late", "Retard / jours supplémentaires"
        LOSS = "loss", "Perte"
        DAMAGE = "damage", "Casse / dommage"
        CLEANING = "cleaning", "Remise en état / nettoyage"
        TRANSPORT = "transport", "Trajet supplémentaire"
        PENALTY = "penalty", "Pénalité de non-paiement"
        OTHER = "other", "Autre"

    reservation = models.ForeignKey(
        Reservation, on_delete=models.CASCADE, related_name="extra_charges"
    )
    kind = models.CharField(max_length=12, choices=Kind.choices)
    label = models.CharField(max_length=200)
    amount = models.PositiveIntegerField("montant (FCFA)")
    validated = models.BooleanField("validé", default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="extra_charges_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "frais supplémentaire"
        verbose_name_plural = "frais supplémentaires"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} · {self.amount} FCFA"


class Invoice(models.Model):
    """Facture générée à partir de la réservation et des frais validés."""

    class Status(models.TextChoices):
        ISSUED = "issued", "Émise"
        PARTIAL = "partial", "Partiellement payée"
        PAID = "paid", "Payée"
        CANCELLED = "cancelled", "Annulée"

    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="invoices")
    number = models.CharField(max_length=20, unique=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ISSUED)

    total_location = models.PositiveIntegerField("total location TTC", default=0)
    extra_total = models.PositiveIntegerField("total frais", default=0)
    total = models.PositiveIntegerField("total à payer", default=0)

    issued_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="invoices_created",
    )

    class Meta:
        verbose_name = "facture"
        verbose_name_plural = "factures"
        ordering = ["-issued_at"]

    def __str__(self) -> str:
        return self.number or f"Facture (brouillon) · {self.reservation.code}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = _next_number("FAC", Invoice)
        super().save(*args, **kwargs)


class Payment(models.Model):
    """Encaissement ou mouvement financier tracé (avec reçu et référence).

    La caution est suivie par les genres caution_in/caution_refund, dans un
    registre distinct du chiffre d'affaires.
    """

    class Kind(models.TextChoices):
        DEPOSIT = "deposit", "Acompte"
        BALANCE = "balance", "Solde location"
        FEE = "fee", "Frais supplémentaires"
        PENALTY = "penalty", "Pénalité"
        CAUTION_IN = "caution_in", "Caution encaissée"
        CAUTION_REFUND = "caution_refund", "Caution restituée"
        CAUTION_RETAINED = "caution_retained", "Caution retenue"
        REFUND = "refund", "Remboursement"

    class Method(models.TextChoices):
        CASH = "cash", "Espèces"
        TRANSFER = "transfer", "Virement"
        MOBILE_MONEY = "mobile_money", "Mobile Money"
        OTHER = "other", "Autre"

    #: Genres relevant du registre de caution (hors chiffre d'affaires).
    CAUTION_KINDS = ("caution_in", "caution_refund", "caution_retained")
    #: Genres comptant comme encaissement du chiffre d'affaires.
    REVENUE_IN_KINDS = ("deposit", "balance", "fee", "penalty")

    reservation = models.ForeignKey(Reservation, on_delete=models.PROTECT, related_name="payments")
    kind = models.CharField(max_length=18, choices=Kind.choices)
    method = models.CharField(max_length=14, choices=Method.choices, default=Method.CASH)
    amount = models.PositiveIntegerField("montant (FCFA)")
    reference = models.CharField("référence", max_length=100, blank=True)
    receipt_number = models.CharField(max_length=20, unique=True, blank=True)
    note = models.TextField(blank=True)

    is_reversal = models.BooleanField("annulation/restitution", default=False)
    reverses = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="reversed_by"
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="payments_recorded",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "paiement"
        verbose_name_plural = "paiements"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["reservation", "kind"])]

    def __str__(self) -> str:
        return f"{self.receipt_number} · {self.get_kind_display()} · {self.amount} FCFA"

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = _next_number("REC", Payment, field="receipt_number")
        super().save(*args, **kwargs)
