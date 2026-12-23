from rest_framework.routers import DefaultRouter

from .views import ArticleViewSet, CategoryViewSet, PackViewSet, TariffViewSet

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("articles", ArticleViewSet, basename="article")
router.register("packs", PackViewSet, basename="pack")
router.register("tariffs", TariffViewSet, basename="tariff")

urlpatterns = router.urls
