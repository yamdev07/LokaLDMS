from django.contrib import admin

from .models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ["name", "type", "phone", "email", "is_professional_account", "is_active"]
    list_filter = ["type", "is_active", "is_professional_account", "payment_terms"]
    search_fields = ["name", "phone", "email", "contact_name", "professional_id"]
    autocomplete_fields = ["user"]
