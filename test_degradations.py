# Test LOCAL (lecture seule) de GET reservation-degradations/
# Utilise la base configurée dans settings.py (la PROD) mais n'écrit rien.
#
# Utilisation (depuis le dossier backend) :
#   venv\Scripts\python test_degradations.py              -> prend la dernière réservation qui a des dégradations
#   venv\Scripts\python test_degradations.py SEA251904    -> une référence précise
#   venv\Scripts\python test_degradations.py SEA251904 DZ -> avec country_code=DZ

import os
import sys
import json

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "crud.settings")
import django
django.setup()

from django.db import connection
from django.test import Client
from api.models import Reservation
from api.utils import generate_account_token

ref = sys.argv[1] if len(sys.argv) > 1 else None
country_code = sys.argv[2] if len(sys.argv) > 2 else ""

if ref is None:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT r.name FROM degradation d "
            "JOIN livraison l ON l.id = d.livraison "
            "JOIN reservation r ON r.id = l.reservation "
            "WHERE l.lv_type = 'restitution' AND r.client IS NOT NULL "
            "ORDER BY d.id DESC LIMIT 1"
        )
        ligne = cursor.fetchone()
    if not ligne:
        print("Aucune réservation avec des dégradations trouvée.")
        sys.exit(1)
    ref = ligne[0]

reservation = Reservation.objects.filter(name=ref).first()
if reservation is None or reservation.client_id is None:
    print(f"Réservation {ref} introuvable ou sans client.")
    sys.exit(1)

token = generate_account_token(reservation.client_id)
print(f"Réservation : {ref} (id {reservation.id}, client {reservation.client_id})\n")

reponse = Client().get(
    "/reservation-degradations/",
    {"ref": ref, "country_code": country_code},
    HTTP_AUTHORIZATION=f"Bearer {token}",
    HTTP_HOST="api.safarelamir.com",
)
print(f"HTTP {reponse.status_code}\n")
try:
    print(json.dumps(reponse.json(), indent=2, ensure_ascii=False))
except Exception:
    print(reponse.content.decode("utf-8", errors="replace")[:3000])
