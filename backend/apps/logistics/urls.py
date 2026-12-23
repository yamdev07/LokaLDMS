from rest_framework.routers import DefaultRouter

from .views import (
    DepartureNoteViewSet,
    IncidentViewSet,
    MissionViewSet,
    ReturnNoteViewSet,
)

router = DefaultRouter()
router.register("missions", MissionViewSet, basename="mission")
router.register("departure-notes", DepartureNoteViewSet, basename="departurenote")
router.register("return-notes", ReturnNoteViewSet, basename="returnnote")
router.register("incidents", IncidentViewSet, basename="incident")

urlpatterns = router.urls
