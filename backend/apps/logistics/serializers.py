from django.db import transaction
from rest_framework import serializers

from .models import (
    DepartureLine,
    DepartureNote,
    Incident,
    Mission,
    ReturnLine,
    ReturnNote,
)


class MissionSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    reservation_code = serializers.CharField(source="reservation.code", read_only=True)
    assignee_name = serializers.SerializerMethodField()

    class Meta:
        model = Mission
        fields = [
            "id", "reservation", "reservation_code", "type", "type_display",
            "status", "status_display", "scheduled_at", "assignee", "assignee_name",
            "address", "contact", "phone", "done_at", "proof", "notes", "created_at",
        ]
        read_only_fields = ["created_at"]

    def get_assignee_name(self, obj) -> str:
        return obj.assignee.get_username() if obj.assignee else "—"


class DepartureLineSerializer(serializers.ModelSerializer):
    article_name = serializers.CharField(source="article.name", read_only=True)

    class Meta:
        model = DepartureLine
        fields = ["id", "article", "article_name", "quantity", "condition"]


class DepartureNoteSerializer(serializers.ModelSerializer):
    lines = DepartureLineSerializer(many=True)
    reservation_code = serializers.CharField(source="reservation.code", read_only=True)

    class Meta:
        model = DepartureNote
        fields = [
            "id", "reservation", "reservation_code", "number", "client_signed",
            "client_absent", "observations", "validated", "validated_at",
            "lines", "created_at",
        ]
        read_only_fields = ["number", "validated", "validated_at", "created_at"]

    @transaction.atomic
    def create(self, validated_data):
        lines = validated_data.pop("lines")
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        note = DepartureNote.objects.create(**validated_data)
        for line in lines:
            DepartureLine.objects.create(note=note, **line)
        return note

    @transaction.atomic
    def update(self, instance, validated_data):
        if instance.validated:
            raise serializers.ValidationError("Un bon validé n'est plus modifiable.")
        lines = validated_data.pop("lines", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            for line in lines:
                DepartureLine.objects.create(note=instance, **line)
        return instance


class ReturnLineSerializer(serializers.ModelSerializer):
    article_name = serializers.CharField(source="article.name", read_only=True)

    class Meta:
        model = ReturnLine
        fields = [
            "id", "article", "article_name", "quantity_expected",
            "quantity_returned", "quantity_damaged", "quantity_lost", "notes",
        ]


class ReturnNoteSerializer(serializers.ModelSerializer):
    lines = ReturnLineSerializer(many=True)
    reservation_code = serializers.CharField(source="reservation.code", read_only=True)

    class Meta:
        model = ReturnNote
        fields = [
            "id", "reservation", "reservation_code", "number", "client_signed",
            "client_absent", "observations", "validated", "validated_at",
            "lines", "created_at",
        ]
        read_only_fields = ["number", "validated", "validated_at", "created_at"]

    @transaction.atomic
    def create(self, validated_data):
        lines = validated_data.pop("lines")
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        note = ReturnNote.objects.create(**validated_data)
        for line in lines:
            ReturnLine.objects.create(note=note, **line)
        return note

    @transaction.atomic
    def update(self, instance, validated_data):
        if instance.validated:
            raise serializers.ValidationError("Une fiche validée n'est plus modifiable.")
        lines = validated_data.pop("lines", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            for line in lines:
                ReturnLine.objects.create(note=instance, **line)
        return instance


class IncidentSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    reservation_code = serializers.CharField(source="reservation.code", read_only=True)

    class Meta:
        model = Incident
        fields = [
            "id", "reservation", "reservation_code", "article", "type", "type_display",
            "status", "status_display", "description", "decision",
            "created_at", "resolved_at",
        ]
        read_only_fields = ["created_at", "resolved_at"]
