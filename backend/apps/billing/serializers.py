from rest_framework import serializers

from .models import ExtraCharge, Invoice, Payment, Quote


class QuoteSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    balance_amount = serializers.IntegerField(read_only=True)
    reservation_code = serializers.CharField(source="reservation.code", read_only=True)

    class Meta:
        model = Quote
        fields = [
            "id",
            "reservation",
            "reservation_code",
            "number",
            "status",
            "status_display",
            "total_location",
            "deposit_rate",
            "deposit_amount",
            "balance_amount",
            "caution_multiplier",
            "caution_amount",
            "issued_at",
            "valid_until",
            "accepted_at",
        ]
        read_only_fields = [
            "number", "total_location", "deposit_amount", "caution_amount",
            "issued_at", "accepted_at",
        ]


class ExtraChargeSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = ExtraCharge
        fields = [
            "id",
            "reservation",
            "kind",
            "kind_display",
            "label",
            "amount",
            "validated",
            "created_at",
        ]
        read_only_fields = ["validated", "created_at"]


class InvoiceSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    reservation_code = serializers.CharField(source="reservation.code", read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id",
            "reservation",
            "reservation_code",
            "number",
            "status",
            "status_display",
            "total_location",
            "extra_total",
            "total",
            "issued_at",
        ]
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id",
            "reservation",
            "kind",
            "kind_display",
            "method",
            "method_display",
            "amount",
            "reference",
            "receipt_number",
            "note",
            "is_reversal",
            "reverses",
            "actor",
            "actor_name",
            "created_at",
        ]
        read_only_fields = ["receipt_number", "actor", "created_at"]

    def get_actor_name(self, obj) -> str:
        return obj.actor.get_username() if obj.actor else "—"
