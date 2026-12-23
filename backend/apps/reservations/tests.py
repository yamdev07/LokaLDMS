"""Tests du moteur de disponibilité et des transitions (recette T01, T03)."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.catalog.models import Article, Category, Pack, PackComponent
from apps.clients.models import Client
from apps.inventory.models import Stock

from .availability import article_availability, check_availability, expand_line_needs
from .models import Reservation, ReservationLine
from .services import confirm_reservation


class AvailabilityTests(APITestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Vaisselle")
        self.assiette = Article.objects.create(
            reference="ASS", name="Assiette", category=self.cat, replacement_value=1500
        )
        Stock.objects.create(article=self.assiette, usable=100)
        self.client_obj = Client.objects.create(name="Client Test", phone="0100000000")

        self.t0 = timezone.now() + timedelta(days=2)
        self.t1 = self.t0 + timedelta(days=2)

    def _make_reservation(self, qty, status, start=None, end=None):
        res = Reservation.objects.create(
            client=self.client_obj,
            status=status,
            start=start or self.t0,
            end=end or self.t1,
        )
        ReservationLine.objects.create(
            reservation=res, article=self.assiette, quantity=qty, unit_price=70
        )
        return res

    def test_overlap_reduces_availability(self):
        """100 utilisables, réservation A de 60 → 40 disponibles sur le même créneau."""
        self._make_reservation(60, Reservation.Status.CONFIRMED)
        avail = article_availability(self.assiette, self.t0, self.t1)
        self.assertEqual(avail, 40)

        shortages = check_availability({self.assiette.id: 50}, self.t0, self.t1)
        self.assertEqual(len(shortages), 1)
        self.assertEqual(shortages[0]["available"], 40)

    def test_non_overlapping_window_is_free(self):
        self._make_reservation(60, Reservation.Status.CONFIRMED)
        later_start = self.t1 + timedelta(days=5)
        later_end = later_start + timedelta(days=1)
        self.assertEqual(
            article_availability(self.assiette, later_start, later_end), 100
        )

    def test_draft_does_not_commit_stock(self):
        """Un devis non accepté ne bloque pas le stock."""
        self._make_reservation(60, Reservation.Status.QUOTE)
        self.assertEqual(article_availability(self.assiette, self.t0, self.t1), 100)

    def test_confirm_blocks_when_insufficient(self):
        self._make_reservation(60, Reservation.Status.CONFIRMED)
        second = self._make_reservation(50, Reservation.Status.DRAFT)
        with self.assertRaises(ValidationError):
            confirm_reservation(second)
        second.refresh_from_db()
        self.assertEqual(second.status, Reservation.Status.DRAFT)

    def test_confirm_succeeds_within_stock(self):
        self._make_reservation(60, Reservation.Status.CONFIRMED)
        second = self._make_reservation(40, Reservation.Status.DRAFT)
        confirm_reservation(second)
        second.refresh_from_db()
        self.assertEqual(second.status, Reservation.Status.CONFIRMED)

    def test_pack_needs_all_components(self):
        """Pack 50 couverts + 2 dish, un seul dish : pack non confirmable."""
        dish = Article.objects.create(
            reference="DISH", name="Dish rond", category=self.cat, replacement_value=20000
        )
        Stock.objects.create(article=dish, usable=1)
        pack = Pack.objects.create(reference="P50", name="50 couverts + 2 dish", price_ttc=10000)
        PackComponent.objects.create(pack=pack, article=dish, quantity=2)

        needs = expand_line_needs([{"pack": pack.id, "quantity": 1}])
        self.assertEqual(needs[dish.id], 2)
        shortages = check_availability(needs, self.t0, self.t1)
        self.assertTrue(any(s["article"] == dish.id for s in shortages))

    def test_expired_option_frees_stock(self):
        res = self._make_reservation(60, Reservation.Status.OPTION)
        res.option_expires_at = timezone.now() - timedelta(hours=1)
        res.save()
        self.assertEqual(article_availability(self.assiette, self.t0, self.t1), 100)
