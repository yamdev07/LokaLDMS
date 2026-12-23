"""Utilisateurs, rôles et journal d'audit (Section 02 du cahier des charges)."""
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.Model):
    """Rôle métier. Une personne peut en cumuler plusieurs."""

    class Code(models.TextChoices):
        CLIENT = "client", "Client"
        AGENT = "agent", "Agent commercial"
        MAGASINIER = "magasinier", "Magasinier"
        LIVREUR = "livreur", "Livreur / équipe terrain"
        CAISSE = "caisse", "Caisse / comptabilité"
        GERANT = "gerant", "Administrateur / gérant"

    code = models.CharField(max_length=20, choices=Code.choices, unique=True)
    label = models.CharField(max_length=80)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name = "rôle"
        verbose_name_plural = "rôles"
        ordering = ["label"]

    def __str__(self) -> str:
        return self.label


class User(AbstractUser):
    """Utilisateur du système. Authentification par identifiant + mot de passe haché."""

    phone = models.CharField("téléphone", max_length=30, blank=True)
    roles = models.ManyToManyField(Role, blank=True, related_name="users")
    is_active = models.BooleanField(
        "actif",
        default=True,
        help_text="Le gérant désactive les comptes inutilisés plutôt que de les supprimer.",
    )

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"

    @property
    def role_codes(self) -> set[str]:
        return {r.code for r in self.roles.all()}

    def has_role(self, *codes: str) -> bool:
        """Vrai si l'utilisateur possède au moins un des rôles demandés (ou est superuser)."""
        if self.is_superuser:
            return True
        return bool(self.role_codes.intersection(codes))

    @property
    def is_gerant(self) -> bool:
        return self.is_superuser or self.has_role(Role.Code.GERANT)

    @property
    def is_staff_member(self) -> bool:
        """Membre interne : tout rôle autre que simple client."""
        return self.is_superuser or bool(
            self.role_codes.difference({Role.Code.CLIENT})
        )


class AuditLog(models.Model):
    """Trace d'une action sensible : auteur, date, entité et valeurs avant/après."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_entries",
    )
    action = models.CharField(max_length=60)
    entity_type = models.CharField(max_length=80)
    entity_id = models.CharField(max_length=40, blank=True)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    justification = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "entrée d'audit"
        verbose_name_plural = "journal d'audit"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["entity_type", "entity_id"]),
            models.Index(fields=["-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} · {self.action} · {self.entity_type}#{self.entity_id}"
