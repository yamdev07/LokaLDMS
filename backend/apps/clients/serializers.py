from rest_framework import serializers

from .models import Client


class ClientSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_type_display", read_only=True)

    class Meta:
        model = Client
        fields = [
            "id",
            "type",
            "type_display",
            "name",
            "phone",
            "email",
            "address",
            "contact_name",
            "contact_phone",
            "professional_id",
            "payment_terms",
            "is_professional_account",
            "notes",
            "is_active",
            "user",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        """Détection des doublons par téléphone ou courriel (Section 02)."""
        phone = attrs.get("phone") or getattr(self.instance, "phone", "")
        email = attrs.get("email") or getattr(self.instance, "email", "")
        qs = Client.objects.all()
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        conflicts = []
        if phone:
            match = qs.filter(phone=phone).first()
            if match:
                conflicts.append(f"téléphone déjà utilisé par « {match.name} » (#{match.pk})")
        if email:
            match = qs.filter(email__iexact=email).first()
            if match:
                conflicts.append(f"courriel déjà utilisé par « {match.name} » (#{match.pk})")
        force = self.context["request"].query_params.get("force") == "1"
        if conflicts and not force:
            raise serializers.ValidationError(
                {
                    "doublon": conflicts
                    + ["Ajoutez ?force=1 pour enregistrer malgré tout."]
                }
            )
        return attrs
