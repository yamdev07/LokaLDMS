"""Permissions par rôle, contrôlées au serveur (pas uniquement par masquage de menus)."""
from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import Role


class HasRole(BasePermission):
    """Classe de base : autorise si l'utilisateur possède un des `required_roles`."""

    required_roles: tuple[str, ...] = ()

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        roles = getattr(view, "required_roles", None) or self.required_roles
        if not roles:
            return True
        return user.has_role(*roles)


def role_required(*codes: str):
    """Fabrique une permission exigeant un des rôles donnés."""

    class _Perm(HasRole):
        required_roles = codes

    _Perm.__name__ = "RoleRequired_" + "_".join(codes)
    return _Perm


class IsGerant(HasRole):
    required_roles = (Role.Code.GERANT,)


class IsInternalStaff(BasePermission):
    """Tout membre interne (tout rôle sauf simple client)."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_staff_member)


class ReadOnlyOrRole(HasRole):
    """Lecture ouverte aux authentifiés ; écriture réservée aux rôles requis."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return super().has_permission(request, view)
