from django.db import transaction
from rest_framework import serializers

from .models import Article, Category, Pack, PackComponent, Tariff


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description", "is_active", "position"]


class TariffSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tariff
        fields = ["id", "article", "price_ttc", "effective_date", "created_at"]
        read_only_fields = ["created_at"]


class ArticleSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    current_price = serializers.SerializerMethodField()
    stock_tracking_display = serializers.CharField(
        source="get_stock_tracking_display", read_only=True
    )
    # Prix initial facultatif à la création (crée un tarif daté).
    initial_price = serializers.IntegerField(
        write_only=True, required=False, min_value=0
    )

    class Meta:
        model = Article
        fields = [
            "id",
            "reference",
            "name",
            "category",
            "category_name",
            "description",
            "photo",
            "unit",
            "replacement_value",
            "stock_tracking",
            "stock_tracking_display",
            "is_active",
            "current_price",
            "initial_price",
            "created_at",
        ]
        read_only_fields = ["created_at"]

    def get_current_price(self, obj) -> int:
        return obj.current_price()

    def create(self, validated_data):
        price = validated_data.pop("initial_price", None)
        article = super().create(validated_data)
        if price is not None:
            Tariff.objects.create(article=article, price_ttc=price)
        return article

    def update(self, instance, validated_data):
        price = validated_data.pop("initial_price", None)
        article = super().update(instance, validated_data)
        if price is not None and price != article.current_price():
            Tariff.objects.create(article=article, price_ttc=price)
        return article


class PackComponentSerializer(serializers.ModelSerializer):
    article_name = serializers.CharField(source="article.name", read_only=True)
    article_reference = serializers.CharField(source="article.reference", read_only=True)
    unit_price = serializers.SerializerMethodField()

    class Meta:
        model = PackComponent
        fields = ["id", "article", "article_name", "article_reference", "quantity", "unit_price"]

    def get_unit_price(self, obj) -> int:
        return obj.article.current_price()


class PackSerializer(serializers.ModelSerializer):
    components = PackComponentSerializer(many=True)
    components_unit_total = serializers.SerializerMethodField()
    replacement_value = serializers.IntegerField(read_only=True)

    class Meta:
        model = Pack
        fields = [
            "id",
            "reference",
            "name",
            "description",
            "photo",
            "price_ttc",
            "is_active",
            "components",
            "components_unit_total",
            "replacement_value",
            "created_at",
        ]
        read_only_fields = ["created_at"]

    def get_components_unit_total(self, obj) -> int:
        """Somme des prix unitaires (pour comparaison avec le prix du pack)."""
        return sum(c.article.current_price() * c.quantity for c in obj.components.all())

    def validate_components(self, value):
        if not value:
            raise serializers.ValidationError("Un pack doit contenir au moins un composant.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        components = validated_data.pop("components")
        pack = Pack.objects.create(**validated_data)
        for comp in components:
            PackComponent.objects.create(pack=pack, **comp)
        return pack

    @transaction.atomic
    def update(self, instance, validated_data):
        components = validated_data.pop("components", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if components is not None:
            instance.components.all().delete()
            for comp in components:
                PackComponent.objects.create(pack=instance, **comp)
        return instance
