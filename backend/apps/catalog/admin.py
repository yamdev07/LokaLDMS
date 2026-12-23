from django.contrib import admin

from .models import Article, Category, Pack, PackComponent, Tariff


class TariffInline(admin.TabularInline):
    model = Tariff
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "position", "is_active"]
    list_editable = ["position", "is_active"]
    search_fields = ["name"]


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ["reference", "name", "category", "current_price", "replacement_value", "is_active"]
    list_filter = ["category", "is_active", "stock_tracking"]
    search_fields = ["reference", "name"]
    inlines = [TariffInline]


class PackComponentInline(admin.TabularInline):
    model = PackComponent
    extra = 2
    autocomplete_fields = ["article"]


@admin.register(Pack)
class PackAdmin(admin.ModelAdmin):
    list_display = ["reference", "name", "price_ttc", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["reference", "name"]
    inlines = [PackComponentInline]


@admin.register(Tariff)
class TariffAdmin(admin.ModelAdmin):
    list_display = ["article", "price_ttc", "effective_date"]
    list_filter = ["effective_date"]
    search_fields = ["article__reference", "article__name"]
