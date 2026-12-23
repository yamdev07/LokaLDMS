from rest_framework.routers import DefaultRouter

from .views import AuditLogViewSet, RoleViewSet, UserViewSet

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("roles", RoleViewSet, basename="role")
router.register("audit-logs", AuditLogViewSet, basename="auditlog")

urlpatterns = router.urls
