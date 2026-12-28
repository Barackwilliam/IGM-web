from config.ip import client_ip

from .models import AuditLog


def record(actor, action, target, data=None, request=None):
    """Andika kitendo muhimu. Iite ndani ya transaction ile ile ya kitendo chenyewe.

    Usiweke passwords, tokens au namba za kadi kwenye `data`.
    """
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target._meta.label_lower,
        target_id=str(target.pk),
        data=data or {},
        ip_address=client_ip(request) if request else None,
    )
