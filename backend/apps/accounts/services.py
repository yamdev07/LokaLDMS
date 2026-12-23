"""Services transverses : journalisation d'audit."""
from __future__ import annotations

from typing import Any

from .models import AuditLog


def _client_ip(request) -> str | None:
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record_audit(
    *,
    actor=None,
    action: str,
    entity,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    justification: str = "",
    request=None,
) -> AuditLog:
    """Enregistre une action sensible.

    `entity` peut être une instance de modèle ou un tuple (type, id).
    """
    if isinstance(entity, tuple):
        entity_type, entity_id = entity
    else:
        entity_type = entity.__class__.__name__
        entity_id = str(getattr(entity, "pk", "") or "")

    if actor is None and request is not None:
        actor = getattr(request, "user", None)
        if actor is not None and not getattr(actor, "is_authenticated", False):
            actor = None

    return AuditLog.objects.create(
        actor=actor,
        action=action,
        entity_type=str(entity_type),
        entity_id=str(entity_id),
        before=before,
        after=after,
        justification=justification,
        ip_address=_client_ip(request),
    )
