"""Tests des permissions et de l'isolation client (recette T06)."""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from apps.billing.models import Payment
from apps.clients.models import Client
from apps.reservations.models import Reservation

from .models import Role, User


def make_user(username, *role_codes):
    user = User.objects.create_user(username=username, password="x")
    for code in role_codes:
        role, _ = Role.objects.get_or_create(code=code, defaults={"label": code})
        user.roles.add(role)
    return user


class PermissionTests(APITestCase):
    def setUp(self):
        self.agent = make_user("agent1", Role.Code.AGENT)
        self.magasinier = make_user("mag1", Role.Code.MAGASINIER)
        self.caisse = make_user("caisse1", Role.Code.CAISSE)

        self.user_a = make_user("clienta", Role.Code.CLIENT)
        self.user_b = make_user("clientb", Role.Code.CLIENT)
        self.client_a = Client.objects.create(name="A", phone="01", user=self.user_a)
        self.client_b = Client.objects.create(name="B", phone="02", user=self.user_b)

        t0 = timezone.now() + timedelta(days=1)
        self.res_a = Reservation.objects.create(
            client=self.client_a, status=Reservation.Status.CONFIRMED,
            start=t0, end=t0 + timedelta(days=2),
        )
        Payment.objects.create(reservation=self.res_a, kind=Payment.Kind.DEPOSIT, amount=1000)

    def test_client_sees_only_own_reservations(self):
        self.client.force_authenticate(self.user_a)
        r = self.client.get("/api/reservations/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 1)

        self.client.force_authenticate(self.user_b)
        r = self.client.get("/api/reservations/")
        self.assertEqual(r.data["count"], 0)

    def test_client_cannot_open_other_client_reservation(self):
        self.client.force_authenticate(self.user_b)
        r = self.client.get(f"/api/reservations/{self.res_a.id}/")
        self.assertEqual(r.status_code, 404)

    def test_magasinier_denied_financial_endpoints(self):
        self.client.force_authenticate(self.magasinier)
        self.assertEqual(self.client.get("/api/payments/").status_code, 403)
        self.assertEqual(
            self.client.get(f"/api/reservations/{self.res_a.id}/financials/").status_code, 403
        )

    def test_cashier_can_read_payments(self):
        self.client.force_authenticate(self.caisse)
        self.assertEqual(self.client.get("/api/payments/").status_code, 200)

    def test_magasinier_cannot_record_payment(self):
        self.client.force_authenticate(self.magasinier)
        r = self.client.post("/api/payments/", {
            "reservation": self.res_a.id, "kind": "deposit", "method": "cash", "amount": 500,
        })
        self.assertEqual(r.status_code, 403)

    def test_owner_client_reads_own_financials(self):
        self.client.force_authenticate(self.user_a)
        r = self.client.get(f"/api/reservations/{self.res_a.id}/financials/")
        self.assertEqual(r.status_code, 200)

    def test_only_gerant_manages_users(self):
        self.client.force_authenticate(self.agent)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)
        gerant = make_user("boss", Role.Code.GERANT)
        self.client.force_authenticate(gerant)
        self.assertEqual(self.client.get("/api/users/").status_code, 200)
