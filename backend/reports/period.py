"""Kipindi cha ripoti: kutoka siku ya kwanza hadi ya mwisho, zote zikiwemo."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.utils import timezone
from django.utils.translation import gettext as _

DEFAULT_DAYS = 30


@dataclass(frozen=True)
class Period:
    first: date
    last: date

    @property
    def days(self):
        return (self.last - self.first).days + 1

    @property
    def start(self):
        return _midnight(self.first)

    @property
    def end(self):
        """Mwanzo wa siku inayofuata, ili siku ya mwisho ihesabiwe yote."""
        return _midnight(self.last + timedelta(days=1))

    def before(self):
        """Kipindi kilichotangulia chenye urefu uleule, cha kulinganisha."""
        length = timedelta(days=self.days)
        return Period(self.first - length, self.last - length)


def last_days(days):
    today = timezone.localdate()
    return Period(today - timedelta(days=days - 1), today)


def shortcuts():
    """Vipindi vinavyotumika sana: (jina, kipindi)."""
    today = timezone.localdate()
    this_month = today.replace(day=1)
    last_month = this_month - timedelta(days=1)
    return [
        (_("7 days"), last_days(7)),
        (_("30 days"), last_days(DEFAULT_DAYS)),
        (_("This month"), Period(this_month, today)),
        (_("Last month"), Period(last_month.replace(day=1), last_month)),
        (_("This year"), Period(today.replace(month=1, day=1), today)),
    ]


def _midnight(day):
    return timezone.make_aware(datetime.combine(day, time.min))
