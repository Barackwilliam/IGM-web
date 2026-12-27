from django.db import models
from django.utils.translation import gettext_lazy as _

from sellers.models import Shop


class AiRequest(models.Model):
    """Ombi moja la AI, kwa ajili ya vikomo na gharama. Draft yenyewe haihifadhiwi."""

    shop = models.ForeignKey(
        Shop, on_delete=models.PROTECT, related_name="ai_requests", verbose_name=_("shop")
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True, db_index=True)
    # Tupu = AI haikujibu.
    input_tokens = models.PositiveIntegerField(_("tokens sent"), null=True, editable=False)
    output_tokens = models.PositiveIntegerField(_("tokens received"), null=True, editable=False)

    class Meta:
        verbose_name = _("AI request")
        verbose_name_plural = _("AI requests")

    def __str__(self):
        return f"{self.shop} {self.created_at:%Y-%m-%d %H:%M}"
