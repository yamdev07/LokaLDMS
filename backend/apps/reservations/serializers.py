from django.db import transaction
from rest_framework import serializers

from .models import Event, Reservation, ReservationLine, SignatureRequest


class EventSerializer(serializers.ModelSerializer):
    nature_display = serializers.CharField(source="get_nature_display", read_only=True)

    class Meta:
        model = Event
        fields = [
            "id",
            "nature",
            "nature_display",
            "date",
            "address",
            "guest_count",
            "onsite_contact",
            "onsite_phone",
            "delivery_at",
            "install_at",
            "event_start_at",
            "uninstall_at",
            "pickup_at",
            "delivery_included",
            "install_included",
            "cleaning_included",
            "insurance_required",
            "notes",
        ]


class ReservationLineSerializer(serializers.ModelSerializer):
    line_total = serializers.IntegerField(read_only=True)
    is_pack = serializers.BooleanField(read_only=True)

    class Meta:
        model = ReservationLine
        fields = [
            "id",
            "article",
            "pack",
            "label",
            "quantity",
            "unit_price",
            "line_total",
            "is_pack",
        ]
        extra_kwargs = {"unit_price": {"required": False}}

    def validate(self, attrs):
        article = attrs.get("article")
        pack = attrs.get("pack")
        if bool(article) == bool(pack):
            raise serializers.ValidationError(
                "Une ligne doit référencer soit un article, soit un pack (exactement un)."
            )
        return attrs


class ReservationSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.name", read_only=True)
    event = EventSerializer(read_only=True)
    lines = ReservationLineSerializer(many=True, read_only=True)
    total_location = serializers.IntegerField(read_only=True)
    is_committing = serializers.BooleanField(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    logistics_status_display = serializers.CharField(
        source="get_logistics_status_display", read_only=True
    )

    class Meta:
        model = Reservation
        fields = [
            "id",
            "code",
            "client",
            "client_name",
            "event",
            "status",
            "status_display",
            "logistics_status",
            "logistics_status_display",
            "start",
            "end",
            "option_expires_at",
            "notes",
            "lines",
            "total_location",
            "is_committing",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["code", "created_by", "created_at", "updated_at"]


class ReservationWriteSerializer(serializers.ModelSerializer):
    event = EventSerializer(required=False, allow_null=True)
    lines = ReservationLineSerializer(many=True)

    class Meta:
        model = Reservation
        fields = [
            "id",
            "client",
            "event",
            "start",
            "end",
            "notes",
            "lines",
        ]

    def validate(self, attrs):
        start = attrs.get("start") or getattr(self.instance, "start", None)
        end = attrs.get("end") or getattr(self.instance, "end", None)
        if start and end and end <= start:
            raise serializers.ValidationError(
                {"end": "La fin d'immobilisation doit être postérieure au début."}
            )
        return attrs

    def _freeze_price(self, line: dict) -> int:
        """Prix figé : fourni, sinon prix courant de l'article/pack."""
        if line.get("unit_price"):
            return line["unit_price"]
        if line.get("article"):
            return line["article"].current_price()
        if line.get("pack"):
            return line["pack"].price_ttc
        return 0

    def _label(self, line: dict) -> str:
        if line.get("label"):
            return line["label"]
        if line.get("article"):
            return line["article"].name
        if line.get("pack"):
            return line["pack"].name
        return ""

    @transaction.atomic
    def create(self, validated_data):
        event_data = validated_data.pop("event", None)
        lines_data = validated_data.pop("lines")
        request = self.context.get("request")
        if event_data:
            validated_data["event"] = Event.objects.create(**event_data)
        if request and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        reservation = Reservation.objects.create(**validated_data)
        for line in lines_data:
            ReservationLine.objects.create(
                reservation=reservation,
                article=line.get("article"),
                pack=line.get("pack"),
                label=self._label(line),
                quantity=line["quantity"],
                unit_price=self._freeze_price(line),
            )
        return reservation

    @transaction.atomic
    def update(self, instance, validated_data):
        event_data = validated_data.pop("event", None)
        lines_data = validated_data.pop("lines", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if event_data is not None:
            if instance.event:
                for attr, value in event_data.items():
                    setattr(instance.event, attr, value)
                instance.event.save()
            else:
                instance.event = Event.objects.create(**event_data)
                instance.save(update_fields=["event"])

        if lines_data is not None:
            instance.lines.all().delete()
            for line in lines_data:
                ReservationLine.objects.create(
                    reservation=instance,
                    article=line.get("article"),
                    pack=line.get("pack"),
                    label=self._label(line),
                    quantity=line["quantity"],
                    unit_price=self._freeze_price(line),
                )
        return instance

    def to_representation(self, instance):
        return ReservationSerializer(instance, context=self.context).data


class SignatureRequestSerializer(serializers.ModelSerializer):
    """Vue interne de l'état de la fiche à signer (jeton, statut, signature)."""

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    signature_url = serializers.SerializerMethodField()

    class Meta:
        model = SignatureRequest
        fields = [
            "token",
            "status",
            "status_display",
            "signer_name",
            "signer_phone",
            "signer_email",
            "signer_address",
            "accepted_terms",
            "signature_url",
            "signed_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_signature_url(self, obj) -> str | None:
        if not obj.signature:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.signature.url) if request else obj.signature.url


class FicheSignSerializer(serializers.Serializer):
    """Données soumises par le client lorsqu'il remplit et signe la fiche."""

    signer_name = serializers.CharField(max_length=200)
    signer_phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    signer_email = serializers.EmailField(required=False, allow_blank=True)
    signer_address = serializers.CharField(required=False, allow_blank=True)
    accept_terms = serializers.BooleanField()
    signature = serializers.CharField()  # image PNG en data URL (base64)

    def validate_accept_terms(self, value):
        if not value:
            raise serializers.ValidationError("Vous devez accepter les conditions.")
        return value

    def validate_signature(self, value):
        if not value.startswith("data:image/"):
            raise serializers.ValidationError("Format de signature invalide.")
        if len(value) > 2_000_000:
            raise serializers.ValidationError("Signature trop volumineuse.")
        return value


class AvailabilityQuerySerializer(serializers.Serializer):
    """Recherche de disponibilité sur un créneau pour une liste d'articles/packs."""

    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    items = serializers.ListField(child=serializers.DictField(), default=list)
    exclude_reservation = serializers.IntegerField(required=False)

    def validate(self, attrs):
        if attrs["end"] <= attrs["start"]:
            raise serializers.ValidationError("La fin doit être postérieure au début.")
        return attrs
