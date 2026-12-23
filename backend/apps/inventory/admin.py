from django.contrib import admin

from .models import Stock, StockMovement


class StockMovementInline(admin.TabularInline):
    model = StockMovement
    extra = 0
    can_delete = False
    readonly_fields = ["type", "quantity", "reason", "actor", "created_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ["article", "usable", "out", "in_control", "in_repair",
                    "lost", "out_of_service", "low_threshold"]
    search_fields = ["article__reference", "article__name"]
    inlines = [StockMovementInline]


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ["created_at", "stock", "type", "quantity", "actor"]
    list_filter = ["type"]
    search_fields = ["stock__article__reference", "reason"]
    readonly_fields = [f.name for f in StockMovement._meta.fields]
