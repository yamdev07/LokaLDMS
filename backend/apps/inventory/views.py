from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.permissions import IsInternalStaff, role_required
from apps.accounts.services import record_audit

from .models import Stock, StockMovement
from .serializers import (
    MovementCreateSerializer,
    StockMovementSerializer,
    StockSerializer,
)

StockManager = role_required(Role.Code.MAGASINIER, Role.Code.GERANT)


class StockViewSet(mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                   mixins.ListModelMixin, viewsets.GenericViewSet):
    """Stocks par article. Lecture interne ; mouvements et seuils par magasinier/gérant."""

    serializer_class = StockSerializer
    queryset = Stock.objects.select_related("article").all()
    filterset_fields = ["article"]
    search_fields = ["article__reference", "article__name"]
    ordering_fields = ["usable", "updated_at"]

    def get_permissions(self):
        if self.action in ("update", "partial_update", "movement"):
            return [StockManager()]
        return [IsInternalStaff()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("low") == "1":
            # Stocks faibles : usable <= seuil (> 0)
            from django.db.models import F

            qs = qs.filter(low_threshold__gt=0, usable__lte=F("low_threshold"))
        return qs

    @action(detail=False, methods=["post"], url_path="movement")
    def movement(self, request):
        """Enregistre un mouvement de stock (entrée, sortie, retour, perte, ajustement...)."""
        serializer = MovementCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        movement = serializer.save()
        record_audit(
            request=request,
            action=f"stock.{movement.type}",
            entity=movement.stock.article,
            after={"type": movement.type, "quantity": movement.quantity,
                   "usable": movement.stock.usable},
            justification=movement.reason,
        )
        return Response(serializer.data, status=201)

    @action(detail=True, methods=["get"], url_path="movements")
    def movements(self, request, pk=None):
        """Historique des mouvements d'un stock."""
        stock = self.get_object()
        page = self.paginate_queryset(stock.movements.select_related("actor").all())
        serializer = StockMovementSerializer(page, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data)


class StockMovementViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                           viewsets.GenericViewSet):
    """Journal global des mouvements de stock (lecture interne)."""

    serializer_class = StockMovementSerializer
    queryset = StockMovement.objects.select_related("stock__article", "actor").all()
    permission_classes = [IsInternalStaff]
    filterset_fields = ["stock", "type", "stock__article"]
    search_fields = ["stock__article__reference", "reason"]
    ordering_fields = ["created_at"]
