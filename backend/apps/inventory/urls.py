from rest_framework.routers import DefaultRouter

from .views import StockMovementViewSet, StockViewSet

router = DefaultRouter()
router.register("stocks", StockViewSet, basename="stock")
router.register("stock-movements", StockMovementViewSet, basename="stockmovement")

urlpatterns = router.urls
