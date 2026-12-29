# Test de la route POST demande-assistance-post/ en PRODUCTION
# ATTENTION : crée une vraie demande d'assistance dans Odoo et envoie le mail.
#
# Utilisation :
#   python test_assistance_prod.py                      -> 2 images de test générées
#   python test_assistance_prod.py photo1.jpg photo2.jpg -> tes propres photos
#   python test_assistance_prod.py --json               -> sans photo (JSON)

import sys
import json
import zlib
import struct
import mimetypes
import requests

URL = "https://api.safarelamir.com/demande-assistance-post/"

CHAMPS = {
    "type_assistance": "panne",
    "symptome_id": "",          # ex. "1" (laisser vide si inconnu)
    "client_id": "",            # ex. "12"
    "reservation_id": "",       # ex. "345"
    "lien_gps": "https://maps.google.com/?q=36.75,3.05",
    "description": "TEST - demande créée par test_assistance_prod.py, à supprimer",
}


def png_test(r, g, b, taille=64):
    """Petite image PNG unie, générée sans librairie."""
    ligne = b"\x00" + bytes([r, g, b]) * taille
    brut = ligne * taille

    def bloc(type_, data):
        return struct.pack(">I", len(data)) + type_ + data + struct.pack(">I", zlib.crc32(type_ + data) & 0xffffffff)

    return (b"\x89PNG\r\n\x1a\n"
            + bloc(b"IHDR", struct.pack(">IIBBBBB", taille, taille, 8, 2, 0, 0, 0))
            + bloc(b"IDAT", zlib.compress(brut))
            + bloc(b"IEND", b""))


def main():
    champs = {k: v for k, v in CHAMPS.items() if v}
    args = sys.argv[1:]

    if args == ["--json"]:
        print("Envoi JSON sans photo...")
        rep = requests.post(URL, json=champs, timeout=60)
    else:
        if args:
            fichiers = []
            for chemin in args:
                mime = mimetypes.guess_type(chemin)[0] or "application/octet-stream"
                fichiers.append(("photos", (chemin.replace("\\", "/").split("/")[-1], open(chemin, "rb"), mime)))
        else:
            fichiers = [
                ("photos", ("test_rouge.png", png_test(220, 40, 40), "image/png")),
                ("photos", ("test_bleu.png", png_test(40, 80, 220), "image/png")),
            ]
        print(f"Envoi multipart avec {len(fichiers)} photo(s)...")
        rep = requests.post(URL, data=champs, files=fichiers, timeout=60)

    print("Statut HTTP :", rep.status_code)
    try:
        print(json.dumps(rep.json(), indent=2, ensure_ascii=False))
    except ValueError:
        print(rep.text[:2000])

    if rep.status_code == 413:
        print("\n413 = nginx refuse la taille : ajouter client_max_body_size 25M;")
    elif rep.status_code == 201:
        print("\nOK. Vérifie dans Odoo la demande et ses photos (quelques secondes après),")
        print("et sur le serveur : sudo journalctl -u gunicorn -f | grep ASSISTANCE")


if __name__ == "__main__":
    main()
