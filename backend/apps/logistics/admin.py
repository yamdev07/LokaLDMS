from django.contrib import admin

from .models import (
    DepartureLine,
    DepartureNote,
    Incident,
    Mission,
    ReturnLine,
    ReturnNote,
)


@admin.register(Mission)
class MissionAdmin(admin.ModelAdmin):
    list_display = ["reservation", "type", "status", "scheduled_at", "assignee"]
    list_filter = ["type", "status"]
    search_fields = ["reservation__code"]


class DepartureLineInline(admin.TabularInline):
    model = DepartureLine
    extra = 1
    autocomplete_fields = ["article"]


@admin.register(DepartureNote)
class DepartureNoteAdmin(admin.ModelAdmin):
    list_display = ["number", "reservation", "validated", "created_at"]
    list_filter = ["validated"]
    search_fields = ["number", "reservation__code"]
    inlines = [DepartureLineInline]
    readonly_fields = ["number", "validated", "validated_at"]


class ReturnLineInline(admin.TabularInline):
    model = ReturnLine
    extra = 1
    autocomplete_fields = ["article"]


@admin.register(ReturnNote)
class ReturnNoteAdmin(admin.ModelAdmin):
    list_display = ["number", "reservation", "validated", "created_at"]
    list_filter = ["validated"]
    search_fields = ["number", "reservation__code"]
    inlines = [ReturnLineInline]
    readonly_fields = ["number", "validated", "validated_at"]


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ["reservation", "type", "status", "created_at"]
    list_filter = ["type", "status"]
    search_fields = ["reservation__code", "description"]
