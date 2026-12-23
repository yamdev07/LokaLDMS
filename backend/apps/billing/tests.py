"""Tests des calculs financiers (recette T03, exemple p.7 du cahier des charges)."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.catalog.models import Article, Category
from apps.clients.models import Client
from apps.reservations.models import Reservation, ReservationLine

from .financials import compute_amounts, reservation_financials
from .models import Payment


class FinancialsTests(APITestCase):
    def setUp(self):
        cat = Category.objects.create(name="Vaisselle")
        self.assiette = Article.objects.create(reference="ASS", name="Assiette", category=cat)
        self.table = Article.objects.create(
            reference="TBL", name="Table rectangulaire", category=cat
        )
        self.client_obj = Client.objects.create(name="Client", phone="0100000000")
        t0 = timezone.now() + timedelta(days=1)
        self.res = Reservation.objects.create(
            client=self.client_obj, status=Reservation.Status.CONFIRMED,
            start=t0, end=t0 + timedelta(days=2),
        )
        ReservationLine.objects.create(
            reservation=self.res, article=self.assiette, quantity=100, unit_price=70
        )
        ReservationLine.objects.create(
            reservation=self.res, article=self.table, quantity=20, unit_price=500
        )

    def test_compute_amounts_example_page7(self):
        self.assertEqual(self.res.total_location, 17000)
        amounts = compute_amounts(17000)
        self.assertEqual(amounts["deposit_amount"], 5100)
        self.assertEqual(amounts["balance_amount"], 11900)
        self.assertEqual(amounts["caution_amount"], 42500)
        self.assertEqual(amounts["pickup_total"], 54400)

    def test_financials_tracks_payments_and_caution_separately(self):
        Payment.objects.create(reservation=self.res, kind=Payment.Kind.DEPOSIT, amount=5100)
        Payment.objects.create(reservation=self.res, kind=Payment.Kind.CAUTION_IN, amount=42500)
        summary = reservation_financials(self.res)
        self.assertEqual(summary["deposit_paid"], 5100)
        self.assertEqual(summary["balance_due"], 11900)
        self.assertEqual(summary["caution"]["held"], 42500)
        # La caution n'entre pas dans le chiffre d'affaires encaissé.
        self.assertEqual(summary["revenue_collected"], 5100)

    def test_payment_reversal_reduces_net(self):
        p = Payment.objects.create(reservation=self.res, kind=Payment.Kind.DEPOSIT, amount=5100)
        Payment.objects.create(
            reservation=self.res, kind=Payment.Kind.DEPOSIT, amount=5100,
            is_reversal=True, reverses=p,
        )
        summary = reservation_financials(self.res)
        self.assertEqual(summary["deposit_paid"], 0)
