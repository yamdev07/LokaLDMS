"""Données de démonstration : rôles, utilisateurs, catalogue, stock, client.

Les tarifs proviennent du cahier des charges. Les valeurs de remplacement et les
quantités sont des exemples à valider. Réservé au développement / à la formation.
"""
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.catalog.models import Article, Category, Pack, PackComponent, Tariff
from apps.clients.models import Client
from apps.inventory.models import Stock

# (référence, nom, tarif TTC, valeur remplacement*, unité, catégorie)
ARTICLES = [
    ("ASS", "Assiette", 70, 1500, "pièce", "Vaisselle"),
    ("CUI", "Cuillère", 40, 500, "pièce", "Vaisselle"),
    ("FOU", "Fourchette", 40, 500, "pièce", "Vaisselle"),
    ("COU", "Couteau de table", 40, 500, "pièce", "Vaisselle"),
    ("DIR", "Dish rectangulaire", 1300, 15000, "pièce", "Service"),
    ("DIC", "Dish carré", 3000, 30000, "pièce", "Service"),
    ("DIO", "Dish rond", 3500, 35000, "pièce", "Service"),
    ("GLA", "Glacière", 1000, 25000, "pièce", "Service"),
    ("MAR", "Marmite", 1000, 20000, "pièce", "Service"),
    ("TBR", "Table rectangulaire", 500, 30000, "pièce", "Mobilier"),
    ("TBO", "Table ronde", 2000, 40000, "pièce", "Mobilier"),
    ("TEN", "Tente / barnum", 0, 0, "pièce", "Tentes"),  # sur devis
]

# (référence, nom, prix, [(ref_article, qté)], actif)
PACKS = [
    ("PK1", "1 cuillère + 1 assiette", 100, [("CUI", 1), ("ASS", 1)], True),
    ("PK2", "1 fourchette + 1 assiette", 100, [("FOU", 1), ("ASS", 1)], True),
    ("PK3", "1 fourchette + 1 cuillère + 1 couteau", 100, [("FOU", 1), ("CUI", 1), ("COU", 1)], True),
    # Composition « 1 couvert » à préciser avant activation (cahier des charges).
    ("PK4", "1 couvert", 150, [("ASS", 1), ("FOU", 1), ("CUI", 1), ("COU", 1)], False),
    ("PK5", "50 couverts + 2 dish rectangulaires", 10000,
     [("ASS", 50), ("FOU", 50), ("CUI", 50), ("COU", 50), ("DIR", 2)], False),
]

# référence -> quantité utilisable de démonstration, seuil d'alerte
STOCK = {
    "ASS": (500, 50), "CUI": (500, 50), "FOU": (500, 50), "COU": (300, 30),
    "DIR": (10, 2), "DIC": (6, 2), "DIO": (6, 2), "GLA": (8, 2), "MAR": (12, 3),
    "TBR": (40, 5), "TBO": (20, 4), "TEN": (5, 1),
}

DEMO_USERS = [
    ("agent", "agent", Role.Code.AGENT),
    ("magasinier", "magasinier", Role.Code.MAGASINIER),
    ("livreur", "livreur", Role.Code.LIVREUR),
    ("caisse", "caisse", Role.Code.CAISSE),
]


class Command(BaseCommand):
    help = "Charge des données de démonstration (dev/formation)."

    @transaction.atomic
    def handle(self, *args, **options):
        self._roles()
        self._users()
        self._catalog()
        self._client()
        self.stdout.write(self.style.SUCCESS("Données de démonstration chargées."))
        self.stdout.write("Comptes dev : admin/admin1234 · agent/demo1234 · "
                          "magasinier/demo1234 · livreur/demo1234 · caisse/demo1234")

    def _roles(self):
        for code, label in Role.Code.choices:
            Role.objects.get_or_create(code=code, defaults={"label": label})

    def _users(self):
        gerant_role = Role.objects.get(code=Role.Code.GERANT)
        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={"is_staff": True, "is_superuser": True, "email": "admin@ldms.local"},
        )
        if created:
            admin.set_password("admin1234")
            admin.save()
        admin.roles.add(gerant_role)

        for username, _, role_code in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username, defaults={"is_staff": True}
            )
            if created:
                user.set_password("demo1234")
                user.save()
            user.roles.add(Role.objects.get(code=role_code))

    def _catalog(self):
        today = timezone.localdate()
        cats = {}
        for name in ["Vaisselle", "Service", "Mobilier", "Tentes"]:
            cats[name], _ = Category.objects.get_or_create(name=name)

        articles = {}
        for ref, name, price, repl, unit, cat in ARTICLES:
            article, _ = Article.objects.update_or_create(
                reference=ref,
                defaults={
                    "name": name, "category": cats[cat], "unit": unit,
                    "replacement_value": repl, "is_active": ref != "TEN" or True,
                },
            )
            articles[ref] = article
            if price > 0:
                Tariff.objects.get_or_create(
                    article=article, effective_date=today, defaults={"price_ttc": price}
                )
            qty, threshold = STOCK.get(ref, (0, 0))
            Stock.objects.update_or_create(
                article=article, defaults={"usable": qty, "low_threshold": threshold}
            )

        for ref, name, price, comps, active in PACKS:
            pack, _ = Pack.objects.update_or_create(
                reference=ref, defaults={"name": name, "price_ttc": price, "is_active": active}
            )
            pack.components.all().delete()
            for art_ref, q in comps:
                PackComponent.objects.create(pack=pack, article=articles[art_ref], quantity=q)

    def _client(self):
        client_user, created = User.objects.get_or_create(
            username="client", defaults={"email": "client@example.com"}
        )
        if created:
            client_user.set_password("demo1234")
            client_user.save()
        client_user.roles.add(Role.objects.get(code=Role.Code.CLIENT))
        Client.objects.get_or_create(
            name="Client Démonstration",
            defaults={"phone": "0700000000", "email": "client@example.com",
                      "type": Client.Type.PARTICULIER, "user": client_user},
        )
