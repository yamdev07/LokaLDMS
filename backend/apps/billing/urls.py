from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    DashboardView,
    ExtraChargeViewSet,
    FinancialSummaryView,
    InvoiceViewSet,
    PaymentViewSet,
    QuoteViewSet,
)

router = DefaultRouter()
router.register("quotes", QuoteViewSet, basename="quote")
router.register("extra-charges", ExtraChargeViewSet, basename="extracharge")
router.register("invoices", InvoiceViewSet, basename="invoice")
router.register("payments", PaymentViewSet, basename="payment")

urlpatterns = router.urls + [
    path(
        "reservations/<int:reservation_id>/financials/",
        FinancialSummaryView.as_view(),
        name="reservation-financials",
    ),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
]
