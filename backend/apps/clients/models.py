"""Fiches clients (Section 02 du cahier des charges)."""
from django.conf import settings
from django.db import models


class Client(models.Model):
    """Client : particulier, association ou entreprise."""

    class Type(models.TextChoices):
        PARTICULIER = "particulier", "Particulier"
        ASSOCIATION = "association", "Association"
        ENTREPRISE = "entreprise", "Entreprise"

    class PaymentTerms(models.TextChoices):
        COMPTANT = "comptant", "Comptant"
        RECEPTION = "reception", "À réception (compte pro)"
        TRENTE_JOURS = "30j", "30 jours (compte pro)"

    type = models.CharField(max_length=20, choices=Type.choices, default=Type.PARTICULIER)
    name = models.CharField("nom / dénomination", max_length=200)
    phone = models.CharField("téléphone", max_length=30, db_index=True)
    email = models.EmailField("courriel", blank=True, db_index=True)
    address = models.TextField("adresse", blank=True)

    # Contact représentant (associations / entreprises)
    contact_name = models.CharField("contact représentant", max_length=200, blank=True)
    contact_phone = models.CharField("téléphone du contact", max_length=30, blank=True)

    # Identifiants professionnels éventuels
    professional_id = models.CharField(
        "identifiants professionnels", max_length=100, blank=True
    )
    payment_terms = models.CharField(
        max_length=20, choices=PaymentTerms.choices, default=PaymentTerms.COMPTANT
    )
    is_professional_account = models.BooleanField(
        "compte professionnel", default=False,
        help_text="Autorise l'échéance à réception et la sortie sans solde complet.",
    )

    notes = models.TextField("observations", blank=True)
    is_active = models.BooleanField("actif", default=True)

    # Lien facultatif vers un compte utilisateur (espace client self-service)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="client_profile",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "client"
        verbose_name_plural = "clients"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["phone"]),
            models.Index(fields=["email"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_type_display()})"
