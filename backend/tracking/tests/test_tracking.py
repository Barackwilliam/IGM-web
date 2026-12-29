import json
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch
from urllib.error import URLError

from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from orders.models import Order
from orders.services import confirm_received
from orders.tests.test_tracking import TrackingTestCase
from tracking.models import Trip
from tracking.routes import MAX_POINTS, NoRoute, OpenRouteService, Route, find_route, thin

SHOP, HOME = (Decimal("-6.816100"), Decimal("39.280300")), (Decimal("-6.783000"), Decimal("39.223"))
ORS = "tracking.routes.OpenRouteService"


class TripTests(TrackingTestCase):
    def setUp(self):
        super().setUp()
        self.send()
        self.trip = Trip.objects.get()

    def add_home(self):
        Order.objects.update(latitude=HOME[0], longitude=HOME[1])

    def driver(self, name="here", place=SHOP):
        data = {"latitude": place[0], "longitude": place[1]}
        self.client.logout()
        return self.client.post(reverse(f"tracking:{name}", args=[self.trip.token]), data)

    def live(self, user=None):
        self.client.force_login(user or self.customer)
        return self.client.get(reverse("tracking:live", args=[self.order.number, self.part.pk]))

    def test_customer_follows_the_driver(self):
        self.add_home()
        self.assertEqual(self.live().json(), {"moving": False})
        self.assertEqual(self.driver().status_code, 204)
        news = self.live().json()
        self.assertEqual(news["place"], [-6.8161, 39.2803])
        self.assertEqual((news["away"], news["time"], news["lost"]), ("9.5 km", "29 min", ""))

    def test_without_a_home_pin_only_the_driver_is_shown(self):
        self.driver()
        self.assertNotIn("time", self.live().json())

    def test_only_customer_shop_and_staff_can_look(self):
        self.driver()
        for user, status in (
            (self.shop.owner, 200),
            (self.staff, 200),
            (self.other_part.shop.owner, 404),
            (self.new_shop("0712000077", "Duka la tatu", "retail").owner, 404),
        ):
            with self.subTest(user.phone):
                self.assertEqual(self.live(user).status_code, status)
        self.client.logout()
        url = reverse("tracking:live", args=[self.order.number, self.part.pk])
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_everything_ends_when_the_package_arrives(self):
        self.driver()
        confirm_received(self.part, self.customer)
        self.assertFalse(Trip.objects.exists())
        self.assertEqual(self.live().json(), {"over": True})
        self.assertEqual(self.driver().status_code, 410)
        page = self.client.get(reverse("tracking:driver", args=[self.trip.token]))
        self.assertContains(page, "This delivery is finished", status_code=410)
        self.assertNotContains(page, self.order.recipient, status_code=410)

    def test_driver_can_stop_sharing(self):
        self.driver()
        self.driver("stop")
        self.trip.refresh_from_db()
        self.assertIsNone(self.trip.place)
        self.assertEqual(self.live().json(), {"moving": False})

    def test_silent_driver_is_explained(self):
        self.driver()
        Trip.objects.update(seen_at=timezone.now() - timedelta(minutes=10))
        self.assertEqual(self.live().json()["lost"], "Last seen 10 min ago")

    def test_places_outside_tanzania_are_refused(self):
        self.assertEqual(self.driver(place=(51, 0)).status_code, 400)

    def test_time_follows_the_driver(self):
        self.add_home()
        self.driver()
        self.live()
        self.driver(place=(Decimal("-6.784"), Decimal("39.224")))
        self.assertEqual(self.live().json()["time"], "1 min")

    @override_settings(ROUTE_PROVIDER=ORS)
    def test_route_is_not_asked_on_every_look(self):
        self.add_home()
        self.driver()
        with patch("tracking.services.find_route", return_value=Route(5000, 600)) as find:
            for _ in range(3):
                self.live()
            self.assertEqual(find.call_count, 1)
            Trip.objects.update(routed_at=timezone.now() - timedelta(minutes=3))
            self.live()
            self.assertEqual(find.call_count, 2)

    def test_only_the_shop_gets_the_link(self):
        link = reverse("tracking:driver", args=[self.trip.token])
        self.client.force_login(self.shop.owner)
        self.assertContains(self.client.get(self.url()), link)
        self.client.force_login(self.customer)
        page = self.client.get(reverse("orders:order", args=[self.order.number]))
        self.assertContains(page, "data-live=")
        self.assertNotContains(page, self.trip.token)

    def test_customer_adds_home_once(self):
        url = reverse("tracking:home_pin", args=[self.order.number])
        self.client.force_login(self.customer)
        for place in (HOME, SHOP):
            self.client.post(url, {"latitude": place[0], "longitude": place[1]})
        self.assertEqual(Order.objects.get().pin, HOME)
        self.client.force_login(self.shop.owner)
        self.assertEqual(self.client.post(url).status_code, 404)


@override_settings(ROUTE_PROVIDER=ORS, ORS_API_KEY="key")
class RouteTests(SimpleTestCase):
    def test_reads_the_answer_and_sends_only_two_places(self):
        answer = {
            "features": [
                {
                    "properties": {"summary": {"distance": 9512.4, "duration": 1201.7}},
                    "geometry": {"coordinates": [[39.2803, -6.8161], [39.223, -6.783]]},
                }
            ]
        }
        with patch("tracking.routes.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value = BytesIO(json.dumps(answer).encode())
            route = find_route(SHOP, HOME)
        self.assertEqual((route.metres, route.seconds), (9512, 1202))
        self.assertEqual(route.points[0], [-6.8161, 39.2803])
        sent = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(sent, {"coordinates": [[39.2803, -6.8161], [39.223, -6.783]]})

    def test_estimate_when_the_company_fails(self):
        for answer in (URLError("down"), BytesIO(b"{}"), BytesIO(b"<html>")):
            with patch("tracking.routes.urlopen") as urlopen:
                if isinstance(answer, Exception):
                    urlopen.side_effect = answer
                else:
                    urlopen.return_value.__enter__.return_value = answer
                with self.assertRaises(NoRoute):
                    OpenRouteService().find(SHOP, HOME)
        with (
            patch("tracking.routes.urlopen", side_effect=URLError("down")),
            self.assertLogs("tracking.routes", "WARNING"),
        ):
            self.assertEqual(find_route(SHOP, HOME).points, [])

    def test_long_routes_are_thinned(self):
        points = [[index, 0] for index in range(5000)]
        self.assertLessEqual(len(thin(points)), MAX_POINTS + 1)
        self.assertEqual((thin(points)[0], thin(points)[-1]), (points[0], points[-1]))
        self.assertEqual(thin([]), [])
