from rest_framework import serializers

from apps.catalog.models import Article

from .models import Stock, StockMovement
from .services import apply_movement, get_or_create_stock


class StockSerializer(serializers.ModelSerializer):
    article_reference = serializers.CharField(source="article.reference", read_only=True)
    article_name = serializers.CharField(source="article.name", read_only=True)
    total_owned = serializers.IntegerField(read_only=True)
    serviceable = serializers.IntegerField(read_only=True)
    is_low = serializers.BooleanField(read_only=True)

    class Meta:
        model = Stock
        fields = [
            "id",
            "article",
            "article_reference",
            "article_name",
            "usable",
            "out",
            "in_control",
            "in_repair",
            "lost",
            "out_of_service",
            "low_threshold",
            "total_owned",
            "serviceable",
            "is_low",
            "updated_at",
        ]
        read_only_fields = [
            "usable", "out", "in_control", "in_repair", "lost",
            "out_of_service", "updated_at",
        ]


class StockMovementSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_type_display", read_only=True)
    article_reference = serializers.CharField(
        source="stock.article.reference", read_only=True
    )
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = StockMovement
        fields = [
            "id",
            "stock",
            "article_reference",
            "type",
            "type_display",
            "quantity",
            "reason",
            "actor",
            "actor_name",
            "created_at",
        ]
        read_only_fields = fields

    def get_actor_name(self, obj) -> str:
        return obj.actor.get_username() if obj.actor else "—"


class MovementCreateSerializer(serializers.Serializer):
    article = serializers.PrimaryKeyRelatedField(queryset=Article.objects.all())
    type = serializers.ChoiceField(choices=StockMovement.Type.choices)
    quantity = serializers.IntegerField()
    reason = serializers.CharField(required=False, allow_blank=True, default="")

    def create(self, validated_data):
        stock = get_or_create_stock(validated_data["article"])
        request = self.context.get("request")
        actor = getattr(request, "user", None)
        return apply_movement(
            stock=stock,
            type=validated_data["type"],
            quantity=validated_data["quantity"],
            reason=validated_data.get("reason", ""),
            actor=actor if actor and actor.is_authenticated else None,
        )

    def to_representation(self, instance):
        return StockMovementSerializer(instance, context=self.context).data
