"""Tests sortie / retour et impact stock (recette T05)."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from apps.billing.models import ExtraCharge, Payment
from apps.catalog.models import Article, Category
from apps.clients.models import Client
from apps.inventory.models import Stock
from apps.reservations.models import Reservation, ReservationLine

from .models import DepartureLine, DepartureNote, ReturnLine, ReturnNote
from .services import validate_departure, validate_return


class DepartureReturnTests(APITestCase):
    def setUp(self):
        cat = Category.objects.create(name="Vaisselle")
        self.assiette = Article.objects.create(
            reference="ASS", name="Assiette", category=cat, replacement_value=1500
        )
        self.stock = Stock.objects.create(article=self.assiette, usable=100)
        self.client_obj = Client.objects.create(name="Client", phone="0100000000")
        t0 = timezone.now() + timedelta(days=1)
        self.res = Reservation.objects.create(
            client=self.client_obj, status=Reservation.Status.CONFIRMED,
            start=t0, end=t0 + timedelta(days=2),
        )
        ReservationLine.objects.create(
            reservation=self.res, article=self.assiette, quantity=100, unit_price=70
        )

    def _pay_balance(self):
        Payment.objects.create(reservation=self.res, kind=Payment.Kind.BALANCE, amount=7000)

    def test_departure_blocked_when_balance_unpaid(self):
        note = DepartureNote.objects.create(reservation=self.res)
        DepartureLine.objects.create(note=note, article=self.assiette, quantity=100)
        with self.assertRaises(ValidationError):
            validate_departure(note)

    def test_departure_moves_stock_out(self):
        self._pay_balance()
        note = DepartureNote.objects.create(reservation=self.res)
        DepartureLine.objects.create(note=note, article=self.assiette, quantity=100)
        validate_departure(note)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.usable, 0)
        self.assertEqual(self.stock.out, 100)
        self.res.refresh_from_db()
        self.assertEqual(self.res.logistics_status, Reservation.LogisticsStatus.OUT)

    def test_return_with_loss_and_damage(self):
        self._pay_balance()
        dep = DepartureNote.objects.create(reservation=self.res)
        DepartureLine.objects.create(note=dep, article=self.assiette, quantity=100)
        validate_departure(dep)

        ret = ReturnNote.objects.create(reservation=self.res)
        ReturnLine.objects.create(
            note=ret, article=self.assiette, quantity_expected=100,
            quantity_returned=98, quantity_damaged=1, quantity_lost=1,
        )
        validate_return(ret)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.usable, 98)
        self.assertEqual(self.stock.out, 0)
        self.assertEqual(self.stock.out_of_service, 1)
        self.assertEqual(self.stock.lost, 1)
        self.assertEqual(self.stock.total_owned, 100)

        charges = ExtraCharge.objects.filter(reservation=self.res)
        self.assertEqual(charges.count(), 2)
        self.assertEqual(sum(c.amount for c in charges), 3000)  # (1 + 1) × 1500

        self.res.refresh_from_db()
        self.assertEqual(self.res.logistics_status, Reservation.LogisticsStatus.DISPUTE)
