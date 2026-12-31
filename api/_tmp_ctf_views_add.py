

# =============================================================================
# Contestation des frais + photo des dégradations
# Le client est lu dans le token (Authorization: Bearer <token>, voir _client_du_token).
# Le backend crée la contestation mais ne change jamais statut / décision (Odoo seulement).
# =============================================================================

def _odoo_xmlrpc_connexion(debut):
    """Connexion XML-RPC à Odoo avec l'utilisateur API du site (même réglages que l'assistance).
    Renvoie (objet, uid, None) ou (None, None, message d'erreur)."""
    import xmlrpc.client
    import time
    if not settings.ODOO_API_KEY:
        return None, None, "ODOO_API_KEY absent de la configuration"
    try:
        url = settings.ODOO_URL.rstrip('/')
        base_transport = xmlrpc.client.SafeTransport if url.lower().startswith('https://') else xmlrpc.client.Transport

        class TransportTimeout(base_transport):
            def make_connection(self, host):
                conn = super().make_connection(host)
                restant = ASSISTANCE_ODOO_TIMEOUT - (time.monotonic() - debut)
                conn.timeout = max(5, restant)
                return conn

        common = xmlrpc.client.ServerProxy(url + '/xmlrpc/2/common', allow_none=True, transport=TransportTimeout())
        uid = common.authenticate(settings.ODOO_DB, settings.ODOO_API_LOGIN, settings.ODOO_API_KEY, {})
        if not uid:
            return None, None, "Connexion à Odoo refusée (login ou clé API)"
        objet = xmlrpc.client.ServerProxy(url + '/xmlrpc/2/object', allow_none=True, transport=TransportTimeout())
        return objet, uid, None
    except Exception as e:
        return None, None, f"Odoo injoignable : {type(e).__name__}: {e}"


def _odoo_ajouter_photos_contestation(contestation_id, photos):
    """Comme _odoo_ajouter_photos_assistance, pour contestation.frais (champ photo_ids
    = table contestation_frais_photo_rel). Renvoie (ids ir.attachment créés, erreurs)."""
    import time
    debut = time.monotonic()
    ajoutees, erreurs = [], []
    if not photos:
        return ajoutees, erreurs
    objet, uid, erreur = _odoo_xmlrpc_connexion(debut)
    if erreur:
        return ajoutees, [erreur + " : photos non enregistrées"]

    for photo in photos:
        nom = photo['name']
        if time.monotonic() - debut > ASSISTANCE_ODOO_TIMEOUT:
            erreurs.append(f"{nom} : non envoyée, délai de 5 min dépassé")
            continue
        try:
            att_id = objet.execute_kw(settings.ODOO_DB, uid, settings.ODOO_API_KEY, 'ir.attachment', 'create', [{
                'name': nom,
                'datas': photo['datas'],
                'res_model': 'contestation.frais',
                'res_id': contestation_id,
                'mimetype': photo['mimetype'],
            }])
            ajoutees.append(att_id)
        except Exception as e:
            erreurs.append(f"{nom} : {type(e).__name__}: {e}")

    if ajoutees:
        try:
            objet.execute_kw(settings.ODOO_DB, uid, settings.ODOO_API_KEY, 'contestation.frais', 'write',
                             [[contestation_id], {'photo_ids': [(4, a) for a in ajoutees]}])
        except Exception as e:
            erreurs.append(f"Photos créées mais non liées à la contestation : {type(e).__name__}: {e}")
    return ajoutees, erreurs


def _odoo_ajouter_photos_contestation_thread(contestation_id, reference, photos):
    """Lancé en arrière-plan : la route répond tout de suite, les photos partent ensuite (5 min max)."""
    try:
        ajoutees, erreurs = _odoo_ajouter_photos_contestation(contestation_id, photos)
        print(f"[CONTESTATION PHOTOS {reference}] {len(ajoutees)}/{len(photos)} photo(s) envoyée(s) à Odoo")
        for err in erreurs:
            print(f"[CONTESTATION PHOTOS {reference}] {err}")
    except Exception as e:
        print(f"[CONTESTATION PHOTOS {reference}] erreur : {type(e).__name__}: {e}")


def _mimetype_image_base64(donnees_b64):
    """Devine le type d'une image à partir de ses premiers octets (Odoo ne renvoie que le base64)."""
    try:
        debut = base64.b64decode(donnees_b64[:24])
    except Exception:
        return 'image/jpeg'
    if debut.startswith(b'\x89PNG'):
        return 'image/png'
    if debut.startswith(b'GIF8'):
        return 'image/gif'
    if debut.startswith(b'RIFF') and debut[8:12] == b'WEBP':
        return 'image/webp'
    return 'image/jpeg'


def _restitution_de_reservation(reservation_id):
    """La ligne livraison de type 'restitution' de la réservation (la plus récente si plusieurs)."""
    return Livraison.objects.filter(reservation_id=reservation_id, lv_type='restitution').order_by('-id').first()


@csrf_exempt
def contestation_frais_post(request):
    # POST contestation-frais-post/ (Authorization: Bearer <token>)
    # Champs : reservation_id (obligatoire), motif_id, description ; photos : multipart, champ « photos » (plusieurs)
    if request.method != 'POST':
        return JsonResponse({"created": False, "message": "Seules les requêtes POST sont autorisées."}, status=405)
    client_id, erreur = _client_du_token(request)
    if erreur:
        return erreur
    try:
        from django.db import IntegrityError, transaction as db_transaction

        if request.content_type and request.content_type.startswith('multipart/'):
            data = request.POST
        else:
            data = json.loads(request.body.decode('utf-8') or '{}')

        def texte(cle):
            valeur = data.get(cle)
            if valeur is None:
                return None
            valeur = str(valeur).strip()
            return valeur if valeur else None

        reservation_id = texte('reservation_id')
        motif_id = texte('motif_id')
        description = texte('description')

        if reservation_id is None:
            return JsonResponse({"created": False, "message": "Champs obligatoires manquants : reservation_id"}, status=400)

        # La réservation doit appartenir au client du token
        reservation = None
        if reservation_id.isdigit():
            reservation = Reservation.objects.filter(id=int(reservation_id), client_id=client_id).first()
        if reservation is None:
            return JsonResponse({"created": False, "message": f"Réservation introuvable pour ce client : {reservation_id}"}, status=404)

        # Motif (optionnel) : doit être actif
        motif = None
        if motif_id is not None:
            motif = ContestationMotif.objects.filter(id=int(motif_id), active=True).first() if motif_id.isdigit() else None
            if motif is None:
                return JsonResponse({"created": False, "message": f"motif_id invalide : {motif_id}"}, status=400)

        restitution = _restitution_de_reservation(reservation.id)

        # Création : référence CTF-NNNNN unique, statut 'demande_recue', dates en UTC
        maintenant = timezone.now()
        contestation = None
        reference = None
        for essai in range(200):
            reference = f"CTF-{random.randint(10000, 99999)}"
            if ContestationFrais.objects.filter(name=reference).exists():
                continue
            try:
                with db_transaction.atomic():
                    contestation = ContestationFrais.objects.create(
                        name=reference,
                        reservation=reservation,
                        restitution=restitution,
                        client_id=reservation.client_id,
                        motif=motif,
                        description=description,
                        date_creation=maintenant,
                        statut='demande_recue',
                        create_date=maintenant,
                        write_date=maintenant,
                    )
                break
            except IntegrityError:
                if ContestationFrais.objects.filter(name=reference).exists():
                    continue
                raise
        if contestation is None:
            return JsonResponse({"created": False, "message": "Impossible de générer une référence, réessayez."}, status=500)

        # Photos : vérifiées ici, envoyées à Odoo par XML-RPC en arrière-plan
        fichiers = request.FILES.getlist('photos') + request.FILES.getlist('photo')
        photos, photos_erreurs = _preparer_photos_assistance(fichiers)
        for err in photos_erreurs:
            print(f"[CONTESTATION PHOTOS {reference}] {err}")
        if photos:
            import threading
            threading.Thread(
                target=_odoo_ajouter_photos_contestation_thread,
                args=(contestation.id, reference, photos),
                daemon=True,
            ).start()

        return JsonResponse({"created": True, "message": "Contestation enregistrée", "reference": reference, "id": contestation.id,
                             "photos_recues": len(photos), "photos_erreurs": photos_erreurs}, status=201,
                            json_dumps_params={"ensure_ascii": False})

    except Exception as e:
        print(f"[CONTESTATION] erreur : {type(e).__name__}: {e}")
        return JsonResponse({"created": False, "message": str(e)}, status=400)


@csrf_exempt
def contestation_frais_get(request):
    # GET contestation-frais-get/ (Authorization: Bearer <token>)
    # - motifs actifs (pour le formulaire)
    # - contestations du client, avec la décision et son explication quand il y en a une
    if request.method != 'GET':
        return JsonResponse({"success": False, "message": "Seules les requêtes GET sont autorisées."}, status=405)
    client_id, erreur = _client_du_token(request)
    if erreur:
        return erreur
    try:
        motifs = []
        for m in ContestationMotif.objects.filter(active=True).order_by('sequence', 'id'):
            motifs.append({
                "id": m.id,
                "name": {
                    "fr": m.name,
                },
            })

        statuts = dict(ContestationFrais.STATUT_CHOICES)
        decisions = dict(ContestationFrais.DECISION_CHOICES)

        contestations = []
        liste = (
            ContestationFrais.objects
            .select_related('reservation', 'motif')
            .filter(reservation__client_id=client_id)
            .order_by('-date_creation', '-id')
        )
        for c in liste:
            date_creation = None
            if c.date_creation is not None:
                date_creation = timezone.localtime(c.date_creation).strftime("%d/%m/%Y %H:%M")

            motif = None
            if c.motif is not None:
                motif = {
                    "id": c.motif.id,
                    "name": {
                        "fr": c.motif.name,
                    },
                }

            decision = None
            if c.decision:
                date_decision = None
                if c.date_decision is not None:
                    date_decision = timezone.localtime(c.date_decision).strftime("%d/%m/%Y %H:%M")
                decision = {
                    "code": c.decision,
                    "name": {
                        "fr": decisions.get(c.decision, c.decision),
                    },
                    "explication": c.explication or "",
                    "date_decision": date_decision,
                }

            contestations.append({
                "id": c.id,
                "reference": c.name,
                "date_creation": date_creation,
                "reservation": {
                    "id": c.reservation_id,
                    "reference": c.reservation.name if c.reservation is not None else None,
                },
                "motif": motif,
                "description": c.description or "",
                "statut": {
                    "code": c.statut,
                    "name": {
                        "fr": statuts.get(c.statut, c.statut),
                    },
                },
                "decision": decision,
            })

        return JsonResponse({
            "success": True,
            "motifs": motifs,
            "contestations": contestations,
        }, status=200, json_dumps_params={"ensure_ascii": False})

    except Exception as e:
        print(f"[CONTESTATION GET] erreur : {type(e).__name__}: {e}")
        return JsonResponse({"success": False, "message": str(e)}, status=400)


@csrf_exempt
def degradation_photo_get(request):
    # GET degradation-photo/?degradation_id= (Authorization: Bearer <token>)
    # Photo d'une dégradation de restitution, lue dans Odoo par XML-RPC (degradation.read ['photo']).
    # Réponse : {"success": true, "photo": "data:image/...;base64,..."} ou "photo": null s'il n'y en a pas.
    if request.method != 'GET':
        return JsonResponse({"success": False, "message": "Seules les requêtes GET sont autorisées."}, status=405)
    client_id, erreur = _client_du_token(request)
    if erreur:
        return erreur
    try:
        import time
        from django.db import connection

        degradation_id = (request.GET.get('degradation_id') or '').strip()
        if not degradation_id.isdigit():
            return JsonResponse({"success": False, "message": f"degradation_id invalide : {degradation_id}"}, status=400)

        # La dégradation doit être sur une livraison d'une réservation du client (pas de modèle Django pour degradation)
        with connection.cursor() as cursor:
            cursor.execute("SELECT livraison FROM degradation WHERE id = %s", [int(degradation_id)])
            ligne = cursor.fetchone()
        livraison_id = ligne[0] if ligne else None
        if livraison_id is None or not Livraison.objects.filter(id=livraison_id, reservation__client_id=client_id).exists():
            return JsonResponse({"success": False, "message": "Dégradation introuvable pour ce client"}, status=404)

        objet, uid, erreur_odoo = _odoo_xmlrpc_connexion(time.monotonic())
        if erreur_odoo:
            print(f"[DEGRADATION PHOTO {degradation_id}] {erreur_odoo}")
            return JsonResponse({"success": False, "message": "Photo indisponible pour le moment"}, status=503)

        resultat = objet.execute_kw(settings.ODOO_DB, uid, settings.ODOO_API_KEY, 'degradation', 'read',
                                    [[int(degradation_id)]], {'fields': ['photo']})
        donnees = resultat[0].get('photo') if resultat else False
        photo = None
        if donnees:
            photo = f"data:{_mimetype_image_base64(donnees)};base64,{donnees}"

        return JsonResponse({"success": True, "degradation_id": int(degradation_id), "photo": photo}, status=200)

    except Exception as e:
        print(f"[DEGRADATION PHOTO] erreur : {type(e).__name__}: {e}")
        return JsonResponse({"success": False, "message": str(e)}, status=400)
