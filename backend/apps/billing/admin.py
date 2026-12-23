from django.contrib import admin

from .models import ExtraCharge, Invoice, Payment, Quote


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = ["number", "reservation", "status", "total_location",
                    "deposit_amount", "caution_amount", "issued_at"]
    list_filter = ["status"]
    search_fields = ["number", "reservation__code"]
    readonly_fields = ["number", "issued_at"]


@admin.register(ExtraCharge)
class ExtraChargeAdmin(admin.ModelAdmin):
    list_display = ["reservation", "kind", "label", "amount", "validated"]
    list_filter = ["kind", "validated"]
    search_fields = ["reservation__code", "label"]


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ["number", "reservation", "status", "total", "issued_at"]
    list_filter = ["status"]
    search_fields = ["number", "reservation__code"]
    readonly_fields = ["number", "issued_at"]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["receipt_number", "reservation", "kind", "method",
                    "amount", "is_reversal", "created_at"]
    list_filter = ["kind", "method", "is_reversal"]
    search_fields = ["receipt_number", "reference", "reservation__code"]
    readonly_fields = ["receipt_number", "created_at"]
