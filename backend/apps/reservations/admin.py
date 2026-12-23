from django.contrib import admin

from .models import Event, Reservation, ReservationLine


class ReservationLineInline(admin.TabularInline):
    model = ReservationLine
    extra = 1
    autocomplete_fields = ["article", "pack"]


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ["code", "client", "status", "logistics_status", "start", "end"]
    list_filter = ["status", "logistics_status"]
    search_fields = ["code", "client__name"]
    autocomplete_fields = ["client", "event"]
    inlines = [ReservationLineInline]
    readonly_fields = ["code", "created_at", "updated_at"]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["__str__", "nature", "date", "guest_count"]
    list_filter = ["nature"]
    search_fields = ["address", "onsite_contact"]
