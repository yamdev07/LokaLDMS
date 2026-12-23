# LokaLDMS — Louange Divine Multiservices

Application de **réservation et de gestion de location de matériel événementiel** :
du devis au retour du matériel, en sécurisant disponibilités, paiements, cautions et inventaires.

> Référence fonctionnelle : `Cahier des charges LDMS` — Version 1.2.

## Architecture

| Couche | Technologie |
| --- | --- |
| Interface web | Vue 3 + TypeScript + Vite + Pinia (SPA responsive, FR / FCFA) |
| Serveur applicatif | Django 5 + Django REST Framework (API, règles métier, droits) |
| Base de données | PostgreSQL 16+ (ORM Django, transactions, contraintes, migrations) |
| Authentification | JWT (SimpleJWT) + permissions par rôle contrôlées au serveur |

```
LokaLDMS/
├── backend/          # API Django REST Framework
│   ├── config/       # projet Django (settings, urls, wsgi/asgi)
│   └── apps/
│       ├── accounts/     # utilisateurs, rôles, permissions, audit
│       ├── clients/      # fiches clients (particulier/association/entreprise)
│       ├── catalog/      # catégories, articles, tarifs, packs
│       ├── inventory/    # stock, mouvements, disponibilité, inventaires
│       ├── reservations/ # événements, réservations, lignes, options
│       ├── billing/      # devis, contrats, factures, paiements, cautions
│       └── logistics/    # missions, bons, retours, incidents
└── frontend/         # SPA Vue 3
```

## Rôles (Section 02 du cahier des charges)

`client` · `agent` (commercial) · `magasinier` · `livreur` · `caisse` (comptabilité) · `gerant` (administrateur)

Une personne peut cumuler plusieurs rôles. Chaque action sensible est journalisée
(auteur, date, entité, valeurs avant/après).

## Démarrage rapide (développement)

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
copy .env.example .env          # puis adapter les valeurs
python manage.py migrate
python manage.py seed_demo      # données de démonstration (catalogue, rôles)
python manage.py runserver
```

API disponible sur `http://127.0.0.1:8000/api/`.

> Par défaut (sans `.env`) le backend démarre sur **SQLite** pour faciliter le
> développement local. En production, renseigner `DATABASE_URL` vers **PostgreSQL**.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

SPA disponible sur `http://127.0.0.1:5173/`.

## Monnaie et montants

Tous les montants sont en **FCFA entiers**. Les prix du catalogue sont **TTC**.
Règles financières par défaut (paramétrables) : acompte **30 %**, caution **2,5 ×**
le total location, pénalité de retard **30 %** de la facture.

## Licence

Propriété de Louange Divine Multiservices. Tous droits réservés.
