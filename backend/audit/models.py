from django.conf import settings
from django.db import models


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError("Audit log haibadilishwi.")

    def delete(self):
        raise TypeError("Audit log haifutwi.")

    def bulk_update(self, *args, **kwargs):
        raise TypeError("Audit log haibadilishwi.")


class AuditLog(models.Model):
    """Nani alifanya nini, kwa kitu gani, na lini. Inaongezwa tu."""

    # Tupu = mfumo wenyewe (mfano webhook ya malipo).
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="aliyefanya",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    action = models.CharField("kitendo", max_length=64, db_index=True)
    target_type = models.CharField("aina ya kitu", max_length=64)
    target_id = models.CharField("id ya kitu", max_length=64)
    data = models.JSONField("maelezo", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("IP", null=True, blank=True)
    created_at = models.DateTimeField("muda", auto_now_add=True, db_index=True)

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        verbose_name = "kumbukumbu"
        verbose_name_plural = "kumbukumbu"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["target_type", "target_id"], name="audit_target_idx")]

    def __str__(self):
        return f"{self.action} {self.target_type}:{self.target_id}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("Audit log haibadilishwi.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Audit log haifutwi.")
