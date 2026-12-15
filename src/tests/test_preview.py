from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from core.simulation import populate
from donations.models import Donation


class PreviewTests(TestCase):
    def test_normal_app_has_no_demo_entry(self):
        response = self.client.get("/login/")
        self.assertNotContains(response, "data-actor")
        self.assertNotContains(response, "FoodDemo!2026")
        self.assertEqual(self.client.post("/simulation/reset/").status_code, 404)

    def test_seed_refuses_normal_database(self):
        user = User.objects.create_user(username="ordinary")
        with self.assertRaises(RuntimeError):
            populate()
        self.assertTrue(User.objects.filter(pk=user.pk).exists())

    def test_only_upcoming_expiries_are_urgent(self):
        for minutes, urgent in [(-1, False), (30, True), (60, True), (61, False)]:
            listing = Donation(expiry_time=timezone.now() + timedelta(minutes=minutes))
            self.assertEqual(listing.is_expired_soon, urgent)


class DemoStateTests(TestCase):
    databases = {"default", "simulation"}

    def test_switch_reset_and_restore_on_same_origin(self):
        from unittest.mock import patch
        from django.test import override_settings

        live = User.objects.create_user(username="original")
        self.client.force_login(live)
        with override_settings(PRODUCTION=True), patch(
            "core.simulation.call_command"
        ), patch("core.simulation._ready", False):
            entry = self.client.get("/login/?demo=true&next=/dashboard/")
            self.assertEqual(entry.url, "/login/?next=%2Fdashboard%2F")
            self.assertContains(self.client.get(entry.url), "data-actor=", count=22)
            self.client.post(
                "/login/", {"username": "admin", "password": "FoodDemo!2026"}
            )
            self.assertEqual(self.client.get("/admin-panel/").status_code, 200)
            self.assertEqual(self.client.post("/simulation/reset/").status_code, 302)
            self.assertEqual(Donation.objects.using("simulation").count(), 40)
            self.assertEqual(self.client.get("/?demo=false").url, "/")
            self.assertEqual(self.client.get("/").wsgi_request.user.pk, live.pk)
            self.assertEqual(User.objects.count(), 1)
            self.assertFalse(Donation.objects.exists())


class ForwardedLoginTests(TestCase):
    databases = {"default", "simulation"}

    def test_forwarded_login_requires_origin_and_token(self):
        from unittest.mock import patch
        from django.test import Client, override_settings
        from preview import forwarded_host

        with patch.dict(
            "os.environ",
            CODESPACE_NAME="test-workspace",
            GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN="app.github.dev",
        ):
            host = forwarded_host(9021)
        self.assertEqual(host, "test-workspace-9021.app.github.dev")
        origin = f"https://{host}"
        from runpy import run_path
        from foodconnect import settings as config

        with patch.dict(
            "os.environ",
            FOODCONNECT_PREVIEW_HOST=host,
            FOODCONNECT_PREVIEW_PORT="9021",
            FOODCONNECT_PRODUCTION="false",
        ):
            origins = run_path(config.__file__)["CSRF_TRUSTED_ORIGINS"]
        with override_settings(
            CSRF_TRUSTED_ORIGINS=origins, ALLOWED_HOSTS=["testserver", "localhost"]
        ), patch("core.simulation.call_command"), patch(
            "core.simulation._ready", False
        ):
            for demo in (False, True):
                client = Client(enforce_csrf_checks=True)
                if demo:
                    client.get("/login/?demo=true")
                page = client.get("/login/")
                token = str(page.context["csrf_token"])
                self.assertEqual(
                    client.post("/login/", HTTP_ORIGIN=origin).status_code, 403
                )
                data = {"csrfmiddlewaretoken": token}
                # The tunnel sends an HTTP Origin even when the ASGI scheme is HTTPS.
                for port, expected in [(9021, 200), (9022, 403)]:
                    response = client.post(
                        "/login/",
                        data,
                        secure=True,
                        HTTP_HOST="localhost:9021",
                        HTTP_ORIGIN=f"http://localhost:{port}",
                    )
                    self.assertEqual(response.status_code, expected)
                other = "https://another-workspace-9021.app.github.dev"
                self.assertEqual(
                    client.post("/login/", data, HTTP_ORIGIN=other).status_code, 403
                )
                self.assertEqual(
                    client.post("/login/", data, HTTP_ORIGIN=origin).status_code, 200
                )
