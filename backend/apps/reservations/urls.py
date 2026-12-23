from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import FichePublicView, FicheSignView, ReservationViewSet

router = DefaultRouter()
router.register("reservations", ReservationViewSet, basename="reservation")

urlpatterns = router.urls + [
    path("fiche/<uuid:token>/", FichePublicView.as_view(), name="fiche-public"),
    path("fiche/<uuid:token>/sign/", FicheSignView.as_view(), name="fiche-sign"),
]
