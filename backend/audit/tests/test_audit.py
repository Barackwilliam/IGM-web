from unittest import mock

from django.db import DatabaseError
from django.test import TestCase

from accounts.models import User
from audit.models import AuditLog
from audit.services import record


class AuditLogTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("0712345678", full_name="Asha")
        self.log = record(None, "test.action", self.user, {"a": 1})

    def test_cannot_be_changed_or_deleted(self):
        self.log.action = "nyingine"
        for attempt in (
            self.log.save,
            self.log.delete,
            AuditLog.objects.all().delete,
            lambda: AuditLog.objects.update(action="x"),
        ):
            with self.assertRaises(TypeError):
                attempt()
        self.assertEqual(AuditLog.objects.get().action, "test.action")


class HealthTests(TestCase):
    def test_ok(self):
        self.assertEqual(self.client.get("/healthz").json(), {"status": "ok"})

    def test_database_down(self):
        with (
            mock.patch("config.views.connection.cursor", side_effect=DatabaseError),
            self.assertLogs("config.views", "ERROR"),
        ):
            self.assertEqual(self.client.get("/healthz").status_code, 503)
