from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import AuditLog, Role, User


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "code", "label", "description"]


class UserSerializer(serializers.ModelSerializer):
    roles = RoleSerializer(many=True, read_only=True)
    role_codes = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "is_active",
            "roles",
            "role_codes",
            "last_login",
            "date_joined",
        ]
        read_only_fields = ["last_login", "date_joined"]

    def get_role_codes(self, obj) -> list[str]:
        return sorted(obj.role_codes)

    def get_full_name(self, obj) -> str:
        return obj.get_full_name() or obj.username


class UserWriteSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=False)
    role_codes = serializers.ListField(
        child=serializers.ChoiceField(choices=Role.Code.choices),
        required=False,
        write_only=True,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "is_active",
            "password",
            "role_codes",
        ]

    def validate_password(self, value):
        validate_password(value)
        return value

    def _apply_roles(self, user, codes):
        if codes is None:
            return
        roles = Role.objects.filter(code__in=codes)
        user.roles.set(roles)

    def create(self, validated_data):
        codes = validated_data.pop("role_codes", [])
        password = validated_data.pop("password", None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        self._apply_roles(user, codes)
        return user

    def update(self, instance, validated_data):
        codes = validated_data.pop("role_codes", None)
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        self._apply_roles(instance, codes)
        return instance

    def to_representation(self, instance):
        return UserSerializer(instance, context=self.context).data


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_name",
            "action",
            "entity_type",
            "entity_id",
            "before",
            "after",
            "justification",
            "ip_address",
            "created_at",
        ]

    def get_actor_name(self, obj) -> str:
        return obj.actor.get_username() if obj.actor else "—"


class LokaTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Ajoute le profil utilisateur à la réponse du jeton."""

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data
