from __future__ import annotations

from typing import Any, Dict, Optional

from django.utils.functional import Promise

from .models import AuditLog


def _prepare_payload(payload: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not payload:
        return {}
    cleaned = {}
    for key, value in payload.items():
        if isinstance(value, Promise):
            value = str(value)
        cleaned[key] = value
    return cleaned


def log_audit(user, action: str, instance, before: Optional[Dict[str, Any]] = None, after: Optional[Dict[str, Any]] = None, request=None, metadata: Optional[Dict[str, Any]] = None):
    AuditLog.objects.create(
        user=user if getattr(user, "is_authenticated", False) else None,
        action=action,
        object_type=instance.__class__.__name__,
        object_id=str(getattr(instance, "pk", "")),
        diff_before=_prepare_payload(before),
        diff_after=_prepare_payload(after),
        metadata=_prepare_payload(metadata),
        ip_address=request.META.get("REMOTE_ADDR") if request else None,
        request_id=request.headers.get("X-Request-ID", "") if request else "",
    )
