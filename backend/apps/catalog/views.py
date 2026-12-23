from rest_framework import viewsets
from rest_framework.permissions import AllowAny

from apps.accounts.models import Role
from apps.accounts.permissions import role_required
from apps.accounts.services import record_audit

from .models import Article, Category, Pack, Tariff
from .serializers import (
    ArticleSerializer,
    CategorySerializer,
    PackSerializer,
    TariffSerializer,
)

GerantWrite = role_required(Role.Code.GERANT)


class _PublicCatalogMixin:
    """Lecture publique (catalogue visiteur) ; écriture réservée au gérant."""

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        return [GerantWrite()]

    def _is_staff(self) -> bool:
        user = self.request.user
        return bool(user and user.is_authenticated and user.is_staff_member)


class CategoryViewSet(_PublicCatalogMixin, viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    search_fields = ["name"]
    ordering_fields = ["position", "name"]

    def get_queryset(self):
        qs = Category.objects.all()
        return qs if self._is_staff() else qs.filter(is_active=True)


class ArticleViewSet(_PublicCatalogMixin, viewsets.ModelViewSet):
    serializer_class = ArticleSerializer
    filterset_fields = ["category", "is_active", "stock_tracking"]
    search_fields = ["name", "reference", "description"]
    ordering_fields = ["name", "reference", "created_at"]

    def get_queryset(self):
        qs = Article.objects.select_related("category").prefetch_related("tariffs")
        return qs if self._is_staff() else qs.filter(is_active=True)

    def perform_create(self, serializer):
        article = serializer.save()
        record_audit(request=self.request, action="article.create", entity=article,
                     after={"reference": article.reference, "price": article.current_price()})

    def perform_update(self, serializer):
        before = {"price": serializer.instance.current_price(),
                  "is_active": serializer.instance.is_active}
        article = serializer.save()
        record_audit(request=self.request, action="article.update", entity=article,
                     before=before,
                     after={"price": article.current_price(), "is_active": article.is_active})


class PackViewSet(_PublicCatalogMixin, viewsets.ModelViewSet):
    serializer_class = PackSerializer
    filterset_fields = ["is_active"]
    search_fields = ["name", "reference"]
    ordering_fields = ["name", "reference", "price_ttc"]

    def get_queryset(self):
        qs = Pack.objects.prefetch_related("components__article")
        return qs if self._is_staff() else qs.filter(is_active=True)

    def perform_create(self, serializer):
        pack = serializer.save()
        record_audit(request=self.request, action="pack.create", entity=pack,
                     after={"reference": pack.reference, "price_ttc": pack.price_ttc})

    def perform_update(self, serializer):
        before = {"price_ttc": serializer.instance.price_ttc}
        pack = serializer.save()
        record_audit(request=self.request, action="pack.update", entity=pack,
                     before=before, after={"price_ttc": pack.price_ttc})


class TariffViewSet(viewsets.ModelViewSet):
    """Historique des tarifs. Création = nouveau tarif daté (gérant)."""

    serializer_class = TariffSerializer
    queryset = Tariff.objects.select_related("article").all()
    filterset_fields = ["article"]
    ordering_fields = ["effective_date"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            from rest_framework.permissions import IsAuthenticated

            return [IsAuthenticated()]
        return [GerantWrite()]

    def perform_create(self, serializer):
        tariff = serializer.save()
        record_audit(request=self.request, action="tariff.create", entity=tariff.article,
                     after={"price_ttc": tariff.price_ttc, "effective_date": str(tariff.effective_date)})
