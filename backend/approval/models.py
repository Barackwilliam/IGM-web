from django.db import models
from django.utils.translation import gettext_lazy as _


class NeedsApproval(models.Model):
    """Kitu ambacho IGM lazima ikikubali kabla wateja hawajakiona."""

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PENDING = "pending", _("Waiting for review")
        APPROVED = "approved", _("Approved")
        REJECTED = "rejected", _("Rejected")

    status = models.CharField(
        _("status"), max_length=16, choices=Status, default=Status.DRAFT, editable=False
    )
    rejection_reason = models.TextField(_("rejection reason"), max_length=500, blank=True)
    submitted_at = models.DateTimeField(_("submitted at"), null=True, editable=False)

    class Meta:
        abstract = True
