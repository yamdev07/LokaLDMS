"""Missions, bons de sortie, fiches de retour et incidents (Section 07)."""
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.catalog.models import Article
from apps.reservations.models import Reservation


def _next_number(prefix: str, model) -> str:
    year = timezone.localdate().year
    count = model.objects.filter(number__startswith=f"{prefix}-{year}-").count()
    return f"{prefix}-{year}-{count + 1:04d}"


class Mission(models.Model):
    """Mission terrain affectée (livraison ou reprise)."""

    class Type(models.TextChoices):
        DELIVERY = "delivery", "Livraison"
        PICKUP = "pickup", "Reprise"

    class Status(models.TextChoices):
        PLANNED = "planned", "Planifiée"
        IN_PROGRESS = "in_progress", "En cours"
        DONE = "done", "Effectuée"
        FAILED = "failed", "Échouée"

    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="missions")
    type = models.CharField(max_length=10, choices=Type.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLANNED)
    scheduled_at = models.DateTimeField("créneau prévu", null=True, blank=True)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="missions",
    )
    address = models.TextField("adresse", blank=True)
    contact = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    done_at = models.DateTimeField(null=True, blank=True)
    proof = models.ImageField(upload_to="missions/", null=True, blank=True)
    notes = models.TextField("observations", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "mission"
        verbose_name_plural = "missions"
        ordering = ["scheduled_at", "id"]

    def __str__(self) -> str:
        return f"{self.get_type_display()} · {self.reservation.code}"


class DepartureNote(models.Model):
    """Bon de sortie : inventaire de départ, validation = sortie du stock."""

    reservation = models.ForeignKey(
        Reservation, on_delete=models.CASCADE, related_name="departure_notes"
    )
    number = models.CharField(max_length=20, unique=True, blank=True)
    client_signed = models.BooleanField("signé par le client", default=False)
    client_absent = models.BooleanField("client absent", default=False)
    observations = models.TextField(blank=True)
    validated = models.BooleanField("validé (stock sorti)", default=False)
    validated_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="departure_notes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "bon de sortie"
        verbose_name_plural = "bons de sortie"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.number or f"Bon de sortie (brouillon) · {self.reservation.code}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = _next_number("BS", DepartureNote)
        super().save(*args, **kwargs)


class DepartureLine(models.Model):
    note = models.ForeignKey(DepartureNote, on_delete=models.CASCADE, related_name="lines")
    article = models.ForeignKey(Article, on_delete=models.PROTECT, related_name="departure_lines")
    quantity = models.PositiveIntegerField()
    condition = models.CharField("état au départ", max_length=120, blank=True)

    class Meta:
        verbose_name = "ligne de bon de sortie"
        verbose_name_plural = "lignes de bon de sortie"
        unique_together = [("note", "article")]


class ReturnNote(models.Model):
    """Fiche de retour : comparaison attendu/reçu, validation = retour et contrôle."""

    reservation = models.ForeignKey(
        Reservation, on_delete=models.CASCADE, related_name="return_notes"
    )
    number = models.CharField(max_length=20, unique=True, blank=True)
    client_signed = models.BooleanField("signé par le client", default=False)
    client_absent = models.BooleanField("client absent", default=False)
    observations = models.TextField(blank=True)
    validated = models.BooleanField("validé (retour traité)", default=False)
    validated_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="return_notes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "fiche de retour"
        verbose_name_plural = "fiches de retour"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.number or f"Fiche de retour (brouillon) · {self.reservation.code}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = _next_number("BR", ReturnNote)
        super().save(*args, **kwargs)


class ReturnLine(models.Model):
    note = models.ForeignKey(ReturnNote, on_delete=models.CASCADE, related_name="lines")
    article = models.ForeignKey(Article, on_delete=models.PROTECT, related_name="return_lines")
    quantity_expected = models.PositiveIntegerField("attendu", default=0)
    quantity_returned = models.PositiveIntegerField("retourné conforme", default=0)
    quantity_damaged = models.PositiveIntegerField("endommagé", default=0)
    quantity_lost = models.PositiveIntegerField("perdu", default=0)
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "ligne de fiche de retour"
        verbose_name_plural = "lignes de fiche de retour"
        unique_together = [("note", "article")]


class Incident(models.Model):
    """Incident lié à une réservation et éventuellement à un article."""

    class Type(models.TextChoices):
        DELIVERY_FAILED = "delivery_failed", "Livraison impossible"
        LOSS = "loss", "Perte"
        DAMAGE = "damage", "Casse / dommage"
        LATE = "late", "Retard"
        DISPUTE = "dispute", "Contestation"
        OTHER = "other", "Autre"

    class Status(models.TextChoices):
        OPEN = "open", "Ouvert"
        IN_PROGRESS = "in_progress", "En traitement"
        ESCALATED = "escalated", "Transmis au gérant"
        RESOLVED = "resolved", "Résolu"

    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name="incidents")
    article = models.ForeignKey(
        Article, null=True, blank=True, on_delete=models.SET_NULL, related_name="incidents"
    )
    type = models.CharField(max_length=16, choices=Type.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    description = models.TextField()
    decision = models.TextField("décision", blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="incidents_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "incident"
        verbose_name_plural = "incidents"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_type_display()} · {self.reservation.code}"
