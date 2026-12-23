"""Catalogue : catégories, articles, historique des tarifs et packs (Section 03)."""
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField("nom", max_length=120, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField("active", default=True)
    position = models.PositiveIntegerField("ordre d'affichage", default=0)

    class Meta:
        verbose_name = "catégorie"
        verbose_name_plural = "catégories"
        ordering = ["position", "name"]

    def __str__(self) -> str:
        return self.name


class Article(models.Model):
    """Article de location. Le prix provient de l'historique des tarifs."""

    class StockTracking(models.TextChoices):
        QUANTITY = "quantity", "Par quantité"
        IDENTIFIED = "identified", "Par unité identifiée"

    reference = models.CharField("référence", max_length=40, unique=True)
    name = models.CharField("désignation", max_length=200)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="articles"
    )
    description = models.TextField(blank=True)
    photo = models.ImageField(upload_to="articles/", blank=True, null=True)
    unit = models.CharField("unité", max_length=30, default="pièce")
    replacement_value = models.PositiveIntegerField(
        "valeur de remplacement (FCFA)", default=0,
        help_text="Distincte du tarif de location ; facturée en cas de perte/casse.",
    )
    stock_tracking = models.CharField(
        max_length=12, choices=StockTracking.choices, default=StockTracking.QUANTITY
    )
    is_active = models.BooleanField("actif", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "article"
        verbose_name_plural = "articles"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.reference})"

    def current_price(self, on_date=None) -> int:
        """Tarif TTC applicable à une date (par défaut aujourd'hui)."""
        on_date = on_date or timezone.localdate()
        tariff = (
            self.tariffs.filter(effective_date__lte=on_date)
            .order_by("-effective_date", "-id")
            .first()
        )
        return tariff.price_ttc if tariff else 0


class Tariff(models.Model):
    """Tarif d'un article avec date d'effet (historique des prix)."""

    article = models.ForeignKey(
        Article, on_delete=models.CASCADE, related_name="tariffs"
    )
    price_ttc = models.PositiveIntegerField("tarif TTC (FCFA)")
    effective_date = models.DateField("date d'effet", default=timezone.localdate)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "tarif"
        verbose_name_plural = "tarifs"
        ordering = ["-effective_date", "-id"]
        unique_together = [("article", "effective_date")]

    def __str__(self) -> str:
        return f"{self.article.reference} · {self.price_ttc} FCFA ({self.effective_date})"


class Pack(models.Model):
    """Pack à prix propre ; sa composition déduit le stock réel des composants."""

    reference = models.CharField("référence", max_length=40, unique=True)
    name = models.CharField("désignation", max_length=200)
    description = models.TextField(blank=True)
    photo = models.ImageField(upload_to="packs/", blank=True, null=True)
    price_ttc = models.PositiveIntegerField("prix TTC (FCFA)")
    is_active = models.BooleanField("actif", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "pack"
        verbose_name_plural = "packs"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.reference})"

    @property
    def replacement_value(self) -> int:
        """Somme des valeurs de remplacement des composants."""
        return sum(c.article.replacement_value * c.quantity for c in self.components.all())


class PackComponent(models.Model):
    pack = models.ForeignKey(Pack, on_delete=models.CASCADE, related_name="components")
    article = models.ForeignKey(
        Article, on_delete=models.PROTECT, related_name="pack_memberships"
    )
    quantity = models.PositiveIntegerField("quantité", validators=[MinValueValidator(1)])

    class Meta:
        verbose_name = "composant de pack"
        verbose_name_plural = "composition du pack"
        unique_together = [("pack", "article")]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.article.name}"
