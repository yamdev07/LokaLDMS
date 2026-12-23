"""Événements, réservations, lignes et options (Section 05)."""
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.catalog.models import Article, Pack
from apps.clients.models import Client


class Event(models.Model):
    """Fiche événement : nature, lieu, horaires logistiques et prestations."""

    class Nature(models.TextChoices):
        MARIAGE = "mariage", "Mariage"
        SOIREE = "soiree", "Soirée"
        SALON = "salon", "Salon"
        SEMINAIRE = "seminaire", "Séminaire"
        RECEPTION = "reception", "Réception"
        AUTRE = "autre", "Autre"

    nature = models.CharField(max_length=20, choices=Nature.choices, default=Nature.AUTRE)
    date = models.DateField("date de l'événement")
    address = models.TextField("adresse complète", blank=True)
    guest_count = models.PositiveIntegerField("nombre d'invités", default=0)

    onsite_contact = models.CharField("contact sur place", max_length=200, blank=True)
    onsite_phone = models.CharField("téléphone sur place", max_length=30, blank=True)

    # Horaires détaillés (livraison, installation, événement, désinstallation, reprise)
    delivery_at = models.DateTimeField("livraison", null=True, blank=True)
    install_at = models.DateTimeField("installation", null=True, blank=True)
    event_start_at = models.DateTimeField("début de l'événement", null=True, blank=True)
    uninstall_at = models.DateTimeField("désinstallation", null=True, blank=True)
    pickup_at = models.DateTimeField("reprise", null=True, blank=True)

    delivery_included = models.BooleanField("livraison incluse", default=False)
    install_included = models.BooleanField("installation incluse", default=False)
    cleaning_included = models.BooleanField("nettoyage inclus", default=False)
    insurance_required = models.BooleanField("assurance exigée", default=False)

    notes = models.TextField("observations", blank=True)

    class Meta:
        verbose_name = "événement"
        verbose_name_plural = "événements"

    def __str__(self) -> str:
        return f"{self.get_nature_display()} du {self.date}"


class Reservation(models.Model):
    """Réservation : relie client, événement, lignes, créneau et modalités."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Demande"
        QUOTE = "quote", "Devis"
        OPTION = "option", "En option"
        CONFIRMED = "confirmed", "Confirmée"
        REFUSED = "refused", "Refusée"
        EXPIRED = "expired", "Expirée"
        CANCELLED = "cancelled", "Annulée"
        CLOSED = "closed", "Clôturée"

    class LogisticsStatus(models.TextChoices):
        PENDING = "pending", "À préparer"
        PREPARED = "prepared", "Préparée"
        OUT = "out", "Sortie"
        PARTIAL_OUT = "partial_out", "Sortie partielle"
        RETURNED = "returned", "Retournée"
        PARTIAL_RETURN = "partial_return", "Retour partiel"
        CONTROLLED = "controlled", "Contrôlée"
        DISPUTE = "dispute", "Litige"

    #: Statuts commerciaux qui engagent (bloquent) le stock.
    COMMITTING_STATUSES = (Status.OPTION, Status.CONFIRMED)

    code = models.CharField(max_length=20, unique=True, blank=True)
    client = models.ForeignKey(Client, on_delete=models.PROTECT, related_name="reservations")
    event = models.OneToOneField(
        Event, on_delete=models.SET_NULL, null=True, blank=True, related_name="reservation"
    )

    status = models.CharField(max_length=15, choices=Status.choices, default=Status.DRAFT)
    logistics_status = models.CharField(
        max_length=15, choices=LogisticsStatus.choices, default=LogisticsStatus.PENDING
    )

    # Créneau d'immobilisation réel (inclut la fenêtre logistique et le contrôle).
    start = models.DateTimeField("début d'immobilisation")
    end = models.DateTimeField("fin d'immobilisation")

    option_expires_at = models.DateTimeField("expiration de l'option", null=True, blank=True)

    notes = models.TextField("observations", blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="reservations_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "réservation"
        verbose_name_plural = "réservations"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "start", "end"]),
            models.Index(fields=["client"]),
        ]

    def __str__(self) -> str:
        return f"{self.code or '(brouillon)'} · {self.client.name}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_code() -> str:
        year = timezone.localdate().year
        count = Reservation.objects.filter(code__startswith=f"RES-{year}-").count()
        return f"RES-{year}-{count + 1:04d}"

    @property
    def total_location(self) -> int:
        """Total location TTC (somme des lignes, packs à prix propre)."""
        return sum(line.line_total for line in self.lines.all())

    @property
    def is_committing(self) -> bool:
        if self.status == self.Status.OPTION:
            return bool(self.option_expires_at and self.option_expires_at > timezone.now())
        return self.status == self.Status.CONFIRMED


class ReservationLine(models.Model):
    """Ligne de réservation : un article OU un pack, à prix figé."""

    reservation = models.ForeignKey(
        Reservation, on_delete=models.CASCADE, related_name="lines"
    )
    article = models.ForeignKey(
        Article, null=True, blank=True, on_delete=models.PROTECT, related_name="reservation_lines"
    )
    pack = models.ForeignKey(
        Pack, null=True, blank=True, on_delete=models.PROTECT, related_name="reservation_lines"
    )
    label = models.CharField("désignation", max_length=200, blank=True)
    quantity = models.PositiveIntegerField("quantité", default=1)
    unit_price = models.PositiveIntegerField("prix unitaire TTC figé (FCFA)", default=0)

    class Meta:
        verbose_name = "ligne de réservation"
        verbose_name_plural = "lignes de réservation"
        constraints = [
            models.CheckConstraint(
                name="line_article_xor_pack",
                check=(
                    models.Q(article__isnull=False, pack__isnull=True)
                    | models.Q(article__isnull=True, pack__isnull=False)
                ),
            )
        ]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.label or (self.article or self.pack)}"

    @property
    def line_total(self) -> int:
        return self.quantity * self.unit_price

    @property
    def is_pack(self) -> bool:
        return self.pack_id is not None
