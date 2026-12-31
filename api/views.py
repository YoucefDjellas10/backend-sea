from django.shortcuts import render
from django.http import HttpResponse, Http404
from .models import *
from .utils import generate_pickup_token
from .serializers import *
from rest_framework.response import Response
from rest_framework import viewsets, permissions
from .services import *
from django.http import JsonResponse
import stripe
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
import json
from django.views.decorators.http import require_http_methods
from django.utils.dateparse import parse_datetime
from django.test import RequestFactory
import json
from decimal import Decimal
from rest_framework.decorators import api_view
from rest_framework import status
stripe.api_key = settings.STRIPE_SECRET_KEY
endpoint_secret = settings.STRIPE_WEBHOOK_SECRET
from django.utils import timezone
import time
import time as time_module
from datetime import timezone as dt_timezone
import locale
from django.forms.models import model_to_dict
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from rest_framework import status
import base64, mimetypes, os
from django.shortcuts import get_object_or_404
import logging
from django.template.loader import render_to_string
from weasyprint import HTML, CSS
from utils.client_info import ClientInfoExtractor
from django.http import HttpResponseForbidden
from django.core.signing import BadSignature, SignatureExpired
from .utils import verify_pickup_token
from .utils import verify_account_token, ACCOUNT_TOKEN_MAX_AGE_DAYS
from django.core.serializers.json import DjangoJSONEncoder
import traceback
from django.db import transaction
from django.views.decorators.cache import cache_page


logger = logging.getLogger(__name__)


def refund_mail_view(request):
    try:
        reservation_id = request.GET.get("reservation_id")

        reservation = Reservation.objects.get(id=reservation_id)
        sujet = f"Confirmation de remboursement de votre réservation {reservation.name}"
        expediteur = settings.DEFAULT_FROM_EMAIL
        html_message = render_to_string('email/refund_email.html', {
            'reference':reservation.name,
            'client':reservation.client.name,
            'url':f"{settings.API_BASE_URL}/cancel-receipt-download/?reservation_id={reservation.id}"
        })
        send_mail(
            sujet,
            strip_tags(html_message),  
            expediteur,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )
        return JsonResponse({"message": "mail de relance envoyé."}, status=200)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def parrainage_email(request):
    try:
        reservation_id = request.GET.get("reservation_id")
        reservation = Reservation.objects.filter(id=reservation_id).first()

        if reservation:

            sujet = "Mise a jour parrainage"
            expediteur = settings.DEFAULT_FROM_EMAIL
            html_message = render_to_string('email/update_parrainnage_email.html', {
                'client_name':reservation.client.name,
                'parrain':reservation.parrain.name,
                'solde':reservation.feuil_red,
                'link':reservation.zone.avis_google           
            })
            send_mail(
                sujet,
                strip_tags(html_message),  
                expediteur,
                [reservation.parrain.email],
                html_message=html_message,
                fail_silently=False,
            )

            return JsonResponse({"message": "mail de parrainage envoyé."}, status=200)
        else:
            return JsonResponse({"message": "Reservation non trouver."}, status=400)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


def avis_tripadvisor_mail_view(request):
    try:
        reservation_id = request.GET.get("reservation_id")
        if not reservation_id:
            return JsonResponse(
                {"error": "reservation_id manquant dans la requête"},
                status=400
            )

        try:
            reservation = Reservation.objects.get(id=int(reservation_id))
        except (Reservation.DoesNotExist, ValueError):
            return JsonResponse(
                {"error": f"Aucune réservation trouvée pour id={reservation_id}"},
                status=404
            )
        
        sujet = "Demande avis Tripadvisor"
        expediteur = settings.DEFAULT_FROM_EMAIL
        html_message = render_to_string('email/demande_avis_tripadvisor_email.html', {
            'client_name':reservation.client.name,            
        })
        send_mail(
            sujet,
            strip_tags(html_message),  
            expediteur,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )
        reservation.avis_tripadvisor = "oui"
        reservation.save()
        notif_avis(reservation, html_message)
        return JsonResponse({"message": "mail de demande d'avis google envoyé."}, status=200)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def avis_trustpilot_mail_view(request):
    try:
        reservation_id = request.GET.get("reservation_id")
        if not reservation_id:
            return JsonResponse(
                {"error": "reservation_id manquant dans la requête"},
                status=400
            )

        try:
            reservation = Reservation.objects.get(id=int(reservation_id))
        except (Reservation.DoesNotExist, ValueError):
            return JsonResponse(
                {"error": f"Aucune réservation trouvée pour id={reservation_id}"},
                status=404
            )
        
        sujet = "Demande avis Trustpilot"
        expediteur = settings.DEFAULT_FROM_EMAIL
        html_message = render_to_string('email/demande_avis_trustpilote_email.html', {
            'client_name':reservation.client.name,            
        })
        send_mail(
            sujet,
            strip_tags(html_message),  
            expediteur,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )
        reservation.avis_tustpilot = "oui"
        reservation.save()
        notif_avis(reservation, html_message)
        return JsonResponse({"message": "mail de demande d'avis google envoyé."}, status=200)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def avis_google_mail_view(request):
    try:
        reservation_id = request.GET.get("reservation_id")
        if not reservation_id:
            return JsonResponse(
                {"error": "reservation_id manquant dans la requête"},
                status=400
            )

        try:
            reservation = Reservation.objects.get(id=int(reservation_id))
        except (Reservation.DoesNotExist, ValueError):
            return JsonResponse(
                {"error": f"Aucune réservation trouvée pour id={reservation_id}"},
                status=404
            )
        
        sujet = "Demande avis google"
        expediteur = settings.DEFAULT_FROM_EMAIL
        html_message = render_to_string('email/demande_avis_google_email.html', {
            'client_name':reservation.client.name,
            'lien':reservation.zone.avis_google
            
        })
        send_mail(
            sujet,
            strip_tags(html_message),  
            expediteur,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )
        reservation.avis_google = "oui"
        reservation.save()
        notif_avis(reservation, html_message)
        return JsonResponse({"message": "mail de demande d'avis google envoyé."}, status=200)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def checklist_mail_view(request):
    try:
        reservation_id = request.GET.get("reservation_id")
        if not reservation_id:
            return JsonResponse(
                {"error": "reservation_id manquant dans la requête"},
                status=400
            )

        try:
            reservation = Reservation.objects.get(id=int(reservation_id))
        except (Reservation.DoesNotExist, ValueError):
            return JsonResponse(
                {"error": f"Aucune réservation trouvée pour id={reservation_id}"},
                status=404
            )

        date_heure_depart = reservation.date_heure_debut
        date_heure_retour = reservation.date_heure_fin

        date_debut = date_heure_depart.strftime("%d %B %Y") 
        heure_debut = date_heure_depart.strftime("%H:%M")  

        date_fin = date_heure_retour.strftime("%d %B %Y")
        heure_fin = date_heure_retour.strftime("%H:%M")

        fake_request = RequestFactory().post(
            '/caution-link/',
            data=json.dumps({
                "ref": reservation.name,
                "montant_caution": reservation.opt_protection_caution,
            }),
            content_type='application/json'
        )
        response = create_caution_payment_link_permanent(fake_request)
        response_data = json.loads(response.content)
        url = response_data.get("payment_url")
 
        sujet = f"Checklist finale SAFAR EL AMIR - Bonjour { reservation.client.name } : Votre checklist finale — Bientôt là​ !"
        expediteur = settings.DEFAULT_FROM_EMAIL
        html_message = render_to_string('email/coming_soon_email.html', {
            'client_code':reservation.client.code_prime,
            'client_name':reservation.client.name,
            "id":reservation.id,
            "referance":reservation.name,
            "mobile_one":reservation.lieu_depart.mobile,
            "adresse_one":reservation.lieu_depart.address,
            "adresse_two":reservation.lieu_retour.address,
            "mobile_two":reservation.lieu_retour.mobile,
            'client': reservation.client.nom,
            'client_prenom':reservation.client.prenom,
            'duree':reservation.duree_dereservation,
            'model_name':reservation.model_name,
            'reste_paye':round(reservation.reste_payer, 2),
            'caution':reservation.opt_protection_caution,
            "date_depart_char" : reservation.date_depart_char,
            "date_retour_char" : reservation.date_retour_char,
            "heure_depart_char" : reservation.heure_depart_char,
            "heure_retour_char" : reservation.heure_retour_char,
            'date_depart':date_debut,
            'heure_depart':heure_debut,
            'date_retoure':date_fin,
            'haure_retour':heure_fin,
            'lieu_depart':reservation.lieu_depart.name,
            'lieu_depart_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
            'lieu_retour':reservation.lieu_retour.name,
            'lieu_retour_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
            'url': url,
            'base_url': settings.API_BASE_URL
        })
        send_mail_historique(reservation.id, "checklist_finale", 
            sujet,
            strip_tags(html_message),  
            expediteur,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )
        reservation.check_list = "oui"
        reservation.save()
        notif_caution_a_deposer(reservation, html_message)
        return JsonResponse({"message": "mail de relance envoyé.",  "url": url}, status=200)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def relance_mail_view(request):
    try:
        reservation_id = request.GET.get("reservation_id")

        reservation = Reservation.objects.get(id=reservation_id)
        sujet = f"Besoin d'aide pour finaliser votre réservation ?"
        expediteur = settings.DEFAULT_FROM_EMAIL
        html_message = render_to_string('email/mail_relance_email.html', {
            'client_code':reservation.client.code_prime,
            'client_name':reservation.client.name,
        })
        send_mail(
            sujet,
            strip_tags(html_message),  
            expediteur,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )
        return JsonResponse({"message": "mail de relance envoyé."}, status=200)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
    
@csrf_exempt
@require_http_methods(["POST"])
def creer_reservation(request):
    try:
        data = json.loads(request.body)
        ref = data.get("ref")
        lieu_depart = data.get("lieu_depart")
        lieu_retour = data.get("lieu_retour")
        date_depart = data.get("date_depart")
        date_retour = data.get("date_retour")
        modele = data.get("modele")
        opt_nd_driver = data.get("opt_nd_driver")
        opt_nd_driver_prix = data.get("opt_nd_driver_prix")
        opt_carburant = data.get("opt_carburant")
        opt_carburant_prix = data.get("opt_carburant_prix")
        opt_sb_a = data.get("opt_sb_a")
        opt_sb_a_prix = data.get("opt_sb_a_prix")
        nom = data.get("nom")
        prenom = data.get("prenom")
        nd_nom = data.get("nd_nom")
        nd_prenom = data.get("nd_prenom")
        nd_date_permis = data.get("nd_date_permis")
        num_vol = data.get("num_vol")
        note_depart = data.get("note_depart")
        note_retour = data.get("note_retour")
        status = data.get("status")
        total = data.get("total")
        date_reservation = data.get("date_reservation")
        confirmation_date = data.get("confirmation_date")
        cancel_date = data.get("cancel_date")
        date_valid_depart = data.get("date_valid_depart")
        date_valid_retour = data.get("date_valid_retour")
        km_depart = data.get("km_depart")
        km_retour = data.get("km_retour")
        dep_note = data.get("dep_note")
        ret_note = data.get("ret_note")
        caution = data.get("caution")

        def parse_date(date_str):
            if not date_str:
                return None
            try:
                return datetime.strptime(date_str, "%d/%m/%Y %H:%M")
            except:
                return None
            
        def parse_only_date(date_str):
            if not date_str:
                return None
            try:
                dt = datetime.strptime(date_str, "%d/%m/%Y")
                return dt.strftime("%Y-%m-%d")
            except Exception as e:
                print("Erreur parse_only_date:", e)
                return None

        lieu_depart_obj = Lieux.objects.filter(id=lieu_depart).first()
        if lieu_depart and lieu_retour:
            depart = Lieux.objects.filter(id=lieu_depart).first()
            retour = Lieux.objects.filter(id=lieu_retour).first()
            zone = Zone.objects.filter(id=depart.zone.id).first()
            depart_retour_string = f"{depart.name} → {retour.name}"
            if depart.zone != retour.zone:
                return JsonResponse({"error": "zone invalides."}, status=400) 
            
        fmt = "%d/%m/%Y %H:%M"

        dt_depart = datetime.strptime(date_depart, fmt)
        dt_retour = datetime.strptime(date_retour, fmt)
        date_depart_date = dt_depart.strftime("%d/%m/%Y")
        heure_depart = dt_depart.strftime("%H:%M")
        date_retour_date = dt_retour.strftime("%d/%m/%Y")
        heure_retour = dt_retour.strftime("%H:%M")
        du_au = f"{date_depart_date} {heure_depart} → {date_retour_date} {heure_retour}"
        nb_jr = (dt_retour.date() - dt_depart.date()).days
        duree = f"{nb_jr} jours"

        status_str = str(status) if status is not None else None
        status_char = None

        # Parser les autres dates
        dt_date_reservation = parse_date(date_reservation)
        dt_confirmation_date = parse_date(confirmation_date)
        dt_cancel_date = parse_date(cancel_date)
        dt_date_valid_depart = parse_date(date_valid_depart)
        dt_date_valid_retour = parse_date(date_valid_retour)
        dt_nd_date_permis = parse_only_date(nd_date_permis)

        nom = re.sub(r'\s+', ' ', nom.strip()).upper()
        prenom = re.sub(r'\s+', ' ', prenom.strip()).upper()
        client = None
        client=ListeClient.objects.filter(nom=nom, prenom=prenom).first()
        if not client:
            client=ListeClient.objects.filter(nom=prenom, prenom=nom).first()
            if not client: 
                return JsonResponse({"error": "pas de client"}, status=400)
        
        nd_client = None            
        if nd_nom and nd_prenom :
            nd_nom = re.sub(r'\s+', ' ', nd_nom.strip()).upper()
            nd_prenom = re.sub(r'\s+', ' ', nd_prenom.strip()).upper()
            nd_client=ListeClient.objects.filter(nom=nd_nom, prenom=nd_prenom).first()
            if not nd_client:
                nd_client=ListeClient.objects.filter(nom=nd_prenom, prenom=nd_nom).first()
                if not nd_client: 
                    nd_client = ListeClient.objects.create(
                        nom = nd_nom,
                        prenom = nd_prenom,
                        notif_reservation_paiement = True,
                        notif_rappels = True,
                        notif_offres = False,
                        langue_app = 'fr',
                    )
                    if not nd_client:
                        return JsonResponse({"error": "pas de nd client"}, status=400)
                
        searched_model = Modele.objects.filter(name=modele).first()

        model_name = None
        vehicule = None
        klm_a_illimite = None
        protection = None

        if not searched_model : 
            model_name = modele
            klm_a_illimite = Options.objects.filter(option_code__icontains="KLM_ILLIMITED", zone= lieu_depart_obj.zone).first()
                
            protection = Options.objects.filter(option_code__icontains="STANDART", zone= lieu_depart_obj.zone).first()

        else : 
            vehicules = Vehicule.objects.filter(modele=searched_model,zone=zone)
            for vehicule_ in vehicules:
                if status_str == "1":
                    nouvelle_depart = dt_depart  
                    nouvelle_retour = dt_retour  
                    
                    reservations_confirmees = Reservation.objects.filter(
                        vehicule=vehicule_,
                        status="confirmee"
                    )
                    
                    vehicule_dispo = True
                    for res in reservations_confirmees:
                        res_depart_str = f"{res.date_depart_char} {res.heure_depart_char}"
                        res_retour_str = f"{res.date_retour_char} {res.heure_retour_char}"
                        
                        res_depart = datetime.strptime(res_depart_str, "%d/%m/%Y %H:%M")
                        res_retour = datetime.strptime(res_retour_str, "%d/%m/%Y %H:%M")
                        
                        if res_depart < nouvelle_retour and res_retour > nouvelle_depart:
                            vehicule_dispo = False
                            break
                    
                    if vehicule_dispo:
                        vehicule = vehicule_
                        break
                else: 
                    vehicule = vehicule_
                    break
            if not vehicule and vehicules.exists():
                vehicule = vehicules.first()

            if not vehicule:
                return JsonResponse({"error": "Aucun véhicule disponible"}, status=400)
      
            klm_a_illimite = Options.objects.filter(option_code__icontains="KLM_ILLIMITED",categorie=searched_model.categorie, zone= lieu_depart_obj.zone).first()
                
            protection = Options.objects.filter(option_code__icontains="STANDART",categorie=searched_model.categorie, zone= lieu_depart_obj.zone).first()

        carburant = None
        sb_a = None
        nd_driver_opt = None
        if opt_carburant == "yes":
            carburant = Options.objects.filter(option_code="P_CARBURANT", zone= lieu_depart_obj.zone).first()

        
        if opt_sb_a == "yes":
            sb_a = Options.objects.filter(option_code="S_BEBE_5", zone= lieu_depart_obj.zone).first()

        
        if opt_nd_driver == "yes":
            nd_driver_opt = Options.objects.filter(option_code="ND_DRIVER", zone= lieu_depart_obj.zone).first()

        if status_str  == "1":
             status_char = "confirmee"
        elif status_str  == "2":
            status_char = "rejete"
        elif status_str  == "3":
            status_char = "annule"

        etat_reser = "reserve"

        
        now = datetime.now()
        if now > dt_depart :
            etat_reser = "loue"

        reservation = Reservation.objects.create(
            note_lv_d=note_depart,
            note_lv_r=note_retour,
            create_date=dt_date_reservation,
            status=status_char,
            etat_reservation=etat_reser,
            date_heure_debut = dt_depart,
            date_heure_fin = dt_retour,
            date_depart_char = date_depart_date,
            date_retour_char = date_retour_date,
            heure_depart_char = heure_depart,
            heure_retour_char = heure_retour,
            du_au = du_au,
            nbr_jour_reservation = nb_jr,
            duree_dereservation = duree,
            lieu_depart = depart,
            zone = depart.zone,
            address_fr = depart.address,
            address_en = depart.address_en,
            address_ar = depart.address_ar,
            lieu_retour = retour,
            depart_retour = depart_retour_string,
            vehicule = vehicule if vehicule else None,
            modele = vehicule.modele if vehicule else None,
            categorie = vehicule.categorie if vehicule else None,
            carburant = vehicule.carburant if vehicule else None,
            matricule = vehicule.matricule if vehicule else None,
            numero = vehicule.numero if vehicule else None,
            model_name = vehicule.model_name if vehicule else model_name,
            marketing_text_fr = vehicule.marketing_text_fr if vehicule else None,
            photo_link_nd = vehicule.photo_link_nd if vehicule else None,
            photo_link = vehicule.photo_link if vehicule else None,
            nombre_deplace = vehicule.nombre_deplace if vehicule else None,
            nombre_de_porte = vehicule.nombre_de_porte if vehicule else None,
            nombre_de_bagage = vehicule.nombre_de_bagage if vehicule else None,
            boite_vitesse = vehicule.boite_vitesse if vehicule else None,
            age_min = vehicule.age_min if vehicule else None,
            client = client,
            client_create_date = client.create_date if client.create_date is not None else None,
            nom = client.nom,
            prenom = client.prenom,
            email = client.email,
            date_de_naissance = client.date_de_naissance,
            mobile = client.mobile,
            telephone = client.telephone,
            risque = client.risque,
            note = client.note,
            categorie_client = client.categorie_client,
            code_prime = client.code_prime,
            solde = client.solde,
            nom_nd_condicteur = nd_nom if nd_nom else None,
            prenom_nd_condicteur = nd_prenom if nd_prenom else None,
            date_de_permis=dt_nd_date_permis,
            opt_klm = klm_a_illimite if klm_a_illimite else None,
            opt_klm_name = klm_a_illimite.name if klm_a_illimite else None,
            opt_klm_total = 0,
            opt_protection = protection if protection else None,
            opt_protection_name = protection.name if protection else None,
            opt_protection_caution= caution,
            opt_protection_price=0,
            opt_protection_total=0,
            opt_nd_driver=nd_driver_opt if nd_driver_opt else None,
            opt_nd_driver_name=nd_driver_opt.name if nd_driver_opt else None,
            opt_nd_driver_total=opt_nd_driver_prix if opt_nd_driver_prix else 0,
            opt_plein_carburant=carburant if carburant else None,
            opt_plein_carburant_name=carburant.name if carburant else None,
            opt_plein_carburant_prix= opt_carburant_prix if carburant else 0,
            opt_plein_carburant_total=opt_carburant_prix if carburant else 0,
            opt_siege_a = sb_a if sb_a else None,
            opt_siege_a_name=sb_a.name if sb_a else None,
            opt_siege_a_prix=opt_sb_a_prix if sb_a else None,
            opt_siege_a_total=opt_sb_a_prix if sb_a else None,
            num_vol=num_vol,
            total_reduit = total,
            total_reduit_euro = total,       
            confirmation_date=dt_confirmation_date,
            cancelation_date=dt_cancel_date,
            reste_payer = total,
            total_revenue = 0,
            montant_paye = 0,
            nd_client = nd_client if nd_client else None
        )  
        reservation.save()

        reservation.name = ref
        reservation.save()

        taux = TauxChange.objects.get(id=2)
        taux_change = taux.montant

        if now > dt_depart:

            payment = Payment.objects.create(
                reservation=reservation,
                vehicule=reservation.vehicule,  
                modele=reservation.modele,  
                zone=reservation.lieu_depart.zone,  
                total_reduit_euro=total,
                montant=total,
                montant_dzd=0,
                montant_eur_dzd=float(total) * float(taux_change),
                montant_dzd_eur=0,  
                note="Paiement effectué via Stripe",  
                total_reduit_dinar=float(total) * float(taux_change),
                ecart_eur=0,
                ecart_da=0,
                mode_paiement="carte", 
                total_encaisse=total,  
            )
            payment.save()
            reservation.reste_payer = 0
            reservation.montant_paye = total
            reservation.total_revenue = total
            reservation.save()
        
        else:
            payment = Payment.objects.create(
                create_date=datetime.now(),
                reservation=reservation,
                vehicule=reservation.vehicule,  
                modele=reservation.modele,  
                zone=reservation.lieu_depart.zone,  
                total_reduit_euro=total,
                montant=5,
                montant_dzd=0,
                montant_eur_dzd=float(5) * float(taux_change),
                montant_dzd_eur=0,  
                note="Paiement effectué via Stripe",  
                total_reduit_dinar=float(total) * float(taux_change),
                ecart_eur=0,
                ecart_da=0,
                mode_paiement="carte", 
                total_encaisse=5,  
            )
            payment.save()
            reservation.reste_payer = float(total) - float(5)
            reservation.montant_paye = 5
            reservation.total_revenue = 5
            reservation.save()


        if reservation.status == "confirmee":

            livraison = Livraison.objects.create(
                date_de_livraison = dt_date_valid_depart,
                kilomtrage = km_depart,
                lv_note = dep_note,
                reservation = reservation,
                name = reservation.name,
                opt_protection_caution = reservation.opt_protection.caution,
                opt_protection = reservation.opt_protection.name,
                opt_carburant = reservation.opt_plein_carburant,
                opt_carburant_check = True if reservation.opt_plein_carburant else False,
                opt_klm = reservation.opt_klm,
                opt_klm_check = True if reservation.opt_klm else False,
                opt_nd_driver = reservation.opt_nd_driver ,
                opt_nd_driver_check = True if reservation.opt_nd_driver else False,
                opt_sb_a = reservation.opt_siege_a,
                opt_sb_a_check = True if reservation.opt_siege_a else False,
                opt_sb_b = reservation.opt_siege_b,
                opt_sb_b_check = True if reservation.opt_siege_b else False,
                opt_sb_c = reservation.opt_siege_c,
                opt_sb_c_check = True if reservation.opt_siege_c else False,
                status = reservation.status,
                date_heure_debut = reservation.date_heure_debut,
                date_heure_fin = reservation.date_heure_fin,
                date_de_reservation = reservation.create_date,
                nbr_jour_reservation = reservation.nbr_jour_reservation,
                duree_dereservation = reservation.duree_dereservation,
                lieu_depart = reservation.lieu_depart,
                zone = reservation.zone,
                lieu_retour = reservation.lieu_retour,
                lieu_retour_zone = reservation.lieu_retour.zone,
                vehicule = reservation.vehicule,
                modele = reservation.modele,
                carburant = reservation.carburant,
                client = reservation.client,
                nom = reservation.nom,
                prenom = reservation.prenom,
                email = reservation.email,
                mobile = reservation.mobile,
                total_reduit_euro = reservation.reste_payer,
                total_payer = reservation.reste_payer,
                stage = 'reserve',
                lv_type = "livraison",
                action_lieu=reservation.lieu_depart.name,
                action_date=reservation.date_heure_debut,

            ) 
            livraison.save()
            

            restitution = Livraison.objects.create(
                date_de_livraison=dt_date_valid_retour,
                kilomtrage=km_retour,
                lv_note=ret_note,
                reservation = reservation,
                name = reservation.name,
                opt_protection_caution = reservation.opt_protection.caution,
                status = reservation.status,
                date_heure_debut = reservation.date_heure_debut,
                date_heure_fin = reservation.date_heure_fin,
                date_de_reservation = reservation.create_date,
                nbr_jour_reservation = reservation.nbr_jour_reservation,
                duree_dereservation = reservation.duree_dereservation,
                lieu_depart = reservation.lieu_depart,
                zone = reservation.zone,
                lieu_retour = reservation.lieu_retour,
                lieu_retour_zone = reservation.lieu_retour.zone,
                vehicule = reservation.vehicule,
                modele = reservation.modele,
                carburant = reservation.carburant,
                client = reservation.client,
                nom = reservation.nom,
                prenom = reservation.prenom,
                email = reservation.email,
                mobile = reservation.mobile,
                total_reduit_euro = reservation.reste_payer,
                total_payer = reservation.reste_payer,
                stage = 'reserve',
                lv_type = "restitution",
                action_lieu=reservation.lieu_retour.name,
                action_date=reservation.date_heure_fin,
            ) 
            restitution.save()
            if not livraison : 
                return JsonResponse({"error": "Livraison non creer"}, status=400) 
            if not restitution : 
                return JsonResponse({"error": "restitution non creer"}, status=400)
                
        if not payment : 
            return JsonResponse({"error": "payment non creer"}, status=400)
    
        return JsonResponse({"finish":True,"message": "record creer avec succé", "reservation_name":reservation.name}, status=200)       
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
    
def ajuster_les_duree(request):
    try:
        reservations = Reservation.objects.all()

        for reservation in reservations:
            try:
                date_depart_obj = datetime.strptime(reservation.date_depart_char, "%d/%m/%Y").date()
                date_retour_obj = datetime.strptime(reservation.date_retour_char, "%d/%m/%Y").date()
            except:
                date_depart_obj = datetime.strptime(reservation.date_depart_char, "%Y-%m-%d").date()
                date_retour_obj = datetime.strptime(reservation.date_retour_char, "%Y-%m-%d").date()
            total_days = (date_retour_obj - date_depart_obj).days
            duree = f"{total_days} jours"

            reservation.nbr_jour_reservation = total_days
            reservation.duree_dereservation = duree
            reservation.save()

            print("reservation : ",reservation.name,"depart retour : ",reservation.du_au,"total days : ",duree)
        return JsonResponse({"message": "fin"}, status=200)
    
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


def cancel__button_view(request):
    try:
        reservation_id = request.GET.get("reservation_id")
        motif_id = request.GET.get("motif")

        reservation = Reservation.objects.get(id=reservation_id)
        ref = reservation.name

        fake_body = json.dumps({
            "ref": ref,
            "reason": motif_id,
            "did_by": request.GET.get("did_by"),
            "source_historique": "backoffice"
        }).encode("utf-8")

        fake_request = RequestFactory().put(
            "/cancel-do/",
            data=fake_body,
            content_type="application/json"
        )
        response = cancel_do_view(fake_request)
        response_data = json.loads(response.content)
        
        return JsonResponse(response_data, status=response.status_code)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def ajouter_ecart(request):
    try:
        reservation_id = request.GET.get("reservation_id")
        montant = request.GET.get("montant")

        reservation = Reservation.objects.get(id=reservation_id)
        
        old_total = reservation.total_reduit_euro if reservation.total_reduit_euro else 0
        old_reste = reservation.reste_payer if reservation.reste_payer else 0

        reservation.total_reduit_euro = float(old_total) + float(montant)
        reservation.reste_payer = float(old_reste) + float(montant) if (float(old_reste) + float(montant))>0 else 0

        livs = Livraison.objects.filter(name=reservation.name)

        for liv in livs:
            reste_payer_liv = liv.total_reduit_euro if liv.total_reduit_euro else 0
            total_payer_liv = liv.total_payer if liv.total_payer else 0

            liv.total_reduit_euro = float(reste_payer_liv) + float(montant) if (float(reste_payer_liv) + float(montant)) > 0 else 0
            liv.total_payer = float(total_payer_liv) + float(montant) if (float(total_payer_liv) + float(montant)) > 0 else 0
            liv.save()

        reservation.save()

        return HttpResponse({"status":"operation"}, status=200)    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


def poncarte_download_(request):
    livraison_id = request.GET.get("livraison_id")
    
    if not livraison_id:
        return HttpResponse("Livraison non disponible", status=404)
    
    livraison = get_object_or_404(Livraison, id=livraison_id)
    
    # Chemin correct de l'image (notez l'espace dans le nom)
    image_path = os.path.join(settings.BASE_DIR, 'api', 'static', 'images', 'nom (1).jpg')
    
    try:
        # Lire l'image et la convertir en base64
        with open(image_path, 'rb') as img_file:
            image_base64 = base64.b64encode(img_file.read()).decode('utf-8')
        
        context = {
            "Nom": livraison.nom,
            "Prenom": livraison.prenom,
            "background_image": f"data:image/jpeg;base64,{image_base64}",
        }
    except FileNotFoundError:
        # Si l'image n'est pas trouvée, continuer sans fond
        context = {
            "Nom": livraison.nom,
            "Prenom": livraison.prenom,
            "background_image": "",
        }
    
    html_string = render_to_string("poncarte.html", context)
    html = HTML(string=html_string)
    pdf_file = html.write_pdf()
    
    safe_name = "".join(c for c in livraison.client.name if c.isalnum() or c in (' ', '-', '_')).strip()
    file_name = f"poncarte_{safe_name}.pdf"
    
    response = HttpResponse(pdf_file, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename="{file_name}"'
    
    return response


def confirme_reservation_view(request):
    try:
        reservation_id = request.GET.get("reservation_id")
        did_by = request.GET.get("did_by")
        reservation = Reservation.objects.get(id=reservation_id)
        statut_avant_historique = reservation.status
        taux_change = TauxChange.objects.get(id=2)
        taux = taux_change.montant

        if not reservation :
            return JsonResponse({'operation': "reservation non trouvé"}, status=404)
        
        if reservation.status == "confirmee":
            return JsonResponse({'operation': "operation non autoriser"}, status=400)
        
        vehicule_final = reservation.vehicule

        reservations_existantes = Reservation.objects.filter(
            vehicule=reservation.vehicule,
            status="confirmee",
            date_heure_debut__lt=reservation.date_heure_fin,
            date_heure_fin__gt=reservation.date_heure_debut
        )
        blockage_existe = BlockCar.objects.filter(
            vehicule=reservation.vehicule,
            date_from__lte=reservation.date_heure_fin.date(),
            date_to__gte=reservation.date_heure_debut.date()
        )

        if reservations_existantes.exists() or blockage_existe:
            vehicule_alternatif_trouve = False

            vehicules_meme_modele = Vehicule.objects.filter(modele=reservation.modele,zone=reservation.zone).exclude(id=reservation.vehicule.id)
            
            for vehicule in vehicules_meme_modele:

                reservations_sur_vehicule = Reservation.objects.filter(
                    vehicule=vehicule,
                    status="confirmee",
                    date_heure_debut__lt=reservation.date_heure_fin,
                    date_heure_fin__gt=reservation.date_heure_debut
                )

                blockage_sur_vehicule = BlockCar.objects.filter(
                    vehicule=vehicule,
                    date_from__lte=reservation.date_heure_fin.date(),
                    date_to__gte=reservation.date_heure_debut.date()
                )

                if not reservations_sur_vehicule.exists() and not blockage_sur_vehicule.exists():
                    vehicule_final = vehicule
                    vehicule_alternatif_trouve = True
                    break

            if not vehicule_alternatif_trouve:
                return JsonResponse({"operation": "Le véhicule n'est pas disponible."}, status=400)
        
        reservation.vehicule = vehicule_final
        
        reservation.status = 'confirmee'
        reservation.save()

        livraison = Livraison.objects.create(
            reservation = reservation,
            name = reservation.name,
            opt_protection_caution = reservation.opt_protection.caution,
            opt_protection = reservation.opt_protection.name,
            opt_carburant = reservation.opt_plein_carburant,
            opt_carburant_check = True if reservation.opt_plein_carburant else False,
            opt_klm = reservation.opt_klm,
            opt_klm_check = True if reservation.opt_klm else False,
            opt_nd_driver = reservation.opt_nd_driver ,
            opt_nd_driver_check = True if reservation.opt_nd_driver else False,
            opt_sb_a = reservation.opt_siege_a,
            opt_sb_a_check = True if reservation.opt_siege_a else False,
            opt_sb_b = reservation.opt_siege_b,
            opt_sb_b_check = True if reservation.opt_siege_b else False,
            opt_sb_c = reservation.opt_siege_c,
            opt_sb_c_check = True if reservation.opt_siege_c else False,
            status = reservation.status,
            date_heure_debut = reservation.date_heure_debut,
            date_heure_fin = reservation.date_heure_fin,
            date_de_reservation = reservation.create_date,
            nbr_jour_reservation = reservation.nbr_jour_reservation,
            duree_dereservation = reservation.duree_dereservation,
            lieu_depart = reservation.lieu_depart,
            zone = reservation.zone,
            lieu_retour = reservation.lieu_retour,
            lieu_retour_zone = reservation.lieu_retour.zone,
            vehicule = reservation.vehicule,
            modele = reservation.modele,
            carburant = reservation.carburant,
            client = reservation.client,
            nom = reservation.nom,
            prenom = reservation.prenom,
            email = reservation.email,
            mobile = reservation.mobile,
            total_reduit_euro = reservation.reste_payer,
            total_payer = reservation.reste_payer,
            stage = 'reserve',
            lv_type = "livraison",
            action_lieu=reservation.lieu_depart.name,
            action_date=reservation.date_heure_debut,
            date_depart_char_lv = reservation.date_depart_char if reservation.date_depart_char else None,
            date_retour_char_lv = reservation.date_retour_char if reservation.date_retour_char else None,
            heure_depart_char_lv = reservation.heure_depart_char if reservation.heure_depart_char else None,
            heure_retour_char_lv = reservation.heure_retour_char if reservation.heure_retour_char else None,
            num_vol = reservation.num_vol if reservation.num_vol else None,
            categorie_client=reservation.categorie_client,
        ) 
        livraison.save()

        restitution = Livraison.objects.create(
            reservation = reservation,
            name = reservation.name,
            opt_protection_caution = reservation.opt_protection.caution,
            opt_protection = reservation.opt_protection.name,
            opt_carburant = reservation.opt_plein_carburant,
            opt_carburant_check = True if reservation.opt_plein_carburant else False,
            opt_klm = reservation.opt_klm,
            opt_klm_check = True if reservation.opt_klm else False,
            opt_nd_driver = reservation.opt_nd_driver ,
            opt_nd_driver_check = True if reservation.opt_nd_driver else False,
            opt_sb_a = reservation.opt_siege_a,
            opt_sb_a_check = True if reservation.opt_siege_a else False,
            opt_sb_b = reservation.opt_siege_b,
            opt_sb_b_check = True if reservation.opt_siege_b else False,
            opt_sb_c = reservation.opt_siege_c,
            opt_sb_c_check = True if reservation.opt_siege_c else False,
            status = reservation.status,
            date_heure_debut = reservation.date_heure_debut,
            date_heure_fin = reservation.date_heure_fin,
            date_de_reservation = reservation.create_date,
            nbr_jour_reservation = reservation.nbr_jour_reservation,
            duree_dereservation = reservation.duree_dereservation,
            lieu_depart = reservation.lieu_depart,
            zone = reservation.zone,
            lieu_retour = reservation.lieu_retour,
            lieu_retour_zone = reservation.lieu_retour.zone,
            vehicule = reservation.vehicule,
            modele = reservation.modele,
            carburant = reservation.carburant,
            client = reservation.client,
            nom = reservation.nom,
            prenom = reservation.prenom,
            email = reservation.email,
            mobile = reservation.mobile,
            total_reduit_euro = reservation.reste_payer,
            total_payer = reservation.reste_payer,
            stage = 'reserve',
            lv_type = "restitution",
            action_lieu=reservation.lieu_retour.name,
            action_date=reservation.date_heure_fin,
            date_depart_char_lv = reservation.date_depart_char if reservation.date_depart_char else None,
            date_retour_char_lv = reservation.date_retour_char if reservation.date_retour_char else None,
            heure_depart_char_lv = reservation.heure_depart_char if reservation.heure_depart_char else None,
            heure_retour_char_lv = reservation.heure_retour_char if reservation.heure_retour_char else None,
            num_vol = reservation.num_vol if reservation.num_vol else None,
            categorie_client=reservation.categorie_client,
        ) 
        restitution.save()
        sujet = f"Confirmation de votre reservation N°= {reservation.name}"
        expediteur = settings.DEFAULT_FROM_EMAIL

        html_message = render_to_string('email/confirmation_email.html', {
            "id":reservation.id,
            "referance":reservation.name,
            "mobile_one":reservation.lieu_depart.mobile,
            "adresse_one":reservation.lieu_depart.address,
            "mobile_two":reservation.lieu_retour.mobile,
            "adresse_two":reservation.lieu_retour.address,
            'client': reservation.client.nom,
            'client_prenom':reservation.client.prenom,
            'durrée':reservation.duree_dereservation,
            'model_name':reservation.model_name,
            'reste_paye': round(float(reservation.reste_payer or 0) * float(taux), 2),
            'caution': round(float(reservation.opt_protection_caution or 0) * float(taux), 2),
            "date_depart_char" : reservation.date_depart_char,
            "date_retour_char" : reservation.date_retour_char,
            "heure_depart_char" : reservation.heure_depart_char,
            "heure_retour_char" : reservation.heure_retour_char,
            'date_depart':reservation.date_depart_char,
            'heure_depart':reservation.heure_depart_char,
            'date_retoure':reservation.date_retour_char,
            'haure_retour':reservation.heure_retour_char,
            'lieu_depart':reservation.lieu_depart.name,
            'lieu_depart_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
            'lieu_retour':reservation.lieu_retour.name,
            'lieu_retour_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
            'base_url': settings.API_BASE_URL
        })

        send_mail_historique(reservation.id, "confirmation", 
            sujet,
            strip_tags(html_message),  
            expediteur,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )


        enregistrer_historique_statut(reservation, "changement_statut", statut_avant_historique, "confirmee", "backoffice", did_by=did_by)
        notif_reservation_confirmee(reservation)
        return JsonResponse({'operation': "operation terminé"}, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

def combined_document_download(request):
    reservation_id = request.GET.get("reservation_id")
    livraison_id = request.GET.get("livraison_id")
    
    if reservation_id:
        reservation = Reservation.objects.get(id=reservation_id)
        livraison = Livraison.objects.filter(reservation=reservation).first()  
    elif livraison_id:
        livraison = Livraison.objects.get(id=livraison_id)
        reservation = livraison.reservation
    else:
        return HttpResponse("Aucun ID fourni", status=404)

    date_heure_depart = reservation.date_heure_debut
    date_heure_retour = reservation.date_heure_fin

    date_debut = reservation.date_depart_char
    heure_debut = reservation.heure_depart_char 
    date_fin = reservation.date_retour_char
    heure_fin = reservation.heure_retour_char
    birthday_date = None
    permis = None

    birthday_date = reservation.client.date_de_naissance
    birthday = birthday_date.strftime("%d %B %Y") if birthday_date else None 
    permis = reservation.client.date_de_permis
    permit_date = permis.strftime("%B/%Y") if permis else None

    taux_change = TauxChange.objects.get(id=2)
    taux = taux_change.montant

    protection = reservation.opt_protection 
    protection_name = " "
    protection_dercription = " "

    if protection and "MAX" in protection.option_code :
        protection_name = " ✔      Assurance Protection :  Maximale:"
        protection_dercription = "Cette couverture inclut la protection des pneus, des vitres de portes , ainsi le bris de glace involontaire. Elle permet également de bénéficier d'une caution réduite par rapport à la protection standard."
    elif protection and "STANDART" in protection.option_code :
        protection_name = "✔      Assurance Protection :  Standard:"
        protection_dercription = "Cette couverture inclut la protection des pneus, des vitres de portes. Elle permet également de bénéficier d'une caution réduite par rapport à la protection Basique."

    nd_clinet = None
    if reservation.nd_client_id:  
        nd_clinet = reservation.nd_client
    
    nd_client_name = " "
    permi_desc = " "
    nd_client_name_ = nd_clinet.name if nd_clinet else " "
    permis_nd = reservation.date_de_permis if reservation.date_de_permis else None
    permit_date_nd = permis_nd.strftime("%B/%Y") if permis_nd else None
    
    if nd_clinet :
        nd_client_name = f"✔ 2ème conducteur : {nd_client_name_} -"
        permi_desc = f" Permis de conduire délivré le :{permit_date_nd}"

    limit_klm = livraison.nbr_jour_reservation * 275 if "VIP" in livraison.client.categorie_client.name else livraison.nbr_jour_reservation * 250 

    confirmation_context = {
        "REF": reservation.name,
        "SERVICE": reservation.lieu_depart.mobile,
        "LIEU_DEPART": reservation.lieu_depart.name,
        "address": reservation.lieu_depart.address,
        "LIEU_RETOIUR": reservation.lieu_retour.name,
        "NOM": reservation.nom,
        "PRÉNOM": reservation.prenom,
        "DATE_DE_NAISSANCE": birthday,
        "DATE_PERMIS": permit_date,
        "NOM_2EME_CONDUCTEUR": reservation.nom_nd_condicteur if reservation.nom_nd_condicteur else "",
        "Prenom_2EME_CONDUCTEUR":reservation.prenom_nd_condicteur if reservation.prenom_nd_condicteur else "",
        "BIRTHDAY_2EME_CONDUCTEUR": reservation.date_nd_condicteur if reservation.date_nd_condicteur else "",
        "DATE_PERMIS_2EME": permit_date_nd,
        "DATE_DEPART": reservation.date_depart_char,
        "HEURE_DEPART": reservation.heure_depart_char,
        "DATE_RETOUR": reservation.date_retour_char,
        "HEUERE_RETOUR": reservation.heure_retour_char,
        "DUREE_RESERVATION": reservation.duree_dereservation,
        "NOM_VEHICULE": reservation.modele.name,
        "MATRICULE": reservation.vehicule.matricule,
        "CAUTION": round(float(reservation.opt_protection_caution or 0) * float(taux), 2),
        "TOTAL": round(float(reservation.total_reduit_euro) * float(taux), 2),
        "PROTECTION_NAME": protection_name,
        "DESCRIPTION_PROTECTION": protection_dercription,
        "NUM_VOL": reservation.num_vol,
        "RESTE_PAYE": round(float(reservation.reste_payer or 0) * float(taux), 2),
        "VERSER": round((float(reservation.total_reduit_euro or 0) - float(reservation.reste_payer or 0)) * float(taux), 2),
        "klm_limit": f"{limit_klm} km " if not reservation.opt_klm or not reservation.opt_klm_name else "Kilométrage illimité",
        "protection": reservation.opt_protection.name,
        "nd_driver": "✓ 2ème conducteur" if livraison.reservation.opt_nd_driver_name else None,
        "plein_carburant": "✓ Plein carburant" if  livraison.reservation.opt_plein_carburant_name else None,
        "sb_a": "✓ Siège enfant (3–9 kg)" if livraison.reservation.opt_siege_a_name else None,
        "sb_b": "✓ Siège enfant (9–13 kg)" if livraison.reservation.opt_siege_b_name else None,
        "sb_c": "✓ Siège enfant (10–18 kg)" if livraison.reservation.opt_siege_c_name else None,
    }
    birthday_contract = None
    permis_contract = None

    birthday_date_contract = reservation.client.date_de_naissance if reservation.client.date_de_naissance else None
    birthday_contract = birthday_date_contract.strftime("%d %B %Y") if birthday_contract else "" 
    permis_contract = livraison.client.date_de_permis if livraison.client.date_de_permis else None
    permit_date_contract = permis_contract.strftime("%B/%Y") if permis_contract else None 

    signature_url = f"{settings.API_BASE_URL}/signature/{livraison.id}/"

    contract_context = {
        "REF": reservation.name,
        "SERVICE": livraison.lieu_depart.mobile,
        "NOM": livraison.nom,
        "PRÉNOM": livraison.prenom,
        "DATE_DE_NAISSANCE": birthday,
        "DATE_PERMIS": permit_date_contract,
        "NOM_2EME_CONDUCTEUR": reservation.nom_nd_condicteur if reservation.nom_nd_condicteur else None,
        "Prenom_2EME_CONDUCTEUR":reservation.prenom_nd_condicteur if reservation.prenom_nd_condicteur else None,
        "DATE_PERMIS_2EME": f" - Permis de conduire délivré le : {permit_date_nd}" if permit_date_nd else "",
        "DATE_DEPART": reservation.date_depart_char,
        "HEURE_DEPART": reservation.heure_depart_char,
        "DATE_RETOUR": reservation.date_retour_char,
        "HEUERE_RETOUR": reservation.heure_retour_char,
        "DUREE_RESERVATION": livraison.duree_dereservation,
        "NOM_VEHICULE": livraison.modele.name,
        "MATRICULE": livraison.vehicule.matricule,
        "CAUTION": round(float(reservation.opt_protection_caution or 0) * float(taux), 2),
        "TOTAL": round(float(reservation.total_reduit_euro or 0) * float(taux), 2),
        "SIGNATURE_URL": signature_url,
        "PROTECTION_NAME": protection_name,
        "DESCRIPTION_PROTECTION": protection_dercription,
    }

    # Charger l'image en base64
    image_path = os.path.join(settings.BASE_DIR, 'api', 'static', 'images', 'nom (1).jpg')
    try:
        with open(image_path, 'rb') as img_file:
            image_base64 = base64.b64encode(img_file.read()).decode('utf-8')
        background_image = f"data:image/jpeg;base64,{image_base64}"
    except FileNotFoundError:
        background_image = ""

    poncarte_context = {
        "Nom": livraison.nom,
        "Prenom": livraison.prenom,
        "background_image": background_image,
    }

    # Générer les pages séparément
    confirmation_html_string = render_to_string("confirmation_pdf.html", confirmation_context)
    contract_html_string = render_to_string("contract_pdf.html", contract_context)
    poncarte_html = render_to_string("poncarte.html", poncarte_context)

    # CSS pour les marges des deux premières pages
    css_with_margins = CSS(string='''
        @page { margin: 4px 12px 4px 12px; padding: 0; }
        body, html { margin: 4px 12px 4px 12px; padding: 0; }
    ''')

    # CSS pour la page poncarte (sans marges)
    css_no_margins = CSS(string='''
        @page { margin: 0; padding: 0; }
        body, html { margin: 0; padding: 0; }
    ''')

    # Générer les PDFs séparément
    # Confirmation : nouveau document par categorie (confirmation_category_download)
    request.GET = request.GET.copy()
    request.GET["resrevation_id"] = str(reservation.id)
    confirmation_pdf = confirmation_category_download(request).content
    contract_pdf = HTML(string=contract_html_string).write_pdf(stylesheets=[css_with_margins])
    poncarte_pdf = HTML(string=poncarte_html).write_pdf(stylesheets=[css_no_margins])

    # Fusionner les PDFs avec PyPDF2
    from PyPDF2 import PdfMerger
    import io

    merger = PdfMerger()
    merger.append(io.BytesIO(confirmation_pdf), pages=(0, 1))  # seulement la 1ere page de la confirmation
    merger.append(io.BytesIO(contract_pdf))
    merger.append(io.BytesIO(poncarte_pdf))

    output = io.BytesIO()
    merger.write(output)
    merger.close()
    output.seek(0)

    file_name = f"document_{reservation.name}.pdf"
    response = HttpResponse(output.read(), content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename="{file_name}"'
    return response

def confirmation_download(request):
    # Remplace par la nouvelle confirmation par categorie (ancien code garde en dessous, non execute)
    return confirmation_category_download(request)

    resrevation_id = request.GET.get("resrevation_id")

    if not resrevation_id : 
        return HttpResponse("Reservation non disponible", status=404)

    livraison = Reservation.objects.get(id=resrevation_id)
    date_heure_depart = livraison.date_heure_debut
    date_heure_retour = livraison.date_heure_fin

    date_debut = date_heure_depart.strftime("%d %B %Y") 
    heure_debut = date_heure_depart.strftime("%H:%M")  

    date_fin = date_heure_retour.strftime("%d %B %Y")
    heure_fin = date_heure_retour.strftime("%H:%M")

    birthday_date = livraison.client.date_de_naissance
    birthday = birthday_date.strftime("%d %B %Y") if birthday_date else None

    permis = livraison.client.date_de_permis
    permit_date = permis.strftime("%B/%Y") if permis else None

    taux_change = TauxChange.objects.get(id=2)
    taux = taux_change.montant

    protection = livraison.opt_protection 

    protection_name = " "
    protection_dercription = " "

    if protection and "MAX" in protection.option_code :
        protection_name = "  Assurance Protection :  Maximale:"
        protection_dercription = "Cette couverture inclut la protection des pneus, des vitres de portes , ainsi le bris de glace involontaire. Elle permet également de bénéficier d’une caution réduite par rapport à la protection standard."
    elif protection and "STANDART" in protection.option_code :
        protection_name = "  Assurance Protection :  Standard:"
        protection_dercription = "Cette couverture inclut la protection des pneus, des vitres de portes. Elle permet également de bénéficier d’une caution réduite par rapport à la protection Basique."
    else :
        protection_name = " "
        protection_dercription = " "

    reservation = livraison
    nd_clinet = None
    if reservation.nd_client_id:  
        nd_clinet = reservation.nd_client
    nd_client_name = " "
    permi_desc = " "
    nd_client_name_ = nd_clinet.name if nd_clinet else None
    permis_nd = reservation.date_de_permis if reservation.date_de_permis else None
    permit_date_nd = permis_nd.strftime("%B/%Y") if permis_nd else None
    if nd_client_name_ :
        nd_client_name = f"✔ 2ème conducteur : {nd_client_name_} -"
        permi_desc = f" Permis de conduire délivré le :{livraison.reservation.date_de_permis}"
    else : 
        nd_client_name = " "
        permi_desc = " "

    limit_klm = livraison.nbr_jour_reservation * 275 if "VIP" in livraison.client.categorie_client.name else livraison.nbr_jour_reservation * 250
    
    context = {
        "REF": livraison.name,
        "SERVICE":livraison.lieu_depart.mobile,
        "LIEU_DEPART":livraison.lieu_depart.name,
        "address":livraison.lieu_depart.address,
        "LIEU_RETOIUR":livraison.lieu_retour.name,
        "NOM": livraison.nom,
        "PRÉNOM": livraison.prenom,
        "DATE_DE_NAISSANCE": birthday,
        "DATE_PERMIS":permit_date,
        "NOM_2EME_CONDUCTEUR":reservation.nom_nd_condicteur if reservation.nom_nd_condicteur else "",
        "Prenom_2EME_CONDUCTEUR":reservation.prenom_nd_condicteur if reservation.prenom_nd_condicteur else "",
        "BIRTHDAY_2EME_CONDUCTEUR":reservation.date_nd_condicteur if reservation.date_nd_condicteur else "",
        "DATE_PERMIS_2EME":permit_date_nd,
        "DATE_DEPART": livraison.date_depart_char,
        "HEURE_DEPART": livraison.heure_depart_char,
        "DATE_RETOUR": livraison.date_retour_char,
        "HEUERE_RETOUR": livraison.heure_retour_char,
        "DUREE_RESERVATION": livraison.duree_dereservation,
        "NOM_VEHICULE": livraison.modele.name,
        "MATRICULE": livraison.vehicule.matricule,
        "CAUTION": round(float(livraison.opt_protection_caution or 0) * float(taux), 2),
        "TOTAL": round(float(livraison.total_reduit_euro) * float(taux), 2) ,
        "PROTECTION_NAME" : protection_name,
        "DESCRIPTION_PROTECTION": protection_dercription,
        "NUM_VOL": livraison.num_vol,
        "RESTE_PAYE": round(float(livraison.reste_payer or 0) * float(taux), 2),
        "VERSER": round((float(livraison.total_reduit_euro or 0) - float(livraison.reste_payer or 0)) * float(taux), 2),
        "klm_limit": f"{limit_klm} km " if not livraison.opt_klm or not livraison.opt_klm_name else "Kilométrage illimité",
        "protection":livraison.opt_protection.name,
        "nd_driver": "✓ 2ème conducteur" if livraison.opt_nd_driver and livraison.opt_nd_driver_name else None,
        "plein_carburant": "✓ Plein carburant" if livraison.opt_plein_carburant and livraison.opt_plein_carburant_name else None,
        "sb_a": "✓ Siège enfant (3–9 kg)" if livraison.opt_siege_a and livraison.opt_siege_a_name else None,
        "sb_b": "✓ Siège enfant (9–13 kg)" if livraison.opt_siege_b and livraison.opt_siege_b_name else None,
        "sb_c": "✓ Siège enfant (10–18 kg)" if livraison.opt_siege_c and livraison.opt_siege_c_name else None,


    }

    html_string = render_to_string("confirmation_pdf.html", context)

    css_no_margins = CSS(string='''
        @page {
            margin: 4px 12px 4px 12px;
            padding: 0;
        }
        
        body {
            margin:  4px 12px 4px 12px;
            padding: 0;
        }
        
        html {
            margin:  4px 12px 4px 12px;
            padding: 0;
        }
    ''')

    html = HTML(string=html_string)
    pdf_file = html.write_pdf(stylesheets=[css_no_margins])

    file_name = f"confirmation_{livraison.name}.pdf"

    response = HttpResponse(pdf_file, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename= "{file_name}"'
    return response

def confirmation_category_download(request):
    resrevation_id = request.GET.get("resrevation_id")

    if not resrevation_id :
        return HttpResponse("Reservation non disponible", status=404)

    livraison = Reservation.objects.filter(id=resrevation_id).first()
    if not livraison :
        return HttpResponse("Reservation non disponible", status=404)

    reservation = livraison

    birthday_date = livraison.client.date_de_naissance
    birthday = birthday_date.strftime("%d/%m/%Y") if birthday_date else None

    permis = livraison.client.date_de_permis
    permit_date = permis.strftime("%d/%m/%Y") if permis else None

    permis_nd = reservation.date_de_permis if reservation.date_de_permis else None
    permit_date_nd = permis_nd.strftime("%d/%m/%Y") if permis_nd else None

    # Montants en DZD : total_reduit_euro x taux (TauxChange id=2)
    taux_change = TauxChange.objects.get(id=2)
    taux = taux_change.montant

    protection = livraison.opt_protection

    protection_name = " "
    protection_dercription = " "

    if protection and "MAX" in protection.option_code :
        protection_name = "  Assurance Protection :  Maximale:"
        protection_dercription = "Cette couverture inclut la protection des pneus, des vitres de portes , ainsi le bris de glace involontaire. Elle permet également de bénéficier d’une caution réduite par rapport à la protection standard."
    elif protection and "STANDART" in protection.option_code :
        protection_name = "  Assurance Protection :  Standard:"
        protection_dercription = "Cette couverture inclut la protection des pneus, des vitres de portes. Elle permet également de bénéficier d’une caution réduite par rapport à la protection Basique."
    else :
        protection_name = " "
        protection_dercription = " "

    # Protection basique : option_code contient "BASE"
    protection_base = True if protection and protection.option_code and "BASE" in protection.option_code else False

    categorie_client = livraison.client.categorie_client
    categorie_name = categorie_client.name if categorie_client else ""

    limit_klm = livraison.nbr_jour_reservation * 275 if "VIP" in categorie_name else livraison.nbr_jour_reservation * 250

    # Design page 2 selon la catégorie client (id 2 DRIVER, 4 ESSENTIEL, 5 EXCELLENT, 6 VIP)
    # Driver par défaut si pas de catégorie / catégorie inconnue
    categorie_id = categorie_client.id if categorie_client else None

    if categorie_id == 6 :
        cat_key = "vip"
        cat_label = "VIP"
        t_base = "#1f1f1f"
        card_border = "border:1px solid #b8963a; border-bottom:3px solid #8a6d1f"
        t_bb = "#8a6d1f"
        t_txt = "#e8c24a"
        t_lbl = "#bdbdbd"
        t_brd = "#c9a227"
        accent = "#d4af37"
    elif categorie_id == 5 :
        cat_key = "excellent"
        cat_label = "Excellent"
        t_base = "#5f8ef5"
        card_border = "border-bottom:3px solid #4b3fae"
        t_bb = "#4b3fae"
        t_txt = "#ffffff"
        t_lbl = "rgba(255,255,255,.85)"
        t_brd = "#4b3fae"
        accent = "#ffffff"
    elif categorie_id == 4 :
        cat_key = "essentiel"
        cat_label = "Essentiel"
        t_base = "#22508e"
        card_border = "border-bottom:3px solid #7a0f2a"
        t_bb = "#7a0f2a"
        t_txt = "#ffffff"
        t_lbl = "rgba(255,255,255,.85)"
        t_brd = "#d41037"
        accent = "#ffffff"
    else :
        cat_key = "driver"
        cat_label = "Driver"
        t_base = "#d26751"
        card_border = "border-bottom:3px solid #874537"
        t_bb = "#874537"
        t_txt = "#ffffff"
        t_lbl = "rgba(255,255,255,.85)"
        t_brd = "#874537"
        accent = "#ffffff"

    # Points avec décimales : "597" si entier, sinon "597.5" / "120.75" (pas de "597,0")
    # Solde total = somme des total_reduit_euro des reservations confirmees du client
    total_confirmees = 0
    reservations_confirmees = Reservation.objects.filter(client=livraison.client, status="confirmee")
    for res_confirmee in reservations_confirmees :
        total_confirmees = total_confirmees + float(res_confirmee.total_reduit_euro or 0)
    total_des_points_val = round(total_confirmees, 2)
    points_reservation_val = round(float(livraison.total_reduit_euro or 0), 2)
    total_des_points = f"{total_des_points_val:.2f}".rstrip("0").rstrip(".")
    points_reservation = f"{points_reservation_val:.2f}".rstrip("0").rstrip(".")

    # Solde parrainage en DA : solde x taux (TauxChange id=2)
    solde_parrainage_val = round(float(livraison.client.solde or 0) * float(taux), 2)
    solde_parrainage = f"{solde_parrainage_val:.2f}".rstrip("0").rstrip(".")

    card_bg = f"background-color:{t_base};"
    kpi_style = f"{card_bg} border-color:{t_brd}; border-bottom:3px solid {t_bb};"

    context = {
        # ---------- Page 1 ----------
        "REF": livraison.name,
        "SERVICE": livraison.lieu_depart.mobile,
        "LIEU_DEPART": livraison.lieu_depart.name,
        "address": livraison.lieu_depart.address,
        "LIEU_RETOIUR": livraison.lieu_retour.name,
        "NOM": livraison.nom,
        "PRÉNOM": livraison.prenom,
        "DATE_DE_NAISSANCE": birthday if birthday else "",
        "DATE_PERMIS": permit_date if permit_date else "",
        "NOM_2EME_CONDUCTEUR": reservation.nom_nd_condicteur if reservation.nom_nd_condicteur else "",
        "Prenom_2EME_CONDUCTEUR": reservation.prenom_nd_condicteur if reservation.prenom_nd_condicteur else "",
        "BIRTHDAY_2EME_CONDUCTEUR": reservation.date_nd_condicteur.strftime("%d/%m/%Y") if reservation.date_nd_condicteur and hasattr(reservation.date_nd_condicteur, "strftime") else (reservation.date_nd_condicteur or ""),
        "DATE_PERMIS_2EME": permit_date_nd if permit_date_nd else "",
        "DATE_DEPART": livraison.date_depart_char,
        "HEURE_DEPART": livraison.heure_depart_char,
        "DATE_RETOUR": livraison.date_retour_char,
        "HEUERE_RETOUR": livraison.heure_retour_char,
        "DUREE_RESERVATION": livraison.duree_dereservation,
        "NOM_VEHICULE": livraison.modele.name,
        "MATRICULE": livraison.vehicule.matricule,
        "CAUTION": round(float(livraison.opt_protection_caution or 0) * float(taux), 2),
        "TOTAL": round(float(livraison.total_reduit_euro or 0) * float(taux), 2),
        "PROTECTION_NAME": protection_name,
        "DESCRIPTION_PROTECTION": protection_dercription,
        "PROTECTION_BASE": protection_base,
        "NUM_VOL": livraison.num_vol if livraison.num_vol else "",
        "RESTE_PAYE": round(float(livraison.reste_payer or 0) * float(taux), 2),
        "VERSER": round((float(livraison.total_reduit_euro or 0) - float(livraison.reste_payer or 0)) * float(taux), 2),
        "klm_limit": f"{limit_klm} km " if not livraison.opt_klm or not livraison.opt_klm_name else "Kilométrage illimité",
        "protection": livraison.opt_protection.name if livraison.opt_protection else "",
        "nd_driver": "✓ 2ème conducteur" if livraison.opt_nd_driver and livraison.opt_nd_driver_name else None,
        "plein_carburant": "✓ Plein carburant" if livraison.opt_plein_carburant and livraison.opt_plein_carburant_name else None,
        "sb_a": "✓ Siège enfant (3–9 kg)" if livraison.opt_siege_a and livraison.opt_siege_a_name else None,
        "sb_b": "✓ Siège enfant (9–13 kg)" if livraison.opt_siege_b and livraison.opt_siege_b_name else None,
        "sb_c": "✓ Siège enfant (10–18 kg)" if livraison.opt_siege_c and livraison.opt_siege_c_name else None,

        # ---------- Page 2 : design selon la catégorie ----------
        "cat_key": cat_key,
        "cat_label": cat_label,
        "t_txt": t_txt,
        "t_lbl": t_lbl,
        "t_bb": t_bb,
        "accent": accent,
        "card_bg": card_bg,
        "card_border": card_border,
        "kpi_style": kpi_style,

        # ---------- Page 2 : valeurs ----------
        "CODE_PRIME": livraison.client.code_prime or "",
        "TOTAL_DES_POINTS": total_des_points,
        "NOMBRE_RESERVATIONS": livraison.client.nb_reservations_confirmees or 0,
        "SOLDE_PARRAINAGE": solde_parrainage,
        "SOLDE_ANTERIEUR": int(livraison.client.total_points or 0),
        "POINTS_RESERVATION": points_reservation,
    }

    html_string = render_to_string("confirmation_with_category_pdf.html.html", context)

    # Marge uniquement sur @page (body/html a 0) pour garder 2 pages
    css_margins = CSS(string='''
        @page {
            margin: 4px 12px 4px 12px;
            padding: 0;
        }

        body {
            margin: 0;
            padding: 0;
        }

        html {
            margin: 0;
            padding: 0;
        }
    ''')

    html = HTML(string=html_string)
    pdf_file = html.write_pdf(stylesheets=[css_margins])

    file_name = f"confirmation_{livraison.name}.pdf"

    response = HttpResponse(pdf_file, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename="{file_name}"'
    return response

def lieu_rendez_vous_view(request):
    try:
        lieu_id = request.GET.get("lieu_id")        
        if not lieu_id:
            return JsonResponse({'error': 'livraison_id is required'}, status=404)
        if lieu_id == "1" :
            context = {}
            return render(request, 'lieu_oran_airport.html', context)
        elif lieu_id == "2" :
            context = {}
            return render(request, 'lieu_tlemcen.html', context)
        elif lieu_id == "3" :
            context = {}
            return render(request, 'lieu_alger_airport.html', context)
        elif lieu_id == "4" :
            context = {}
            return render(request, 'lieu_constantine.html', context)
        elif lieu_id == "5" or lieu_id == "6" or lieu_id == "9" or lieu_id == "6" or lieu_id == "14" or lieu_id == "15":
            context = {}
            return render(request, 'lieu_other.html', context)
        elif lieu_id == "16" :
            context = {}
            return render(request, 'lieu_alger_agence.html', context)
        elif lieu_id == "17" :
            context = {}
            return render(request, 'lieu_oran_agence.html', context)
        else :
            return JsonResponse({'error': 'lieu non trouvé'}, status=404)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

def update_category_email_view(request):
    try:
        client_id = request.GET.get("client_id")
        category = request.GET.get("category")

        client = ListeClient.objects.get(id=client_id)

        if not client_id or not client or not category :
            return HttpResponse("veillez remplir tous les parametres", status=404)

        elif category == "DRIVER":
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    sujet = f"Mis à jours des point pour {client.name}"
                    expediteur = settings.DEFAULT_FROM_EMAIL
                    html_message = render_to_string('email/update_driver_email.html', {
                        "clien_name" : client.name,
                        "points": client.total_points,
                        "category_name": client.category_client_name
                        
                    })
                    
                    send_mail(
                        sujet,
                        strip_tags(html_message),
                        expediteur,
                        [client.email],
                        html_message=html_message,
                        fail_silently=False,
                    ) 

                    return JsonResponse({'message': "Opération réussie"}, status=200)      
                    
                except Exception as mail_error:
                    if attempt == max_retries - 1:  
                        print(f"Erreur envoi email: {mail_error}")
                    else:
                        time.sleep(2) 

        elif category == "ESSENTIEL":
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    sujet = f"Mis à jours des point pour {client.name}"
                    expediteur = settings.DEFAULT_FROM_EMAIL
                    html_message = render_to_string('email/update_esssentiel_email.html', {
                        "clien_name" : client.name,
                        "points": client.total_points,
                        "category_name": client.category_client_name
                        
                    })
                    
                    send_mail(
                        sujet,
                        strip_tags(html_message),
                        expediteur,
                        [client.email],
                        html_message=html_message,
                        fail_silently=False,
                    ) 

                    return JsonResponse({'message': "Opération réussie"}, status=200)      
                    
                except Exception as mail_error:
                    if attempt == max_retries - 1:  
                        print(f"Erreur envoi email: {mail_error}")
                    else:
                        time.sleep(2)

        elif category == "EXELLENT":
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    sujet = f"Mis à jours des point pour {client.name}"
                    expediteur = settings.DEFAULT_FROM_EMAIL
                    html_message = render_to_string('email/update_exellent_email.html', {
                        "clien_name" : client.name,
                        "points": client.total_points,
                        "category_name": client.category_client_name
                        
                    })
                    
                    send_mail(
                        sujet,
                        strip_tags(html_message),
                        expediteur,
                        [client.email],
                        html_message=html_message,
                        fail_silently=False,
                    ) 

                    return JsonResponse({'message': "Opération réussie"}, status=200)      
                    
                except Exception as mail_error:
                    if attempt == max_retries - 1:  
                        print(f"Erreur envoi email: {mail_error}")
                    else:
                        time.sleep(2)

        elif category == "VIP":
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    sujet = f"Mis à jours des point pour {client.name}"
                    expediteur = settings.DEFAULT_FROM_EMAIL
                    html_message = render_to_string('email/update_vip_email.html', {
                        "clien_name" : client.name,
                        "points": client.total_points,
                        "category_name": client.category_client_name
                        
                    })
                    
                    send_mail(
                        sujet,
                        strip_tags(html_message),
                        expediteur,
                        [client.email],
                        html_message=html_message,
                        fail_silently=False,
                    ) 

                    return JsonResponse({'message': "Opération réussie"}, status=200)      
                    
                except Exception as mail_error:
                    if attempt == max_retries - 1:  
                        print(f"Erreur envoi email: {mail_error}")
                    else:
                        time.sleep(2)
                        
        else : 
            return JsonResponse({'message': "Opération échoué"}, status=400)

    except Exception as e:
        return HttpResponse(f"Erreur: {e}", status=500)

def reciept_download(request):
    livraison_id = request.GET.get("livraison_id")

    if not livraison_id : 
        return HttpResponse("Livraison non disponible", status=404)

    livraison = Livraison.objects.get(id=livraison_id)

    today = datetime.today()
    taux_change = TauxChange.objects.get(id=2)
    taux = taux_change.montant
    euro = Decimal(livraison.montant_euro_pay) if livraison.montant_euro_pay else 0
    dinar = Decimal(livraison.montant_dz_pay) if livraison.montant_dz_pay else 0
    price = (euro * Decimal(taux)) + dinar

    context = {
        "ref": livraison.reservation.name,
        "reciept_number":f"Rec-1-{livraison.reservation.name}",
        "client": livraison.client.name,
        "date": today, 
        "motif": "Frais des dégradations",
        "model":livraison.modele.name,
        "duration":livraison.duree_dereservation,
        "degradation":livraison.total_da,
        "kilometrage":livraison.penalit_klm_dinar,
        "carburant":livraison.penalit_carburant,
        "reste_paye":Decimal(livraison.total_reduit_euro) * Decimal(taux),
        "price":price

    }

    html_string = render_to_string("payment_reciept_template.html", context)

    css_no_margins = CSS(string='''
        @page {
            size: 50mm auto;   /* largeur 50mm, hauteur auto selon le contenu */
            margin: 0;         /* pas de marges inutiles */
        }

        body {
            font-size: 10px;   /* police plus petite pour tickets */
            margin: 0;
            padding: 2mm;
        }

        html {
            margin: 0;
            padding: 0;
        }
    ''')

    html = HTML(string=html_string)
    pdf_file = html.write_pdf(stylesheets=[css_no_margins])

    file_name = f"Reçu_{livraison.reservation.name}.pdf"

    response = HttpResponse(pdf_file, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename= "{file_name}"'
    return response

def restitution_email_view(request):
    try:
        livraison_id = request.GET.get("livraison_id")
        review = request.GET.get("review")

        reviews_link = None

        livraison = Livraison.objects.get(id=livraison_id)
        reviews_link = livraison.lieu_depart.zone.avis_google if livraison.lieu_depart.zone.avis_google else None

        if not livraison or livraison is None : 
            return JsonResponse({'error': "there are not livraison with this ref"}, status=status.HTTP_400_BAD_REQUEST)
        
        token = generate_pickup_token(livraison_id)
        inspection_link = f"{settings.API_BASE_URL}/inspection-report/?token={token}"

        max_retries = 3
        for attempt in range(max_retries):
            try:
                sujet = f"Réstitution réussite N = {livraison.reservation.name}"
                expediteur = settings.DEFAULT_FROM_EMAIL
            
                html_message = render_to_string('email/restitution_email.html', {
                    "ref":livraison.reservation.name,
                    "clien_name" : livraison.client.name,
                    "client_prime_code": livraison.client.code_prime,
                    "reviews": review if review else "yes",
                    "reviews_link" : reviews_link,
                    "inspection_link": inspection_link,
                    "reciept_link":f"{settings.API_BASE_URL}/caution-receipt-download/?livraison_id={livraison_id}"
                    
                })
                
                send_mail_historique(livraison.reservation_id, "restitution_reussie", 
                    sujet,
                    strip_tags(html_message),
                    expediteur,
                    [livraison.email],
                    html_message=html_message,
                    fail_silently=False,
                ) 

                notif_retour_confirme(livraison.reservation, html_message)
                return JsonResponse({'message': "Opération réussie"}, status=200)      
                
            except Exception as mail_error:
                if attempt == max_retries - 1:  
                    print(f"Erreur envoi email: {mail_error}")
                else:
                    time.sleep(2)  
        
            
        else:
            return JsonResponse({'message': "l'email n'existe pas"}, status=404)

    except Exception as e:
        return HttpResponse(f"Erreur: {e}", status=500)

def pick_up_mail_view(request):
    try:
        livraison_id = request.GET.get("livraison_id")

        livraison = Livraison.objects.get(id=livraison_id)

        if not livraison or livraison is None: 
            return JsonResponse({'error': "there are not livraison with this ref"}, status=status.HTTP_400_BAD_REQUEST)

        # ✅ Génère le token sécurisé ici directement
        token = generate_pickup_token(livraison_id)
        inspection_link = f"{settings.API_BASE_URL}/inspection-report/?token={token}"

        max_retries = 3
        for attempt in range(max_retries):
            try:
                sujet = f"Livraison réussite N = {livraison.reservation.name}"
                expediteur = settings.DEFAULT_FROM_EMAIL
                html_message = render_to_string('email/livraison_email.html', {
                    "clien_name": livraison.client.name,
                    "photos_link": inspection_link,  # ✅ lien sécurisé
                    "contract_link": f"{settings.API_BASE_URL}/contract-download/?livraison_id={livraison_id}"
                })
                
                send_mail_historique(livraison.reservation_id, "livraison_reussie", 
                    sujet,
                    strip_tags(html_message),
                    expediteur,
                    [livraison.email],
                    html_message=html_message,
                    fail_silently=False,
                ) 

                notif_bienvenue_bord(livraison.reservation)
                return JsonResponse({'message': "Opération réussie"}, status=200)      
                
            except Exception as mail_error:
                if attempt == max_retries - 1:  
                    print(f"Erreur envoi email: {mail_error}")
                else:
                    time.sleep(2)  
        
        return JsonResponse({'message': "l'email n'existe pas"}, status=404)

    except Exception as e:
        return HttpResponse(f"Erreur: {e}", status=500)

def contract_download_(request):
    livraison_id = request.GET.get("livraison_id")

    if not livraison_id : 
        return HttpResponse("Livraison non disponible", status=404)

    livraison = Livraison.objects.get(id=livraison_id)
    date_heure_depart = livraison.date_heure_debut
    date_heure_retour = livraison.date_heure_fin

    date_debut = date_heure_depart.strftime("%d %B %Y") 
    heure_debut = date_heure_depart.strftime("%H:%M")  

    date_fin = date_heure_retour.strftime("%d %B %Y")
    heure_fin = date_heure_retour.strftime("%H:%M")

    birthday_date = livraison.client.date_de_naissance
    birthday = birthday_date.strftime("%d %B %Y") if birthday_date is not None else 0

    permis = livraison.client.date_de_permis
    permit_date = permis.strftime("%B/%Y") if permis is not None else 0

    taux_change = TauxChange.objects.get(id=2)
    taux = taux_change.montant

    protection = livraison.reservation.opt_protection 

    protection_name = " "
    protection_dercription = " "

    if protection and "MAX" in protection.option_code :
        protection_name = " ✔      Assurance Protection :  Maximale:"
        protection_dercription = "Cette couverture inclut la protection des pneus, des vitres de portes , ainsi le bris de glace involontaire. Elle permet également de bénéficier d’une caution réduite par rapport à la protection standard."
    elif protection and "STANDART" in protection.option_code :
        protection_name = "✔      Assurance Protection :  Standard:"
        protection_dercription = "Cette couverture inclut la protection des pneus, des vitres de portes. Elle permet également de bénéficier d’une caution réduite par rapport à la protection Basique."
    else :
        protection_name = " "
        protection_dercription = " "

    reservation = livraison.reservation
    nd_clinet = None
    if reservation.nd_client_id:  
        nd_clinet = reservation.nd_client
    nd_client_name = " "
    permi_desc = " "
    nd_client_name_ = nd_clinet.name if nd_clinet else " "
    permis_nd = reservation.date_de_permis
    permit_date_nd = permis_nd.strftime("%B/%Y") if permis_nd else None
    if permit_date_nd :
        nd_client_name = f"✔ 2ème conducteur : {nd_client_name_} -"
        permi_desc = f" Permis de conduire délivré le :{permit_date_nd}"
    else : 
        nd_client_name = " "
        permi_desc = f" Permis de conduire délivré le :{permit_date_nd}"
       
    signature_url = f"{settings.API_BASE_URL}/signature/{livraison_id}/"

    
    context = {
        "REF": livraison.reservation.name,
        "SERVICE":livraison.lieu_depart.mobile,
        "NOM": livraison.nom,
        "PRÉNOM": livraison.prenom,
        "DATE_DE_NAISSANCE": birthday,
        "DATE_PERMIS":permit_date,
        "NOM_2EME_CONDUCTEUR":livraison.reservation.nom_nd_condicteur if livraison.reservation.nom_nd_condicteur else None,
        "Prenom_2EME_CONDUCTEUR":livraison.reservation.prenom_nd_condicteur if livraison.reservation.prenom_nd_condicteur else None,
        "DATE_PERMIS_2EME":f" - Permis de conduire délivré le : {permit_date_nd}" if permit_date_nd else "",
        "DATE_DEPART": date_debut,
        "HEURE_DEPART": livraison.reservation.heure_depart_char,
        "DATE_RETOUR": date_fin,
        "HEUERE_RETOUR": livraison.reservation.heure_retour_char,
        "DUREE_RESERVATION": livraison.duree_dereservation,
        "NOM_VEHICULE": livraison.modele.name,
        "MATRICULE": livraison.vehicule.matricule,
        "CAUTION": round(float(livraison.reservation.opt_protection_caution * taux), 2),
        "TOTAL": round(float(livraison.reservation.total_reduit_euro * taux), 2),
        "SIGNATURE_URL": signature_url,
        "PROTECTION_NAME" : protection_name,
        "DESCRIPTION_PROTECTION": protection_dercription,

    }
    

    html_string = render_to_string("contract_pdf.html", context)

    css_no_margins = CSS(string='''
        @page {
            margin: 4px 12px 4px 12px;
            padding: 0;
        }
        
        body {
            margin:  4px 12px 4px 12px;
            padding: 0;
        }
        
        html {
            margin:  4px 12px 4px 12px;
            padding: 0;
        }
    ''')

    html = HTML(string=html_string)
    pdf_file = html.write_pdf(stylesheets=[css_no_margins])

    file_name = f"contrat_{livraison.reservation.name}.pdf"

    response = HttpResponse(pdf_file, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename= "{file_name}"'
    return response
def get_signature_by_id(request, livraison_id):
    try:
        attachment = IrAttachment.objects.filter(
            name='signature',
            res_model='livraison',
            res_id=livraison_id,
            mimetype__startswith='image/'
        ).first()

        if not attachment or not attachment.store_fname:
            return HttpResponse("Aucune signature trouvée", status=404)

        path = os.path.join(settings.ODOO_FILESTORE_DIR, *attachment.store_fname.split('/'))

        if not os.path.exists(path):
            raise Http404(f"Signature introuvable: {path}")

        with open(path, 'rb') as f:
            raw = f.read()

        mimetype = attachment.mimetype or mimetypes.guess_type(attachment.name or '')[0] or 'application/octet-stream'

        response = HttpResponse(raw, content_type=mimetype)
        response['Content-Disposition'] = f'inline; filename="signature_{livraison_id}.png"'
        response['Cache-Control'] = 'no-cache'
        return response

    except Exception as e:
        return HttpResponse(f"Erreur: {e}", status=500)
    
def generate_pickup_token_view(request, livraison_id):
    token = generate_pickup_token(livraison_id)
    link = f"{settings.API_BASE_URL}/inspection-report/?token={token}"
    return JsonResponse({
        'token': token,
        'link': link
    })

def success_pick_up_view(request):
    try:
        token = request.GET.get("token")

        if not token:
            return HttpResponseForbidden("Lien invalide.")

        try:
            livraison_id = verify_pickup_token(token)
        except SignatureExpired:
            return HttpResponseForbidden("Ce lien a expiré.")
        except BadSignature:
            return HttpResponseForbidden("Lien invalide ou falsifié.")

        livraison = get_object_or_404(Livraison, id=livraison_id)

        date_heure_depart = livraison.date_heure_debut
        date_debut = date_heure_depart.strftime("%d %B %Y")
        heure_debut = date_heure_depart.strftime("%H:%M")

        photos = LivraisonIrAttachmentRel.objects.filter(livraison_id=livraison_id)

        photos_list = []
        for i, p in enumerate(photos, start=1):
            url = f'{settings.API_BASE_URL}/livraison/{livraison.id}/photo/{p.ir_attachment_id}/'
            photos_list.append({
                "number": i,
                "label": f"Photo {i}",
                "url": url
            })

        photos_degat = LivraisonPhotoDegatRel.objects.filter(
            livraison_id=livraison_id
        ).order_by('ir_attachment_id')

        photos_degat_list = []
        for i, p in enumerate(photos_degat, start=1):
            url = f'{settings.API_BASE_URL}/livraison/{livraison.id}/photo-degat/{p.ir_attachment_id}/'
            photos_degat_list.append({
                "number": i,
                "label": f"Dégât {i}",
                "url": url
            })

        context = {
            'livraison': livraison,
            'contract_number': livraison.reservation.name,
            'client_name': livraison.client.name if livraison.client and livraison.client.name else 'Client',
            'vehicle_name': livraison.modele.name if livraison.modele and livraison.modele.name else 'Véhicule',
            'pickup_date': date_debut if date_debut else 'Date non définie',
            'pickup_time': heure_debut if heure_debut else 'Heure non définie',
            'photos': photos_list,
            'photos_degat': photos_degat_list,
            'city': livraison.lieu_depart.city.name,
            'lieu': livraison.lieu_depart.name
        }

        return render(request, 'photo_livraison_template.html', context)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)
    
from django.conf import settings

def livraison_photo_by_res(request, livraison_id, attachment_id):
    logger.info(f"Requête reçue: livraison_id={livraison_id}, attachment_id={attachment_id}")

    try:
        rel_exists = LivraisonIrAttachmentRel.objects.filter(
            livraison_id=livraison_id,
            ir_attachment_id=attachment_id
        ).exists()

        if not rel_exists:
            raise Http404("Ce fichier n'est pas lié à cette livraison")

        att = get_object_or_404(IrAttachment, pk=attachment_id)

        path = os.path.join(settings.ODOO_FILESTORE_DIR, *att.store_fname.split('/'))

        if not os.path.exists(path):
            logger.error(f"Fichier introuvable: {path}")
            raise Http404(f"Fichier introuvable : {path}")

        with open(path, 'rb') as f:
            raw = f.read()

        mimetype = att.mimetype or mimetypes.guess_type(att.name or '')[0] or 'application/octet-stream'
        return HttpResponse(raw, content_type=mimetype)

    except Exception as e:
        logger.error(f"Erreur dans livraison_photo_by_res: {str(e)}")
        raise

def livraison_photo_degat_by_res(request, livraison_id, attachment_id):
    """Sert une photo de degat (livraison.photo_degat) liee a cette livraison."""
    logger.info(f"Requête photo dégât: livraison_id={livraison_id}, attachment_id={attachment_id}")

    try:
        rel_exists = LivraisonPhotoDegatRel.objects.filter(
            livraison_id=livraison_id,
            ir_attachment_id=attachment_id
        ).exists()

        if not rel_exists:
            raise Http404("Ce fichier n'est pas lié aux dégâts de cette livraison")

        att = get_object_or_404(IrAttachment, pk=attachment_id)

        path = os.path.join(settings.ODOO_FILESTORE_DIR, *att.store_fname.split('/'))

        if not os.path.exists(path):
            logger.error(f"Fichier introuvable: {path}")
            raise Http404(f"Fichier introuvable : {path}")

        with open(path, 'rb') as f:
            raw = f.read()

        mimetype = att.mimetype or mimetypes.guess_type(att.name or '')[0] or 'application/octet-stream'
        return HttpResponse(raw, content_type=mimetype)

    except Exception as e:
        logger.error(f"Erreur dans livraison_photo_degat_by_res: {str(e)}")
        raise

def solde_history_view_(request):
    try:
        client_id = request.GET.get("client_id")
        page_number = request.GET.get("page")

        country_code = request.headers.get("X-Country-Code")

        if not client_id:
            return JsonResponse({'error': 'client_id est requis'}, status=status.HTTP_400_BAD_REQUEST)

        client = ListeClient.objects.filter(id=client_id).first()

        if not client:
            return JsonResponse({'error': 'Client non trouvé'}, status=status.HTTP_404_NOT_FOUND)

        history_queryset = HistoriqueSolde.objects.filter(client=client).order_by('-create_date')

        paginator = Paginator(history_queryset, 10)

        try:
            history_page = paginator.page(page_number)
        except PageNotAnInteger:
            history_page = paginator.page(1)
        except EmptyPage:
            history_page = paginator.page(paginator.num_pages)

        taux = 1
        currency = "EUR"

        total_consome = client.solde

        if country_code == "DZ":
            currency = "DA"
            taux_change = TauxChange.objects.get(id=2)
            taux = taux_change.montant
        else:
            taux = 1

        label_fr = None
        label_ar = None
        label_en = None
        res = 1
        statut = "paiement"

        history_data = []
        if history_page is not None:
            for record in history_page:
                if record.type == "parrain":
                    label_fr = f"Filleul  (Parrainage) {record.reservation.client.prenom}."
                    label_ar = f"المُحال (الإحالة) {record.reservation.client.prenom} "
                    label_en = f"Referee (Referral) {record.reservation.client.prenom}."
                    res = -1
                    statut = "parrain"
                elif record.type == "retour":
                    label_fr = f"Solde credité."
                    label_ar = f"الرصيد المُودَع"
                    label_en = f"Credited balance"
                    res = -1
                    statut = "retour"
                elif record.type == "jeste":
                    label_fr = f"Crédit commercial accordé au client à titre de geste commercial."
                    label_ar = f"تمت إضافة رصيد تجاري إلى حسابكم كإجراء تعويضي وحسن نية."
                    label_en = f"Commercial credit granted to the customer as a goodwill gesture."
                    res = -1
                    statut = "jeste"
                elif record.type == "filleul":
                    label_fr = f"Solde parrainage"
                    label_ar = f"رصيد الإحالة"
                    label_en = f"Referral balance"
                    res = -1
                    statut = "filleul"
                elif record.type == "consomation":
                    label_fr = f"Solde consommé."
                    label_ar = f"الرصيد المستهلك"
                    label_en = f"Balance used"
                    statut = "consomation"
                else:
                    label_fr = {record.reservation.name}
                    label_ar = {record.reservation.name}
                    label_en = {record.reservation.name}

                record_dict = {
                    'currency': currency,
                    'label': label_fr,
                    'label_en': label_en,
                    'label_ar': label_ar,
                    'montant': float(record.montant) * float(taux) if record.montant is not None else 0,
                    'status': statut,
                    "signe": "psitif" if res == 1 else "negatif",
                    'reservation': record.reservation.name
                }
                history_data.append(record_dict)

        response_data = {
            'data': history_data,
            'pagination': {
                'total': float(total_consome) * float(taux) if total_consome is not None else 0,
                'current_page': history_page.number,
                'total_pages': paginator.num_pages,
                'total_records': paginator.count,
                'has_next': history_page.has_next(),
                'has_previous': history_page.has_previous(),
                'next_page': history_page.next_page_number() if history_page.has_next() else None,
                'previous_page': history_page.previous_page_number() if history_page.has_previous() else None,
                'per_page': 10
            }
        }

        return JsonResponse(response_data, status=status.HTTP_200_OK)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
def client_info_view(request):
    try:
        client_id = request.GET.get("client_id")
        country_code = request.headers.get("X-Country-Code")

        client = ListeClient.objects.filter(id=client_id).first()

        if not client :
            return JsonResponse({'message': "le client n'existe pas"}, status=404)
        
        newsletter_exist = NewsLetter.objects.filter(email=client.email,subscribe="oui").first()

        taux_change = TauxChange.objects.filter(id=2).first()
        taux = taux_change.montant
        
        result = {
            "currency":"DA" if country_code == "DZ" else "EUR",
            "client_id":client.id,
            "nom": client.nom,
            "prenom": client.prenom,
            "email": client.email,
            "birthday": client.date_de_naissance,
            "phone": client.telephone,
            "pemit_date": client.date_de_permis,
            "newsletter": "yes" if newsletter_exist else "no",
            "category":client.categorie_client.name,
            "category_en":client.categorie_client.name_en,
            "category_ar":client.categorie_client.name_ar,
            "solde":float(client.solde) * float(taux) if country_code == "DZ" and client.solde else client.solde,
            "prime_code":client.code_prime,
            "points_total":client.total_points,

        }
        return JsonResponse({'result': result}, status=200)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    

def unsubscribe_newsletter_view(request):
    try:
        email = request.GET.get("email")
        email_exist = NewsLetter.objects.filter(email=email).first()
        
        if email_exist:
            email_exist.subscribe = "non"
            email_exist.save()
            
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    sujet = f"Désabonnement newsletter"
                    expediteur = settings.DEFAULT_FROM_EMAIL
                    html_message = render_to_string('email/newsletter_deconnection_email.html', {
                        "email": email
                    })
                    
                    send_mail(
                        sujet,
                        strip_tags(html_message),
                        expediteur,
                        [email],
                        html_message=html_message,
                        fail_silently=False,
                    )
                    break  
                    
                except Exception as mail_error:
                    if attempt == max_retries - 1:  
                        print(f"Erreur envoi email: {mail_error}")
                    else:
                        time.sleep(2)  
            
            return JsonResponse({'message': "Opération réussie"}, status=200)
        else:
            return JsonResponse({'message': "l'email n'existe pas"}, status=404)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)
    

def create_news_letter(request):
    try:
        email = request.GET.get("email")
        email_exist = NewsLetter.objects.filter(email=email).first()
        if not email_exist : 
            NewsLetter.objects.create(
                        email=email,
                    )
            sujet = f"Enregistrement newsletter"
            expediteur = settings.DEFAULT_FROM_EMAIL

            html_message = render_to_string('email/newsletter_email.html', {
                "email":email
            })
            send_mail(
                sujet,
                strip_tags(html_message),  
                expediteur,
                [email],
                html_message=html_message,
                fail_silently=False,
            )

            return JsonResponse({'message': "Opération réussie"}, status=status.HTTP_201_CREATED)
        elif email_exist and email_exist.subscribe == "non":
            email_exist.subscribe = "oui"
            email_exist.save()
            sujet = f"Enregistrement newsletter"
            expediteur = settings.DEFAULT_FROM_EMAIL

            html_message = render_to_string('email/newsletter_email.html', {
                "email":email
            })
            send_mail(
                sujet,
                strip_tags(html_message),  
                expediteur,
                [email],
                html_message=html_message,
                fail_silently=False,
            )
            return JsonResponse({'message': "Opération réussie"}, status=status.HTTP_201_CREATED)
        else :
            return JsonResponse({'message': "email existe deja"}, status=208)

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

def promotion_hompage(request):
    try:
        now = datetime.now()
        promotion_periode = Promotion.objects.filter(fin_visibilite__gte=now, date_fin__gte=now).first()
        
        if not promotion_periode:
            return JsonResponse({"message": "Aucune promotion en cours."}, status=404)
        if promotion_periode.active_passive == True : 

            date_debut = promotion_periode.date_debut
            date_fin = promotion_periode.date_fin

            # Configurer les locales
            locale.setlocale(locale.LC_TIME, "fr_FR.utf8")
            mois_fr_debut = date_debut.strftime("%B")
            mois_fr_fin = date_fin.strftime("%B")

            locale.setlocale(locale.LC_TIME, "en_US.utf8")
            mois_en_debut = date_debut.strftime("%B")
            mois_en_fin = date_fin.strftime("%B")

            # Mapping manuel pour les mois en arabe
            mois_ar_map = {
                "January": "يناير", "February": "فبراير", "March": "مارس", "April": "أبريل",
                "May": "مايو", "June": "يونيو", "July": "يوليو", "August": "أغسطس",
                "September": "سبتمبر", "October": "أكتوبر", "November": "نوفمبر", "December": "ديسمبر"
            }

            # Traduire les mois en arabe
            mois_ar_debut = mois_ar_map.get(mois_en_debut, mois_fr_debut)
            mois_ar_fin = mois_ar_map.get(mois_en_fin, mois_fr_fin)

            # Construction des textes
            if date_debut.month == date_fin.month and date_debut.year == date_fin.year:
                du_au = f"Du {date_debut.day} au {date_fin.day} {mois_fr_fin} {date_fin.year}"
                du_au_en = f"From {date_debut.day} to {date_fin.day} {mois_en_fin} {date_fin.year}"
                du_au_ar = f"من {date_debut.day} إلى {date_fin.day} {mois_ar_fin} {date_fin.year}"
            else:
                du_au = f"Du {date_debut.day} {mois_fr_debut} au {date_fin.day} {mois_fr_fin} {date_fin.year}"
                du_au_en = f"From {date_debut.day} {mois_en_debut} to {date_fin.day} {mois_en_fin} {date_fin.year}"
                du_au_ar = f"من {date_debut.day} {mois_ar_debut} إلى {date_fin.day} {mois_ar_fin} {date_fin.year}"

            return JsonResponse({
                "text_one": f"⚡ {promotion_periode.name} : jusqu'à -{promotion_periode.reduction}%",
                "text_two": f"{du_au}, profitez d'une remise exceptionnelle de *-{promotion_periode.reduction}%* sur toute notre flotte ! 🚗✨",
                "text_one_en": f"⚡ {promotion_periode.name} : up to -{promotion_periode.reduction}%",
                "text_two_en": f"{du_au_en}, take advantage of an exceptional *-{promotion_periode.reduction}%* discount! 🚗✨",
                "text_one_ar": f"⚡ حتى %{promotion_periode.reduction} : {promotion_periode.name}",
                "text_two_ar": f"{du_au_ar}، استفد من خصم استثنائي بقيمة ٪{promotion_periode.reduction} 🚗✨"
            }, status=200, json_dumps_params={'ensure_ascii': False}) 
        else : 
            return JsonResponse({"text":" "}, status=404, json_dumps_params={'ensure_ascii': False})
    except Exception as e:
        return JsonResponse({"message": f"Erreur inattendue : {str(e)}"}, status=500)

def vip_reduction_view(request):

    try:
        country_code = request.headers.get("X-Country-Code")
        response = vip_reduction(country_code=country_code)
        return JsonResponse({"result" :response}, status=200)

    except json.JSONDecodeError:
        return JsonResponse({"message": "Données JSON invalides."}, status=400)
    except Exception as e:
        return JsonResponse({"message": f"Erreur inattendue : {str(e)}"}, status=500)

def _protection_char(option_code):
    if option_code and "MAX" in option_code:
        return "Maximale"
    if option_code and "STANDART" in option_code:
        return "Standart"
    return "Basique"


@csrf_exempt
@require_http_methods(["POST"])
def livraison_options_email_view(request):
    """Appelé par Odoo (action_set_livre) après la vente d'options / protection à la livraison.
    Envoie un seul mail récapitulatif (même template que add_options_put_view / protection_put_view)."""
    try:
        data = json.loads(request.body)
        livraison = Livraison.objects.filter(id=data.get("livraison_id")).first()
        if not livraison or not livraison.reservation:
            return JsonResponse({"error": "Livraison ou réservation introuvable."}, status=404)
        reservation = livraison.reservation
        if not reservation.email:
            return JsonResponse({"error": "Email client manquant."}, status=400)

        def _prix(cle):
            valeur = float(data.get(cle) or 0)
            return round(valeur, 2) if valeur > 0 else None

        nd_driver_price = _prix("nd_driver_price")
        max_klm_price = _prix("klm_price")
        carburant_price = _prix("carburant_price")
        sb_a_price = _prix("sb_a_price")
        protection_price = _prix("protection_price")

        mode = "protection" if protection_price else "options"
        old_total = float(data.get("old_total") or 0)
        caution_actual = float(data.get("old_caution") or 0)
        new_caution = float(reservation.opt_protection_caution or 0)
        cation_diff = int(caution_actual - new_caution)
        total_supplements = sum(v for v in [nd_driver_price, max_klm_price, carburant_price, sb_a_price, protection_price] if v)

        html_message = render_to_string('email/achat_protection_option_email.html', {
            "id": reservation.id,
            "referance": reservation.name,
            "mobile_one": reservation.lieu_depart.mobile,
            "adresse_one": reservation.lieu_depart.address,
            "mobile_two": reservation.lieu_retour.mobile,
            "adresse_two": reservation.lieu_retour.address,
            'client': reservation.client.nom,
            'client_prenom': reservation.client.prenom,
            'durrée': reservation.duree_dereservation,
            'model_name': reservation.model_name,
            'reste_paye': reservation.reste_payer,
            'caution': reservation.opt_protection_caution,
            "date_depart_char": reservation.date_depart_char,
            "date_retour_char": reservation.date_retour_char,
            "heure_depart_char": reservation.heure_depart_char,
            "heure_retour_char": reservation.heure_retour_char,
            'date_depart': reservation.date_depart_char,
            'heure_depart': reservation.heure_depart_char,
            'date_retoure': reservation.date_retour_char,
            'haure_retour': reservation.heure_retour_char,
            'lieu_depart': reservation.lieu_depart.name,
            'lieu_depart_id': f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
            'lieu_retour': reservation.lieu_retour.name,
            'lieu_retour_id': f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
            'base_url': settings.API_BASE_URL,
            # Avant (état envoyé par Odoo avant les modifications)
            "protection_char": _protection_char(data.get("old_protection_code")),
            "caution_actual": int(caution_actual),
            "old_nd_driver": data.get("old_nd_driver") or None,
            "old_max_klm": data.get("old_klm") or None,
            "old_carburant": data.get("old_carburant") or None,
            "old_sb_a": data.get("old_sb_a") or None,
            "old_sb_b": data.get("old_sb_b") or None,
            "old_sb_c": data.get("old_sb_c") or None,
            # Maintenant (état de la réservation après les modifications)
            "nd_driver": reservation.opt_nd_driver_name,
            "max_klm": reservation.opt_klm_name,
            "carburant": reservation.opt_plein_carburant_name,
            "sb_a": reservation.opt_siege_a_name,
            "sb_b": reservation.opt_siege_b_name,
            "sb_c": reservation.opt_siege_c_name,
            "new_protection_char": _protection_char(reservation.opt_protection.option_code if reservation.opt_protection else None),
            "new_protection_price": protection_price,
            "new_protection_caution": int(new_caution),
            "cation_diff": cation_diff,
            "initial_amount": round(old_total, 2),
            "extra_fees": round(float(reservation.total_reduit_euro or 0) - old_total, 2),
            "total_amount": reservation.total_reduit_euro,
            "deposit_paid": reservation.montant_paye,
            "remaining_balance": reservation.reste_payer,
            "caution_deposer": "oui" if mode == "protection" and livraison.type_caution == "depose" and cation_diff > 0 else "non",
            "mode": mode,
            # badges uniquement sur ce qui a été ajouté à la livraison
            "nd_driver_price": nd_driver_price,
            "max_klm_price": max_klm_price,
            "carburant_price": carburant_price,
            "sb_a_price": sb_a_price,
            "sb_b_price": None,
            "sb_c_price": None,
            "total_supplements": round(total_supplements, 2),
        })

        send_mail(
            f"Confirmation de vos changements sur la  reservation N°= {reservation.name}",
            strip_tags(html_message),
            settings.DEFAULT_FROM_EMAIL,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )
        return JsonResponse({"sent": True}, status=200)
    except Exception as e:
        logger.exception("livraison_options_email_view")
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["PUT"])
def protection_put_view(request):
    try:
        data = json.loads(request.body)
        ref = data.get("ref")
        protection = data.get("protection")
        country_code = request.headers.get("X-Country-Code")

        try:
            resultats = modify_protection_request(
                ref=ref,
                protection=protection,
                country_code=None
            )
            reservation = Reservation.objects.filter(name=ref).first()
            to_day = date.today()

            if reservation.date_heure_debut.date() < to_day :
                return JsonResponse({"message": "modification impossible"}, status=400)

            to_pay_value = resultats.get("to_pay")
            protection_id = resultats.get("protection")

            new_prot_total = resultats.get("new_protection_total")
            new_prot_price = resultats.get("new_protection_price")

            if to_pay_value is not None and to_pay_value > 0:
                request_factory = RequestFactory()
                fake_request = request_factory.post(
                    path="/create-payment-session-protection/",
                    data=json.dumps({
                        "product_name": f"{reservation.name} | Protection {protection}" ,
                        "description": "montant qui sera prélevé pour ajouter cette protection à vôtre location.",
                        "images": [reservation.photo_link] if reservation.photo_link else [],
                        "unit_amount": int(to_pay_value * 100),
                        "quantity": 1,
                        "currency": "eur",
                        "reservation_id": reservation.id,
                        "ref": reservation.name,
                        "protection": protection_id ,
                        "to_pay": int(to_pay_value),
                        "email": reservation.email,
                    }),
                    content_type="application/json"
                )

                payment_session_response = create_payment_session_protection(fake_request)

                if payment_session_response.status_code != 200:
                    return JsonResponse({"message": "Erreur lors de la création de la session de paiement."}, status=500)

                payment_session_data = json.loads(payment_session_response.content)
                session_id = payment_session_data.get("session_id", "")
                payment_url = payment_session_data.get("url", "")

                return JsonResponse({"refund_message": False, "message": "Modification effectuée avec succès.", "session_id": session_id, "payment_url": payment_url}, status=200)

            else:
                historique_options_avant = snapshot_historique_options(reservation)
                old_total = reservation.opt_protection_total
                old_total_reduit = reservation.total_reduit_euro
                protection = Options.objects.get(id=protection_id)
                actual_protection = reservation.opt_protection
                caution_actual = reservation.opt_protection_caution
                reservation.opt_protection = protection 
                reservation.opt_protection_name = protection.name
                reservation.opt_protection_price = float(new_prot_price)
                reservation.opt_protection_total = int(new_prot_total)
                reservation.opt_protection_caution = protection.caution
                reservation.opt_protection_date = date.today()
                reservation.total_reduit_euro += Decimal(new_prot_total) - Decimal(old_total)
                reservation.reste_payer += Decimal(new_prot_total) - Decimal(old_total)
                reservation.save()
                livraison = Livraison.objects.filter(reservation=reservation)
                for lv in livraison:
                    lv.opt_protection_caution = reservation.opt_protection_caution
                    lv.opt_protection = reservation.opt_protection.name if reservation.opt_protection else None
                    lv.save()
                enregistrer_historique_options(reservation, historique_options_avant)

                protection_char = None
                new_protection_char = None

                if actual_protection and "MAX" in actual_protection.option_code:
                    protection_char = "Maximale"
                elif actual_protection and "STANDART" in actual_protection.option_code:
                    protection_char = "Standart"
                else:
                    protection_char = "Basique"

                if "MAX" in reservation.opt_protection.option_code:
                    new_protection_char = "Maximale"
                elif "STANDART" in reservation.opt_protection.option_code:
                    new_protection_char = "Standart"
                else:
                    new_protection_char = "Basique"
                    
                livraison = Livraison.objects.filter(reservation=reservation)
    
                caution_record = GestionCaution.objects.filter(reservation=reservation).first()
    
                if caution_record:
                    to_refund = caution_actual - protection.caution
                    if to_refund > 0:
                        fake_request = RequestFactory().post(
                            "/refund-caution/",
                            data=json.dumps({
                                "caution_id": caution_record.id,
                                "montant_remboursement": to_refund,
                                "changement": "yes"
                            }),
                            content_type="application/json"
                        )
                        refund_response = refund_caution(fake_request)
    
                        try:
                            refund_data = json.loads(refund_response.content)
                            if refund_response.status_code != 200:
                                logger.error(
                                    "Erreur remboursement caution_id=%s : %s",
                                    caution_record.id, refund_data.get("error")
                                )
                        except json.JSONDecodeError:
                            logger.error(
                                "Réponse invalide lors du remboursement caution_id=%s",
                                caution_record.id
                            )
    
                for lv in livraison:
                    lv.opt_protection_caution = protection.caution
                    lv.total_reduit_euro += Decimal(protection.prix * reservation.nbr_jour_reservation) - Decimal(old_total)

    
                sujet = f"Confirmation de vos changements sur la  reservation N°= {reservation.name}"
                expediteur = settings.DEFAULT_FROM_EMAIL
    
                html_message = render_to_string('email/achat_protection_option_email.html', {
                    "id":reservation.id,
                    "referance":reservation.name,
                    "mobile_one":reservation.lieu_depart.mobile,
                    "adresse_one":reservation.lieu_depart.address,
                    "mobile_two":reservation.lieu_retour.mobile,
                    "adresse_two":reservation.lieu_retour.address,
                    'client': reservation.client.nom,
                    'client_prenom':reservation.client.prenom,
                    'durrée':reservation.duree_dereservation,
                    'model_name':reservation.model_name,
                    'reste_paye':reservation.reste_payer,
                    'caution':reservation.opt_protection_caution,
                    "date_depart_char" : reservation.date_depart_char,
                    "date_retour_char" : reservation.date_retour_char,
                    "heure_depart_char" : reservation.heure_depart_char,
                    "heure_retour_char" : reservation.heure_retour_char,
                    'date_depart':reservation.date_depart_char,
                    'heure_depart':reservation.heure_depart_char,
                    'date_retoure':reservation.date_retour_char,
                    'haure_retour':reservation.heure_retour_char,
                    'lieu_depart':reservation.lieu_depart.name,
                    'lieu_depart_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
                    'lieu_retour':reservation.lieu_retour.name,
                    'lieu_retour_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
                    'base_url': settings.API_BASE_URL,
                    "protection_char": protection_char,
                    "caution_actual": caution_actual,
                    "nd_driver": reservation.opt_nd_driver_name, 
                    "max_klm": reservation.opt_klm_name,
                    "carburant": reservation.opt_plein_carburant_name,
                    "sb_a": reservation.opt_siege_a_name,
                    "sb_b": reservation.opt_siege_b_name,
                    "sb_c": reservation.opt_siege_c_name,
                    "old_nd_driver": reservation.opt_nd_driver_name,
                    "old_max_klm": reservation.opt_klm_name,
                    "old_carburant": reservation.opt_plein_carburant_name,
                    "old_sb_a": reservation.opt_siege_a_name,
                    "old_sb_b": reservation.opt_siege_b_name,
                    "old_sb_c": reservation.opt_siege_c_name,
                    "new_protection_char": new_protection_char,
                    "new_protection_price": reservation.opt_protection_total,
                    "new_protection_caution": reservation.opt_protection_caution,
                    "cation_diff": int(caution_actual) - int(reservation.opt_protection_caution),
                    "initial_amount": old_total_reduit,
                    "extra_fees": reservation.opt_protection_total,
                    "total_amount": reservation.total_reduit_euro,
                    "deposit_paid": reservation.montant_paye,
                    "remaining_balance": reservation.reste_payer,
                    "caution_deposer": "oui" if reservation.type_caution == "depose" else "non",
                    "mode": "protection",
                    # en mode protection les options ne sont pas facturees -> aucun badge
                    "nd_driver_price": None,
                    "max_klm_price": None,
                    "carburant_price": None,
                    "sb_a_price": None,
                    "sb_b_price": None,
                    "sb_c_price": None,
                    "total_supplements": reservation.opt_protection_total,
    
                })
    
                send_mail(
                    sujet,
                    strip_tags(html_message),  
                    expediteur,
                    [reservation.email],
                    html_message=html_message,
                    fail_silently=False,
                )

                return JsonResponse({"message": "Modification effectuée avec succès.."}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})

    except json.JSONDecodeError:
        return JsonResponse({"error": "Données JSON invalides."}, status=400)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

@csrf_exempt
def create_payment_session_protection(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "Only POST requests are allowed"}, status=405)

        data = json.loads(request.body)
        product_name = data.get("product_name")
        description = data.get("description")
        images = data.get("images", [])
        unit_amount = data.get("unit_amount")
        quantity = data.get("quantity")
        currency = data.get("currency", "eur")
        reservation_id = data.get("reservation_id")
        protection_id = data.get("protection")
        to_pay = data.get("to_pay")
        customer_email = data.get("email")
        ref = data.get("ref")

        if not all([product_name, description, unit_amount, quantity]):
            return JsonResponse({"error": "Missing required fields"}, status=400)

        unit_amount = int(unit_amount)
        quantity = int(quantity)

        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": currency,
                        "product_data": {
                            "name": product_name,
                            "description": description,
                            "images": images,
                        },
                        "unit_amount": unit_amount,
                    },
                    "quantity": quantity,
                },
            ],
            mode="payment",
            success_url= f"{settings.SITE_BASE_URL}/manage?email={customer_email}&reference={ref}",
            cancel_url=f"{settings.SITE_BASE_URL}/manage?email={customer_email}&reference={ref}",
            customer_email=customer_email,
            metadata={
                "reservation_id": str(reservation_id),
                "to_pay": str(to_pay), 
                "protection_id": str(protection_id),
                "type": "protection",
            }
        )

        return JsonResponse({"session_id": checkout_session.id, "url": checkout_session.url}, status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)

    
def protection_request_view(request):

    ref = request.GET.get("ref")
    protection = request.GET.get("protection")
    country_code = request.headers.get("X-Country-Code")

    if not ref or not protection:
        return JsonResponse({"error": "Les paramètres 'ref' et 'protection' sont requis."}, status=400)

    try:
        resultats = modify_protection_request(
            ref=ref,
            protection=protection,
            country_code=country_code
        )
        return JsonResponse({"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})


def get_all_categories(request):
    categories = CategorieClient.objects.all()
    
    categories_list = []

    for cat in categories:
        category_data = {
            "id": cat.id,
            "name": cat.name,
            "name_en": cat.name_en,
            "name_ar": cat.name_ar,
            "du_pts": cat.du_pts,
            "au_pts": cat.au_pts if cat.au_pts < 10000 else "+∞",
            "reduction": cat.reduction,
        }

        # Options FR
        options_fr = [
            f"Réduction de {cat.reduction}%" if cat.reduction > 0 else None,
            cat.option_one.name if cat.option_one else None,
            cat.option_two.name if cat.option_two else None,
            cat.option_three.name if cat.option_three else None,
            cat.option_four.name if cat.option_four else None,
            cat.option_five.name if cat.option_five else None,
            cat.option_six.name if cat.option_six else None,
            cat.option_seven.name if cat.option_seven else None,
            cat.option_eight.name if cat.option_eight else None,
            cat.option_nine.name if cat.option_nine else None,
            cat.option_ten.name if cat.option_ten else None,
        ]
        options_fr = [opt for opt in options_fr if opt is not None]
        options_fr = list(dict.fromkeys(options_fr))
        options_fr = [
            "Assurance protection Maximale offerte" if opt.strip().lower() == "maximale" else opt
            for opt in options_fr
        ]

        # Options EN
        options_en = [
            f"{cat.reduction}% discount" if cat.reduction > 0 else None,
            cat.option_one.name_en if cat.option_one else None,
            cat.option_two.name_en if cat.option_two else None,
            cat.option_three.name_en if cat.option_three else None,
            cat.option_four.name_en if cat.option_four else None,
            cat.option_five.name_en if cat.option_five else None,
            cat.option_six.name_en if cat.option_six else None,
            cat.option_seven.name_en if cat.option_seven else None,
            cat.option_eight.name_en if cat.option_eight else None,
            cat.option_nine.name_en if cat.option_nine else None,
            cat.option_ten.name_en if cat.option_ten else None,
        ]
        options_en = [opt for opt in options_en if opt is not None]
        options_en = list(dict.fromkeys(options_en))
        options_en = [
            "Free Maximal Protection Insurance" if opt.strip().lower() == "maximum" else opt
            for opt in options_en
        ]

        # Options AR
        options_ar = [
            f"خصم %{cat.reduction}" if cat.reduction > 0 else None,
            cat.option_one.name_ar if cat.option_one else None,
            cat.option_two.name_ar if cat.option_two else None,
            cat.option_three.name_ar if cat.option_three else None,
            cat.option_four.name_ar if cat.option_four else None,
            cat.option_five.name_ar if cat.option_five else None,
            cat.option_six.name_ar if cat.option_six else None,
            cat.option_seven.name_ar if cat.option_seven else None,
            cat.option_eight.name_ar if cat.option_eight else None,
            cat.option_nine.name_ar if cat.option_nine else None,
            cat.option_ten.name_ar if cat.option_ten else None,
        ]
        options_ar = [opt for opt in options_ar if opt is not None]
        options_ar = list(dict.fromkeys(options_ar))
        options_ar = [
            "تأمين حماية قصوى مجاني" if "الحد الأقصى" in opt.replace("الاقصى", "الأقصى").strip() else opt
            for opt in options_ar
        ]

        # Si on a au moins une option dans une des langues
        if options_fr or options_en or options_ar:
            category_data["option"] = {
                "fr": options_fr,
                "en": options_en,
                "ar": options_ar
            }

        categories_list.append(category_data)

    return JsonResponse({"categories": categories_list}, safe=False, json_dumps_params={'ensure_ascii': False})

@csrf_exempt
def ajouter_liste_attente(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            
            client_id = data.get('client_id')
            if client_id == "":
                client_id = None
            client = None 
            if client_id is not None: 
                try:
                    client = ListeClient.objects.get(id=client_id)
                except ObjectDoesNotExist:
                    return JsonResponse({'status': 'error', 'message': 'Client non trouvé'}, status=404)
            else : 
                full_name = data.get('full_name')
                email = data.get('email')
                phone = data.get('phone')

            car_model_id = data.get('car_model_id')
            if car_model_id == "":
                car_model_id = None
            lieu_depart_id = data.get('lieu_depart_id')
            lieu_retour_id = data.get('lieu_retour_id')
            date_depart = data.get('date_depart')
            date_retour = data.get('date_retour')
            heure_debut = data.get('heure_debut')
            heure_fin = data.get('heure_fin')


            try:
                if car_model_id is not None:
                    car_model = Modele.objects.get(id=car_model_id)
                else:
                    car_model = None
                lieu_depart = Lieux.objects.get(id=lieu_depart_id)
                lieu_retour = Lieux.objects.get(id=lieu_retour_id)
            except ObjectDoesNotExist:
                return JsonResponse({'status': 'error', 'message': 'Modèle ou lieu non trouvé'}, status=404)
            
            def generate_unique_name():
                while True:
                    code = str(random.randint(1000, 9999))
                    if not ListeAttente.objects.filter(name=code).exists():
                        return code

            nouvelle_liste_attente = ListeAttente(
                name=generate_unique_name(),
                client=client,
                full_name=f"{client.nom} {client.prenom}" if client is not None else full_name ,
                email=client.email if client is not None else email,
                phone_number=client.telephone if client is not None else phone,
                car_model=car_model,
                lieu_depart=lieu_depart,
                date_depart=date_depart,
                lieu_retour=lieu_retour,
                date_retour=date_retour,
                heure_debut=heure_debut,
                heure_fin=heure_fin
            )

            nouvelle_liste_attente.save()

            return JsonResponse({'status': 'success', 'message': 'Enregistrement ajouté avec succès'}, status=201)

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

    else:
        return JsonResponse({'status': 'error', 'message': 'Méthode non autorisée'}, status=405)

@csrf_exempt
def parametres_client_put_view(request):
    """
    Modifie les réglages du client (app mobile). Le front peut envoyer un seul champ.
    Body JSON : client_id (obligatoire) + un ou plusieurs de :
    notif_reservation_paiement, notif_rappels, notif_offres (bool), langue_app, pays (code ISO 2 lettres : 'DZ', 'FR'...).
    """
    if request.method not in ('PUT', 'PATCH'):
        return JsonResponse({"status": "error", "message": "Seules les requêtes PUT sont autorisées."}, status=405)

    try:
        data = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"status": "error", "message": "JSON invalide."}, status=400)

    if not isinstance(data, dict):
        return JsonResponse({"status": "error", "message": "JSON invalide."}, status=400)

    client_id = data.get('client_id')
    if not client_id:
        return JsonResponse({"status": "error", "message": "client_id est requis."}, status=400)

    try:
        client = ListeClient.objects.filter(id=int(client_id)).first()
    except (TypeError, ValueError):
        client = None
    if not client:
        return JsonResponse({"status": "error", "message": "Client introuvable."}, status=400)

    champs_autorises = ['notif_reservation_paiement', 'notif_rappels', 'notif_offres', 'langue_app', 'pays']

    champs_inconnus = []
    for cle in data.keys():
        if cle != 'client_id' and cle not in champs_autorises:
            champs_inconnus.append(cle)
    if champs_inconnus:
        return JsonResponse({"status": "error", "message": f"Champ(s) inconnu(s) : {', '.join(champs_inconnus)}."}, status=400)

    champs_a_modifier = []

    for champ in ['notif_reservation_paiement', 'notif_rappels', 'notif_offres']:
        if champ in data:
            valeur = data.get(champ)
            if not isinstance(valeur, bool):
                return JsonResponse({"status": "error", "message": f"{champ} doit être true ou false."}, status=400)
            setattr(client, champ, valeur)
            champs_a_modifier.append(champ)

    if 'langue_app' in data:
        langue = data.get('langue_app')
        langues_valides = [code for code, label in ListeClient.LANGUES_APP]
        if langue not in langues_valides:
            return JsonResponse({"status": "error", "message": f"langue_app invalide. Valeurs possibles : {', '.join(langues_valides)}."}, status=400)
        client.langue_app = langue
        champs_a_modifier.append('langue_app')

    pays_obj = None
    if 'pays' in data:
        code_pays = data.get('pays')
        if code_pays is None or code_pays == "":
            client.pays = None
        else:
            if not isinstance(code_pays, str):
                return JsonResponse({"status": "error", "message": "pays invalide (code à 2 lettres attendu, ex. DZ)."}, status=400)
            code_pays = code_pays.strip().upper()
            if code_pays in PAYS_INTERDITS:
                return JsonResponse({"status": "error", "message": "Ce pays n'est pas autorisé."}, status=400)
            pays_obj = ResCountry.objects.filter(code=code_pays).first()
            if not pays_obj:
                return JsonResponse({"status": "error", "message": f"Pays inconnu : {code_pays}."}, status=400)
            client.pays = pays_obj
        champs_a_modifier.append('pays')

    if not champs_a_modifier:
        return JsonResponse({"status": "error", "message": "Aucun paramètre à modifier."}, status=400)

    try:
        client.save(update_fields=champs_a_modifier)
    except Exception as e:
        print(f"[PARAMETRES CLIENT] erreur client {client.id} : {e}")
        return JsonResponse({"status": "error", "message": "Erreur lors de l'enregistrement."}, status=500)

    return JsonResponse({
        "status": "ok",
        "parametres": {
            "notif_reservation_paiement": client.notif_reservation_paiement,
            "notif_rappels": client.notif_rappels,
            "notif_offres": client.notif_offres,
            "langue_app": client.langue_app,
            "pays": client.pays.code if client.pays_id else None,
        }
    }, status=200)

@cache_page(300)
def sujets_contact_view(request):
    if request.method != 'GET':
        return JsonResponse({"message": "Seules les requêtes GET sont autorisées."}, status=405)

    sujets = SujetContact.objects.filter(active=True).order_by('sequence', 'id')

    resultat = []
    for sujet in sujets:
        resultat.append({
            "id": sujet.id,
            "nom": sujet.name,
            "description": sujet.description or "",
            "icone": sujet.icone,
        })

    return JsonResponse(resultat, safe=False, status=200)

@csrf_exempt
def create_contact_message(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body.decode('utf-8'))
            nom_complet = data.get('nom_complet')
            email = data.get('email')
            message_text = data.get('message') 
            client_id = data.get('client_id')
            sujet_id = data.get('sujet_id')
            telephone = data.get('telephone') or None

            if not nom_complet or not email or not message_text : 
                return JsonResponse({"created": False, "message": "les champs nom_complet et email et message_text sont requis."}, status=405)


            name = str(random.randint(1000, 9999))

            create_date = datetime.now()
            if client_id : 
                client = ListeClient.objects.filter(id=client_id).first()
            else : 
                client = None

            # Sujet choisi : ignoré (NULL) s'il est absent, inexistant ou inactif
            sujet = None
            if sujet_id :
                try:
                    sujet = SujetContact.objects.filter(id=int(sujet_id), active=True).first()
                except (TypeError, ValueError):
                    sujet = None

            ContactMessage.objects.create(
                name=name,
                nom_complet=nom_complet,
                email=email,
                message=message_text, 
                client=client,
                create_date=create_date,
                sujet=sujet,
                telephone=telephone,
            )

            # Envoi du message de contact par mail (non bloquant)
            try:
                from django.utils.html import escape as html_escape

                corps_contact = (
                    f"Nouveau message de contact ({name})\n\n"
                    f"Sujet : {sujet.name if sujet else '-'}\n"
                    f"Nom et prénom : {nom_complet}\n"
                    f"E-mail : {email}\n"
                    f"Téléphone : {telephone or '-'}\n\n"
                    f"Message :\n{message_text}\n"
                )

                nom_html = html_escape(nom_complet)
                email_html = html_escape(email)
                message_html = html_escape(message_text).replace("\n", "<br>")
                date_html = create_date.strftime("%d/%m/%Y à %H:%M")
                sujet_html = html_escape(sujet.name) if sujet else "-"
                telephone_html = html_escape(telephone) if telephone else "-"

                html_contact = f"""
<div style="background-color:#f4f5f7;padding:30px 10px;font-family:Arial,Helvetica,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;background-color:#ffffff;border-radius:10px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.08);">
    <tr>
      <td style="background-color:#1f2a44;padding:22px 30px;">
        <div style="color:#ffffff;font-size:20px;font-weight:bold;letter-spacing:1px;">SAFAR EL AMIR</div>
        <div style="color:#f39c12;font-size:14px;margin-top:4px;">Nouveau message de contact</div>
      </td>
    </tr>
    <tr>
      <td style="padding:25px 30px 10px 30px;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:14px;color:#333333;">
          <tr>
            <td style="padding:8px 0;color:#888888;width:130px;">Référence</td>
            <td style="padding:8px 0;font-weight:bold;">#{name}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#888888;">Date</td>
            <td style="padding:8px 0;">{date_html}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#888888;">Sujet</td>
            <td style="padding:8px 0;font-weight:bold;">{sujet_html}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#888888;">Nom et prénom</td>
            <td style="padding:8px 0;font-weight:bold;">{nom_html}</td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#888888;">E-mail</td>
            <td style="padding:8px 0;"><a href="mailto:{email_html}" style="color:#2d6cdf;text-decoration:none;">{email_html}</a></td>
          </tr>
          <tr>
            <td style="padding:8px 0;color:#888888;">Téléphone</td>
            <td style="padding:8px 0;">{telephone_html}</td>
          </tr>
        </table>
      </td>
    </tr>
    <tr>
      <td style="padding:10px 30px 25px 30px;">
        <div style="font-size:13px;color:#888888;margin-bottom:8px;">Message</div>
        <div style="background-color:#f8f9fb;border-left:4px solid #f39c12;border-radius:6px;padding:15px 18px;font-size:14px;line-height:1.6;color:#333333;word-break:break-word;">{message_html}</div>
      </td>
    </tr>
    <tr>
      <td style="padding:0 30px 25px 30px;">
        <a href="mailto:{email_html}" style="display:inline-block;background-color:#f39c12;color:#ffffff;text-decoration:none;font-size:14px;font-weight:bold;padding:10px 22px;border-radius:6px;">Répondre au client</a>
      </td>
    </tr>
    <tr>
      <td style="background-color:#f4f5f7;padding:12px 30px;font-size:11px;color:#999999;text-align:center;">
        Message envoyé depuis le formulaire de contact du site safarelamir.com
      </td>
    </tr>
  </table>
</div>
"""

                send_mail(
                    f"SAFAR EL AMIR - Message de contact : {nom_complet}",
                    corps_contact,
                    settings.DEFAULT_FROM_EMAIL,
                    ["reservation@safarelamir.com"],
                    html_message=html_contact,
                    fail_silently=False,
                )
            except Exception as e_mail:
                print(f"[CONTACT MAIL ECHEC] {type(e_mail).__name__}: {e_mail}")

            return JsonResponse({'message': "Opération réussie"}, status=status.HTTP_201_CREATED)

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    return JsonResponse({"created": False, "message": "Seules les requêtes POST sont autorisées."}, status=405)
        
@csrf_exempt
def create_account_view(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body.decode('utf-8'))
            email = data.get('email')
            nom = data.get('nom')
            prenom = data.get('prenom')
            phone = data.get('phone')
            birthday = data.get('birthday')
            permis_date = data.get('permis_date')

            if not all([email, nom, prenom, phone, birthday, permis_date]):
                return JsonResponse({"created": False, "message": "Tous les champs sont requis."}, status=400)

            response = create_account(email, nom, prenom, phone, birthday, permis_date)
            return JsonResponse(response, status=200 if response["created"] else 400)

        except json.JSONDecodeError:
            return JsonResponse({"created": False, "message": "Données JSON invalides."}, status=400)
        except Exception as e:
            return JsonResponse({"created": False, "message": f"Erreur inattendue : {str(e)}"}, status=500)

    return JsonResponse({"created": False, "message": "Seules les requêtes POST sont autorisées."}, status=405)


def verify_and_edit(ref, lieu_depart, lieu_retour, date_depart, heure_depart, date_retour, heure_retour, country_code):
    try:
        ma_reservation = Reservation.objects.filter(name=ref).first()
        if not ma_reservation:
            return {"message": "Réservation non trouvée."}
        date_depart_heure = datetime.strptime(f"{date_depart} {heure_depart}", '%Y-%m-%d %H:%M')
        date_retour_heure = datetime.strptime(f"{date_retour} {heure_retour}", '%Y-%m-%d %H:%M')
        date_depart_heure += timedelta(hours=1)
        date_retour_heure += timedelta(hours=1)

        verify_value = verify_and_calculate(
            ref,
            lieu_depart,
            lieu_retour,
            date_depart,
            heure_depart,
            date_retour,
            heure_retour,
            country_code,
        )
        lieu_depart_obj = Lieux.objects.filter(id=lieu_depart).first()
        ma_reservation = Reservation.objects.filter(name=ref).first()
        get_vehicule_id = ma_reservation.vehicule.numero
        vehicule = Vehicule.objects.get(numero=get_vehicule_id)
        vehicle_reservations = Reservation.objects.filter(vehicule=vehicule)
        is_available = True
        diff = 0

        for reservation in vehicle_reservations:
            if (date_depart_heure < reservation.date_heure_fin and date_retour_heure > reservation.date_heure_debut and ref != ma_reservation.name):
                is_available = False
                break
        if is_available == True :
            get_total = ma_reservation.total_reduit_euro
            get_options_total = ma_reservation.options_total
            get_status = ma_reservation.status
            get_reservation_satus = ma_reservation.etat_reservation
            if get_status != "confirmee" or get_reservation_satus != 'reserve' :
                return {"modified":"no","message": "Réservation mise à jour avec succès."}
        if verify_value and verify_value[0].get('is_available') == "yes":
            date_depart = datetime.strptime(date_depart, "%Y-%m-%d").date()
            date_retour = datetime.strptime(date_retour, "%Y-%m-%d").date()
            total_days = (date_retour - date_depart).days
            tarifs = Tarifs.objects.filter(
                Q(modele = ma_reservation.modele)&
                Q(zone = lieu_depart_obj.zone)&
                Q(nbr_de__lte=total_days) & Q(nbr_au__gte=total_days) & (
                    Q(date_depart_one__lte=date_depart, date_fin_one__gte=date_retour) |
                    Q(date_depart_two__lte=date_depart, date_fin_two__gte=date_retour) |
                    Q(date_depart_three__lte=date_depart, date_fin_three__gte=date_retour) |
                    Q(date_depart_four__lte=date_depart, date_fin_four__gte=date_retour)
                )
            )
            for tarif in tarifs:
                total = 0
                prix_unitaire = 0
                frais_dossier_prix = 0
                nbr_jour = 0
                frais_livraison_prix = 0
                supplement_prix = 0
                retard_prix = 0

                if total > 0:
                    if tarif.date_depart_one and tarif.date_fin_one:
                        if date_depart <= tarif.date_fin_one and date_retour >= tarif.date_depart_one:
                            overlap_start = max(date_depart, tarif.date_depart_one)
                            overlap_end = min(date_retour, tarif.date_fin_one)
                            overlap_days = (overlap_end - overlap_start).days
                            if overlap_days > 0:
                                total += overlap_days * tarif.prix
                                prix_unitaire = tarif.prix
                    if tarif.date_depart_two and tarif.date_fin_two:
                        if date_depart <= tarif.date_fin_two and date_retour >= tarif.date_depart_two:
                            overlap_start = max(date_depart, tarif.date_depart_two)
                            overlap_end = min(date_retour, tarif.date_fin_two)
                            overlap_days = (overlap_end - overlap_start).days
                            if overlap_days > 0:
                                total += overlap_days * tarif.prix
                                prix_unitaire = tarif.prix
                    if tarif.date_depart_three and tarif.date_fin_three:
                        if date_depart <= tarif.date_fin_three and date_retour >= tarif.date_depart_three:
                            overlap_start = max(date_depart, tarif.date_depart_three)
                            overlap_end = min(date_retour, tarif.date_fin_three)
                            overlap_days = (overlap_end - overlap_start).days
                            if overlap_days > 0:
                                total += overlap_days * tarif.prix
                                prix_unitaire = tarif.prix
                    if tarif.date_depart_four and tarif.date_fin_four:
                        if date_depart <= tarif.date_fin_four and date_retour >= tarif.date_depart_four:
                            overlap_start = max(date_depart, tarif.date_depart_four)
                            overlap_end = min(date_retour, tarif.date_fin_four)
                            overlap_days = (overlap_end - overlap_start).days
                            if overlap_days > 0:
                                total += overlap_days * tarif.prix
                                prix_unitaire = tarif.prix
                    
                    frais_dossier = Options.objects.filter(option_code="FRAIS_DOSSIER", zone= lieu_depart_obj.zone).first()
                    if frais_dossier:
                        total += frais_dossier.prix
                        frais_dossier_prix = frais_dossier.prix
                    
                    frais_livraison = FraisLivraison.objects.filter(depart_id=lieu_depart, retour_id=lieu_retour)
                    if frais_livraison :
                        for frais in frais_livraison:
                            total += frais.montant if frais else 0
                    else :
                        trajets = list(FraisLivraison.objects.all().values('depart_id', 'retour_id', 'montant'))
                        chemins_possibles = [(lieu_depart, 0, set())]  # (position, total, lieux_visités)

                        meilleur_cout = None

                        while chemins_possibles:
                            pos, cout, visites = chemins_possibles.pop()
                            visites = visites | {pos}

                            for t in trajets:
                                if t['depart_id'] == pos and t['retour_id'] not in visites:
                                    nouveau_cout = cout + (t['montant'] or 0)
                                    if t['retour_id'] == lieu_retour:
                                        if meilleur_cout is None or nouveau_cout < meilleur_cout:
                                            meilleur_cout = nouveau_cout
                                    else:
                                        chemins_possibles.append((t['retour_id'], nouveau_cout, visites))

                        total += (meilleur_cout or 0)    
                        frais_livraison_prix = (meilleur_cout or 0) 
                    supplements = Supplement.objects.filter(
                        Q(heure_debut__lte=heure_depart, heure_fin__gte=heure_depart) |
                        Q(heure_debut__lte=heure_retour, heure_fin__gte=heure_retour)
                    )
                    for supplement in supplements:
                        total += supplement.montant if supplement else 0
                        supplement_prix += supplement.montant if supplement else 0
                    supplements = Supplement.objects.filter(
                        Q(valeur__gt=0)
                    )
                    for supplement in supplements:
                        start_hour = float(heure_depart[:2]) + float(heure_depart[3:])/60
                        end_hour = float(heure_retour[:2]) + float(heure_retour[3:])/60
                        duration = end_hour - start_hour
                        if duration > supplement.reatrd:
                            total += (prix_unitaire * supplement.valeur) / 100
                            retard_prix = (prix_unitaire * supplement.valeur) / 100
                
                    prix_par_jour = total / total_days if total_days > 0 else 0
                    total_ = get_options_total + total
            return {"modified":"yes","message": "Réservation mise à jour avec succès.", "session_id": "", "payment_url": "payment_url"}
        else:
            return {"modified":"no","message": "Les modifications ne peuvent pas être effectuées : véhicule non disponible."}
    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}
    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}
    

@transaction.atomic
def verify_and_do(ref, lieu_depart, lieu_retour, date_depart, heure_depart, date_retour, heure_retour, backoffice, did_by, payment, amount__paid, auteur_did_by=None):
    
    try:
        verify_value = verify_and_calculate(
            ref,
            lieu_depart,
            lieu_retour,
            date_depart,
            heure_depart,
            date_retour,
            heure_retour,
            None,
            backoffice
        )
        
        if not verify_value[0].get('is_available') or not verify_value[0].get('old_total') or not verify_value[0].get('new_total'):
            return {"success": "no"}
        
        
        user = Users.objects.get(id=did_by)
        old_total = verify_value[0].get('old_total') 
        new_total = verify_value[0].get('new_total')
        payment_required = verify_value[0].get('payment_required') 
        refund = verify_value[0].get('refund')
        refund_amount = verify_value[0].get('refund_amount')
        current_total_days = verify_value[0].get('current_total_days')
        current_klm_limit = verify_value[0].get('current_klm_limit')
        new_total_days = verify_value[0].get('new_total_days')
        new_klm_limit = verify_value[0].get('new_klm_limit')
        diff_days = verify_value[0].get('diff_days')
        diff_klm_limit = verify_value[0].get('diff_klm_limit')
        frais = verify_value[0].get('frais')
        amount_paid = verify_value[0].get('amount_paid')
        remaining_to_pay = verify_value[0].get('remaining_to_pay')
        credit = verify_value[0].get('credit')
        credit_amount = verify_value[0].get('credit_amount')

        reservation_obj = Reservation.objects.get(name=ref)
        historique_avant = snapshot_historique_reservation(reservation_obj)
        lieu_depart_obj = Lieux.objects.get(id=lieu_depart)
        lieu_retour_obj = Lieux.objects.get(id=lieu_retour)
        date_depart_obj = datetime.strptime(date_depart, "%Y-%m-%d" if '-' in date_depart else "%d/%m/%Y").date()
        heure_depart_obj = datetime.strptime(heure_depart, "%H:%M").time()
        date_retour_obj = datetime.strptime(date_retour, "%Y-%m-%d" if '-' in date_retour else "%d/%m/%Y").date()
        heure_retour_obj = datetime.strptime(heure_retour, "%H:%M").time()

        manager_email = None 

        if reservation_obj.zone.id == 1:
            manager_email = "mohamed.bakhai@safarelamir.com"    
        elif reservation_obj.zone.id == 2:
            manager_email = "farid.kara@safarelamir.com"
        elif reservation_obj.zone.id == 3:
            manager_email = "karim.h@safarelamir.com"    
        elif reservation_obj.zone.id == 16:
            manager_email = "sidahmed.derkaoui@safarelamir.com"  
        else:
            manager_email = ""


        date_retour_befor = reservation_obj.date_retour_char
        heure_retour_befor = reservation_obj.heure_retour_char

        diff_prix = float(new_total) - float(old_total)
        session_id = None
        payment_url = None
        anciennes_dates = reservation_obj.du_au 
        prolongation_id = None
        retour_avance_id = None

        taux_change = TauxChange.objects.get(id=2)
        taux = taux_change.montant
        klm_diff = 0

        if verify_value and verify_value[0].get('is_available') == "yes":
            if backoffice == "yes" or (payment != "yes" and payment_required != "yes"):
                if amount_paid > 0 and diff_days > 0:
                    if new_klm_limit != reservation_obj.kilometrage_autorise:
                        reservation_obj.kilometrage_autorise = new_klm_limit
                        reservation_obj.save()
                if diff_prix < 0:
                    if refund == "yes":
                        if new_klm_limit != reservation_obj.kilometrage_autorise:
                            reservation_obj.kilometrage_autorise = new_klm_limit
                            reservation_obj.save()
                        refund_obj = RefundTable.objects.create(
                            reservation=reservation_obj,
                            amount=refund_amount,
                            status="en_attent",
                            date= None,
                            action_date = datetime.now(),
                            note = "Changement des dates"
                        )
                        refund_obj.save()

                    else:
                        new_total = old_total
                        diff_prix = 0


                if (reservation_obj.date_heure_debut != datetime.combine(date_depart_obj, heure_depart_obj)) or (reservation_obj.date_heure_fin != datetime.combine(date_retour_obj, heure_retour_obj)):
                    nouvelle_date_heure_fin = datetime.combine(date_retour_obj, heure_retour_obj)
                    lvs = Livraison.objects.filter(reservation=reservation_obj)

                    if nouvelle_date_heure_fin > reservation_obj.date_heure_fin:
                        prolongation_obj = Prolongation.objects.create(
                            reservation=reservation_obj,
                            date_heure_debut=datetime.combine(date_depart_obj, heure_depart_obj),
                            date_heure_fin=datetime.combine(date_retour_obj, heure_retour_obj),
                            lieu_depart=lieu_depart_obj,
                            lieu_retour=lieu_retour_obj,
                            total_prolongation= diff_prix,
                            prix_prolongation_devise = diff_prix,
                            date_du_au = anciennes_dates,
                            date_du_au_new = f"{date_depart_obj} {heure_depart} → {date_retour_obj} {heure_retour}",
                            date_prolongation = datetime.now(),
                            effectuer_par = user if user else None 
                        )
                        prolongation_id = prolongation_obj.id
                        reservation_obj.total_prolone = diff_prix if not reservation_obj.total_prolone else float(reservation_obj.total_prolone) + float(diff_prix)
                        reservation_obj.total_reduit_euro = new_total
                        # total_afficher (bail initial) n'est plus modifié : la prolongation va dans total_prolongations
                        if diff_prix > 0:
                            reservation_obj.total_prolongations = Decimal(str(diff_prix)) if not reservation_obj.total_prolongations else reservation_obj.total_prolongations + Decimal(str(diff_prix))
                        reservation_obj.reste_payer = diff_prix if not reservation_obj.reste_payer else float(reservation_obj.reste_payer) + float(diff_prix)
                        if date_depart_obj < datetime.now().date():
                            sujet_prologation_after = "SAFAR EL AMIR - Prolongation confirmé"
                            expediteur_prologation_after = settings.DEFAULT_FROM_EMAIL

                            html_message_prologation_after = render_to_string('email/prolongation_accorde_email.html', {
                                "client_name": reservation_obj.client.name,
                                "ref": reservation_obj.name,
                                "return_date": date_retour_obj.strftime('%d/%m/%Y'),
                                "heure_retour": heure_retour,
                                "pickup_date": date_depart_obj.strftime('%d/%m/%Y'),
                                "heure_pickup": heure_depart,
                                "date_retour_befor": date_retour_befor,
                                "heure_retour_befor": heure_retour_befor,
                                "pickup_place": reservation_obj.lieu_depart.name,
                                "return_place": lieu_retour_obj.name,
                                "current_total_days": current_total_days,
                                "diff_days": diff_days,
                                "new_total_days": new_total_days,
                                "old_total": round(old_total, 2),
                                "new_total": round(frais, 2),
                                "new_total_last": round(new_total, 2),
                                "credit_amount": round(credit_amount, 2),

                            })

                            send_mail_historique(reservation_obj.id, "prolongation_accordee", 
                                sujet_prologation_after,
                                strip_tags(html_message_prologation_after),  
                                expediteur_prologation_after,
                                [e for e in [reservation_obj.email, "reservation@safarelamir.com", manager_email] if e],
                                html_message=html_message_prologation_after,
                                fail_silently=False,
                            )
                            
                        else:
                            sujet_update = f"SAFAR EL AMIR - Reservation : {reservation_obj.name} - Confirmation de Mise à jour de votre réservation"
                            expediteur_update = settings.DEFAULT_FROM_EMAIL

                            html_message_update = render_to_string('email/update_reservation_befor_email.html', {
                                "client_name": reservation_obj.client.name,
                                "ref": reservation_obj.name,
                                "return_date": date_retour_obj.strftime('%d/%m/%Y'),
                                "heure_retour": heure_retour,
                                "pickup_date": date_depart_obj.strftime('%d/%m/%Y'),
                                "heure_pickup": heure_depart,
                                "date_retour_befor": date_retour_befor,
                                "heure_retour_befor": heure_retour_befor,
                                "pickup_place": reservation_obj.lieu_depart.name,
                                "address_pickup": reservation_obj.lieu_depart.address,
                                "address_pickup_mobile": reservation_obj.lieu_depart.mobile,
                                "pickup_address_url":f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation_obj.lieu_depart.id}",
                                "return_place": lieu_retour_obj.name,
                                "address_return":reservation_obj.lieu_retour.address,
                                "address_return_mobile": reservation_obj.lieu_retour.mobile,
                                "retur_address_url":f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation_obj.lieu_retour.id}",
                                "current_total_days": current_total_days,
                                "diff_days": diff_days,
                                "new_total_days": new_total_days,
                                "old_total": round(old_total, 2),
                                "new_total": round(frais, 2),
                                "new_total_last": round(new_total, 2),
                                "montant_payer": round(amount_paid, 2) if not amount_paid or amount_paid == 0 else round(Decimal(amount_paid) + Decimal(amount__paid), 2),
                                "credit_amount": round(credit_amount, 2),
                                "remaining_to_pay": round(remaining_to_pay, 2) if not amount_paid or amount_paid == 0 else round(Decimal(remaining_to_pay) - Decimal(amount__paid), 2),
                                "base_url": settings.API_BASE_URL,
                                "id": reservation_obj.id

                            })

                            send_mail(
                                sujet_update,
                                strip_tags(html_message_update),  
                                expediteur_update,
                                [e for e in [reservation_obj.email, "reservation@safarelamir.com", manager_email] if e],
                                html_message=html_message_update,
                                fail_silently=False,
                            )

                        
                    elif nouvelle_date_heure_fin <= reservation_obj.date_heure_fin:
                        
                        retour_avance_obj = RetourAvance.objects.create(
                            reservation=reservation_obj,
                            lieu_depart=lieu_depart_obj,
                            lieu_retour=lieu_retour_obj,
                            prix_retour_avance= diff_prix,
                            date_du_au = anciennes_dates,
                            date_du_au_new = f"{date_depart_obj} {heure_depart} → {date_retour_obj} {heure_retour}",
                            date_retour_avance = datetime.now(),
                            effectuer_par = user if user else None
                        )

                        retour_avance_id = retour_avance_obj.id
                        reservation_obj.total_reduit_euro = new_total
                        # Retour anticipé : la différence (suppléments / frais de livraison) va dans total_retours_avance (total_afficher inchangé)
                        if diff_prix > 0:
                            reservation_obj.total_retours_avance = Decimal(str(diff_prix)) if not reservation_obj.total_retours_avance else reservation_obj.total_retours_avance + Decimal(str(diff_prix))
                        reservation_obj.reste_payer = diff_prix if not reservation_obj.reste_payer else float(reservation_obj.reste_payer) + float(diff_prix)

                        if date_depart_obj < datetime.now().date() and credit != "yes":
                            sujet_prologation_after = "SAFAR EL AMIR - Retour à l'avance confirmé"
                            expediteur_prologation_after = settings.DEFAULT_FROM_EMAIL

                            html_message_prologation_after = render_to_string('email/retour_avance_apres_email.html', {
                                "client_name": reservation_obj.client.name,
                                "ref": reservation_obj.name,
                                "return_date": date_retour_obj.strftime('%d/%m/%Y'),
                                "heure_retour": heure_retour,
                                "pickup_date": date_depart_obj.strftime('%d/%m/%Y'),
                                "heure_pickup": heure_depart,
                                "date_retour_befor": date_retour_befor,
                                "heure_retour_befor": heure_retour_befor,
                                "pickup_place": reservation_obj.lieu_depart.name,
                                "return_place": lieu_retour_obj.name,
                                "current_total_days": current_total_days,
                                "diff_days": diff_days,
                                "new_total_days": new_total_days,
                                "old_total": round(old_total, 2),
                                "new_total": round(frais, 2),
                                "new_total_last": round(new_total, 2),
                                "credit_amount":round(credit_amount, 2),

                            })

                            send_mail(
                                sujet_prologation_after,
                                strip_tags(html_message_prologation_after),  
                                expediteur_prologation_after,
                                [e for e in [reservation_obj.email, "reservation@safarelamir.com", manager_email] if e],
                                html_message=html_message_prologation_after,
                                fail_silently=False,
                            )
                        
                        elif credit == "yes":
                            reservation_obj.client.solde =  Decimal(credit_amount) if reservation_obj.client.solde == None or reservation_obj.client.solde  == 0 else reservation_obj.client.solde + Decimal(credit_amount)
                            reservation_obj.client.save()

                            # Valeur ajoutée au solde du client (cumulée si plusieurs retours anticipés)
                            reservation_obj.credit_solde_retour = Decimal(credit_amount) if reservation_obj.credit_solde_retour is None else reservation_obj.credit_solde_retour + Decimal(credit_amount)
                            Reservation.objects.filter(id=reservation_obj.id).update(credit_solde_retour=reservation_obj.credit_solde_retour)

                            historique = HistoriqueSolde.objects.create(
                                client = reservation_obj.client,
                                reservation = reservation_obj,
                                create_date = timezone.now(),
                                montant = Decimal(credit_amount),
                                type= "retour",
                            )
                            historique.save()

                            sujet_credit = f"SAFAR EL AMIR - Retour anticipé confirmé pour la reservation {reservation_obj.name}"
                            expediteur_credit = settings.DEFAULT_FROM_EMAIL

                            html_message_credit = render_to_string('email/retour_avance_apres_email.html', {
                                "client_name": reservation_obj.client.name,
                                "ref": reservation_obj.name,
                                "return_date": date_retour_obj.strftime('%d/%m/%Y'),
                                "heure_retour": heure_retour,
                                "pickup_date": date_depart_obj.strftime('%d/%m/%Y'),
                                "heure_pickup": heure_depart,
                                "date_retour_befor": date_retour_befor,
                                "heure_retour_befor": heure_retour_befor,
                                "pickup_place": reservation_obj.lieu_depart.name,
                                "return_place": lieu_retour_obj.name,
                                "current_total_days": current_total_days,
                                "diff_days": diff_days,
                                "old_total": round(old_total, 2),
                                "new_total": round(credit_amount * 2, 2),
                                "credit_amount":round(credit_amount, 2),

                            })

                            send_mail(
                                sujet_credit,
                                strip_tags(html_message_credit),  
                                expediteur_credit,
                                [e for e in [reservation_obj.email, "reservation@safarelamir.com", manager_email] if e],
                                html_message=html_message_credit,
                                fail_silently=False,
                            )

                        else:
                            sujet_update = f"SAFAR EL AMIR - Reservation : {reservation_obj.name} - Confirmation de Mise à jour de votre réservation "
                            expediteur_update = settings.DEFAULT_FROM_EMAIL

                            html_message_update = render_to_string('email/update_reservation_befor_email.html', {
                                "client_name": reservation_obj.client.name,
                                "ref": reservation_obj.name,
                                "return_date": date_retour_obj.strftime('%d/%m/%Y'),
                                "heure_retour": heure_retour,
                                "pickup_date": date_depart_obj.strftime('%d/%m/%Y'),
                                "heure_pickup": heure_depart,
                                "date_retour_befor": date_retour_befor,
                                "heure_retour_befor": heure_retour_befor,
                                "pickup_place": reservation_obj.lieu_depart.name,
                                "address_pickup": reservation_obj.lieu_depart.address,
                                "address_pickup_mobile": reservation_obj.lieu_depart.mobile,
                                "pickup_address_url":f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation_obj.lieu_depart.id}",
                                "return_place": lieu_retour_obj.name,
                                "address_return":reservation_obj.lieu_retour.address,
                                "address_return_mobile": reservation_obj.lieu_retour.mobile,
                                "retur_address_url":f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation_obj.lieu_retour.id}",
                                "current_total_days": current_total_days,
                                "diff_days": diff_days,
                                "new_total_days": new_total_days,
                                "old_total": round(old_total, 2),
                                "new_total": round(frais, 2),
                                "new_total_last": round(new_total, 2),
                                "montant_payer": round(amount_paid, 2) if not amount_paid or amount_paid == 0 else round(Decimal(amount_paid) + Decimal(amount__paid), 2),
                                "credit_amount":round(credit_amount, 2),
                                "remaining_to_pay": round(remaining_to_pay, 2) if not amount_paid or amount_paid == 0 else round(Decimal(remaining_to_pay) - Decimal(amount__paid), 2),
                                "base_url": settings.API_BASE_URL,
                                "id": reservation_obj.id

                            })

                            send_mail(
                                sujet_update,
                                strip_tags(html_message_update),  
                                expediteur_update,
                                [e for e in [reservation_obj.email, "reservation@safarelamir.com", manager_email] if e],
                                html_message=html_message_update,
                                fail_silently=False,
                            )

                    reservation_obj.du_au_modifier = reservation_obj.du_au
                    reservation_obj.du_au = f"{date_depart_obj.strftime('%d/%m/%Y')} {heure_depart} → {date_retour_obj.strftime('%d/%m/%Y')} {heure_retour}"
                    reservation_obj.date_depart_char = date_depart_obj.strftime("%d/%m/%Y")
                    reservation_obj.date_retour_char = date_retour_obj.strftime("%d/%m/%Y")
                    reservation_obj.heure_depart_char = heure_depart
                    reservation_obj.heure_retour_char = heure_retour
                    reservation_obj.nbr_jour_reservation = new_total_days
                    reservation_obj.duree_dereservation = f"{new_total_days} jours"
                    reservation_obj.date_heure_debut = datetime.combine(date_depart_obj, heure_depart_obj)
                    reservation_obj.date_heure_fin = datetime.combine(date_retour_obj, heure_retour_obj)

                    for lv in lvs:
                        lv.date_heure_debut = datetime.combine(date_depart_obj, heure_depart_obj)
                        lv.date_heure_fin = datetime.combine(date_retour_obj, heure_retour_obj)
                        lv.date_depart_char_lv = date_depart_obj.strftime("%d/%m/%Y")
                        lv.date_depart_char_lv = date_retour_obj.strftime("%d/%m/%Y")
                        lv.heure_depart_char_lv = heure_depart
                        lv.heure_retour_char_lv = heure_retour
                        lv.nbr_jour_reservation = new_total_days
                        lv.total_reduit_euro = diff_prix if not lv.total_reduit_euro else float(lv.total_reduit_euro) + float(diff_prix)
                        lv.total_payer = diff_prix if not lv.total_payer else float(lv.total_payer) + float(diff_prix)
                        lv.total_payer_dz = float(diff_prix) * float(taux) if not lv.total_payer_dz else (float(lv.total_payer_dz) + float(diff_prix)) * float(taux)
                        lv.save()

                    cautions = GestionCaution.objects.filter(reservation=reservation_obj)
                    if cautions: 
                        for caution in cautions: 
                            caution.date_heure_debut = datetime.combine(date_depart_obj, heure_depart_obj)
                            caution.date_heure_fin = datetime.combine(date_retour_obj, heure_retour_obj)
                            caution.save()
        
                if reservation_obj.lieu_depart != lieu_depart_obj or reservation_obj.lieu_retour != lieu_retour_obj :
                    reservation_obj.ancien_lieu = f"{reservation_obj.lieu_depart.name} → {reservation_obj.lieu_retour.name}"
                    reservation_obj.depart_retour = f"{lieu_depart_obj.name} → {lieu_retour_obj.name}"
                    reservation_obj.lieu_depart = lieu_depart_obj
                    reservation_obj.lieu_retour = lieu_retour_obj
                    reservation_obj.save()
                    livraison = Livraison.objects.filter(reservation=reservation_obj)
                    for lv in livraison:
                        lv.lieu_depart = lieu_depart_obj
                        lv.lieu_retour = lieu_retour_obj
                        lv.save()
                reservation_obj.save()

                # Historique des modifications (même transaction : si échec -> rollback)
                try:
                    reservation_apres = Reservation.objects.get(id=reservation_obj.id)
                    enregistrer_historique_reservation(
                        reservation_obj,
                        historique_avant,
                        snapshot_historique_reservation(reservation_apres),
                        auteur_did_by,
                    )
                except Exception as e_hist:
                    print(f"[HISTORIQUE] ERREUR reservation {reservation_obj.id} : {e_hist}")
                    traceback.print_exc()
                    transaction.set_rollback(True)
                    return {"success": "no", "message": f"Erreur historique: {str(e_hist)}"}
                
                return {"success": "yes" , 
                    "prolongation_id": prolongation_id,
                    "retour_avance_id":retour_avance_id, 
                    "reservation":reservation_obj.id}

            elif backoffice != "yes" and (payment == "yes" or payment_required == "yes"):
                lieu_depart_name = Lieux.objects.filter(id=lieu_depart).first()
                lieu_retour_name = Lieux.objects.filter(id=lieu_retour).first()
                request_factory = RequestFactory()
                fake_request = request_factory.post(
                    path="/create-payment-session-verify-calculate/",
                    data=json.dumps({
                        "product_name": f"Prolongation N° : {reservation_obj.name}",                           
                        "description":f"Réservation du {reservation_obj.model_name} du : ( {date_depart} à {heure_depart} lieu de prise : {lieu_depart_name.name})→({date_retour} à {heure_retour} lieu de retour : {lieu_retour_name.name})",
                        "images": [reservation_obj.vehicule.modele.photo_link_pay] if reservation_obj.vehicule.modele.photo_link_pay else [],
                        "unit_amount": int(float(remaining_to_pay) * 100),
                        "quantity": 1,
                        "currency": "eur",
                        "reservation_id": reservation_obj.id,
                        "montant_total":float(new_total),
                        "montant_paye":float(remaining_to_pay),
                        "email": reservation_obj.email,
                        "ref": ref, 
                        "lieu_depart": lieu_depart, 
                        "lieu_retour": lieu_retour, 
                        "date_depart": date_depart, 
                        "heure_depart": heure_depart, 
                        "date_retour": date_retour, 
                        "heure_retour": heure_retour, 

                    }),
                    content_type="application/json"
                )
                payment_session_response = create_payment_session_verify_calculate(fake_request)
                if payment_session_response.status_code == 200:
                    payment_session_data = json.loads(payment_session_response.content)
                    session_id = payment_session_data.get("session_id", "")
                    payment_url = payment_session_data.get("url", "")
                
                reservation_obj.changes = "yes"
                reservation_obj.save()

                return {"success": "yes" , 
                        "session_id": session_id, 
                        "payment_url": payment_url,
                        "reservation":reservation_obj.id}
            else:
                return {"success": "no"}

        
        else : 
            return JsonResponse({"success": "no", "status": "vehicule n'est pas disponible"}, status=400)

    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}
    

@csrf_exempt
def create_payment_session_verify_calculate(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "Only POST requests are allowed"}, status=405)

        data = json.loads(request.body)
        product_name = data.get("product_name")
        description = data.get("description")
        images = data.get("images", [])
        unit_amount = data.get("unit_amount")
        quantity = data.get("quantity")
        currency = data.get("currency", "eur")
        reservation_id = data.get("reservation_id")
        customer_email = data.get("email")
        ref = data.get("ref")
        lieu_depart = data.get("lieu_depart")
        lieu_retour = data.get("lieu_retour")
        date_depart = data.get("date_depart")
        heure_depart = data.get("heure_depart")
        date_retour = data.get("date_retour")
        heure_retour = data.get("heure_retour")

        if not all([product_name, description, unit_amount, quantity]):
            return JsonResponse({"error": "Missing required fields"}, status=400)

        unit_amount = int(unit_amount)
        quantity = int(quantity)

        metadata = {
            "reservation_id": str(reservation_id),
            "montant_paye": str(data.get("montant_paye", 0)),
            "ref": ref,
            "lieu_depart_id":lieu_depart,
            "lieu_retour_id":lieu_retour,
            "date_depart":date_depart,
            "heure_depart":heure_depart,
            "date_retour":date_retour,
            "heure_retour":heure_retour,
            "montant_paye":unit_amount,
            "type":"verify_calculate"
        }
        # Optionnels (demande de paiement envoyée depuis le backoffice)
        if data.get("did_by"):
            metadata["did_by"] = str(data.get("did_by"))
        extra_params = {}
        if data.get("expires_in_minutes"):
            extra_params["expires_at"] = int(time_module.time()) + int(data.get("expires_in_minutes")) * 60

        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": currency,
                        "product_data": {
                            "name": product_name,
                            "description": description,
                            "images": images,
                        },
                        "unit_amount": unit_amount,
                    },
                    "quantity": quantity,
                },
            ],
            mode="payment",
            success_url=f"{settings.SITE_BASE_URL}/manage?email={customer_email}&reference={ref}",
            cancel_url=f"{settings.SITE_BASE_URL}/manage?email={customer_email}&reference={ref}",
            customer_email=customer_email,
            metadata=metadata,
            **extra_params
        )

        return JsonResponse({"session_id": checkout_session.id, "url": checkout_session.url}, status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)
    
@csrf_exempt
def stripe_webhook_verfy_calculate(request):
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")
    endpoint_secret = settings.STRIPE_WEBHOOK_SECRET  

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
    except ValueError:
        return JsonResponse({"error": "Invalid payload"}, status=400)
    except stripe.error.SignatureVerificationError:
        return JsonResponse({"error": "Invalid signature"}, status=400)

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]

        reservation_id = session.get("metadata", {}).get("reservation_id")
        lieu_depart_id = session.get("metadata", {}).get("lieu_depart_id")
        lieu_retour_id = session.get("metadata", {}).get("lieu_retour_id")
        date_depart = session.get("metadata", {}).get("date_depart")
        heure_depart = session.get("metadata", {}).get("heure_depart")
        date_retour = session.get("metadata", {}).get("date_retour")
        heure_retour = session.get("metadata", {}).get("heure_retour")
        montant_paye = session.get("metadata", {}).get("montant_paye")

        reservation_obj = Reservation.objects.get(name=reservation_id)
        lieu_depart_obj = Lieux.objects.get(id=lieu_depart_id)
        lieu_retour_obj = Lieux.objects.get(id=lieu_retour_id)
        date_depart_obj = datetime.strptime(date_depart, "%Y-%m-%d").date()
        heure_depart_obj = datetime.strptime(heure_depart, "%H:%M").time()
        date_retour_obj = datetime.strptime(date_retour, "%Y-%m-%d").date()
        heure_retour_obj = datetime.strptime(heure_retour, "%H:%M").time()


        if (reservation_obj.date_heure_debut != datetime.combine(date_depart_obj, heure_depart_obj)) or (reservation_obj.date_heure_fin != datetime.combine(date_retour_obj, heure_retour_obj)):
            reservation_obj.du_au_modifier = (f"{reservation_obj.date_heure_debut.strftime('%d/%m/%Y %H:%M')} → "
                                                f"{reservation_obj.date_heure_fin.strftime('%d/%m/%Y %H:%M')}")
            reservation_obj.date_heure_debut = datetime.combine(date_depart_obj, heure_depart_obj)
            reservation_obj.date_heure_fin = datetime.combine(date_retour_obj, heure_retour_obj)
        if reservation_obj.lieu_depart != lieu_depart_obj or reservation_obj.lieu_retour != lieu_retour_obj :
            reservation_obj.ancien_lieu = f"{reservation_obj.lieu_depart.name} → {reservation_obj.lieu_retour.name}"
            reservation_obj.lieu_depart = lieu_depart_obj
            reservation_obj.lieu_retour = lieu_retour_obj
        reservation_obj.save()
        
        print(f"Paiement réussi pour la réservation ID: {reservation_id}")

    return JsonResponse({"status": "success"}, status=200)

def verify_and_do_view(request):
    ref = request.GET.get("ref")
    lieu_depart = request.GET.get("lieu_depart")
    lieu_retour = request.GET.get("lieu_retour")
    date_depart = request.GET.get("date_depart")
    heure_depart = request.GET.get("heure_depart")
    date_retour = request.GET.get("date_retour")
    heure_retour = request.GET.get("heure_retour")
    backoffice = request.GET.get("backoffice")
    payment = request.GET.get("payment")
    did_by = request.GET.get("did_by")
    auteur_did_by = did_by
    if not did_by : 
        did_by = 52
    country_code = request.headers.get("X-Country-Code")

    if not date_retour or not date_depart or not lieu_depart or not lieu_retour or not heure_depart or not heure_retour:
        return JsonResponse({"error": "Tous les paramètres sont requis."}, status=400)

    try:
        resultats = verify_and_do(
            ref=ref,
            lieu_depart = lieu_depart,
            lieu_retour = lieu_retour,
            date_depart = date_depart,
            heure_depart = heure_depart,
            date_retour = date_retour,
            heure_retour = heure_retour,
            backoffice = backoffice,
            did_by = did_by,
            payment = payment,
            amount__paid = 0,
            auteur_did_by = auteur_did_by
        )
        
        if resultats.get('success') == "yes":
            return JsonResponse({"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
        else :
            return JsonResponse({"results": resultats}, status=400, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})


@csrf_exempt
def payment_request_ma_reservation_view(request):
    ref = request.GET.get("ref")
    lieu_depart = request.GET.get("lieu_depart")
    lieu_retour = request.GET.get("lieu_retour")
    date_depart = request.GET.get("date_depart")
    heure_depart = request.GET.get("heure_depart")
    date_retour = request.GET.get("date_retour")
    heure_retour = request.GET.get("heure_retour")
    did_by = request.GET.get("did_by") or 52

    if not all([ref, lieu_depart, lieu_retour, date_depart, heure_depart, date_retour, heure_retour]):
        return JsonResponse({"error": "Tous les paramètres sont requis."}, status=400, json_dumps_params={"ensure_ascii": False})

    try:
        reservation_obj = Reservation.objects.filter(name=ref).first()
        if not reservation_obj:
            return JsonResponse({"error": "Réservation introuvable."}, status=404, json_dumps_params={"ensure_ascii": False})
        if not reservation_obj.email:
            return JsonResponse({"error": "Email client manquant."}, status=400, json_dumps_params={"ensure_ascii": False})

        verify_value = verify_and_calculate(ref, lieu_depart, lieu_retour, date_depart, heure_depart,
                                            date_retour, heure_retour, None, None)
        if not isinstance(verify_value, list) or not verify_value or verify_value[0].get('is_available') != "yes":
            message = "Le véhicule n'est pas disponible."
            if isinstance(verify_value, dict):
                message = verify_value.get("message") or verify_value.get("error") or message
            return JsonResponse({"error": message}, status=400, json_dumps_params={"ensure_ascii": False})

        new_total = float(verify_value[0].get('new_total') or 0)
        remaining_to_pay = float(verify_value[0].get('remaining_to_pay') or 0)
        new_total_days = verify_value[0].get('new_total_days')
        if remaining_to_pay <= 0:
            return JsonResponse({"error": "Aucun paiement nécessaire pour cette modification."}, status=400, json_dumps_params={"ensure_ascii": False})

        lieu_depart_obj = Lieux.objects.get(id=lieu_depart)
        lieu_retour_obj = Lieux.objects.get(id=lieu_retour)
        date_depart_fr = datetime.strptime(date_depart, "%Y-%m-%d").strftime("%d/%m/%Y")
        date_retour_fr = datetime.strptime(date_retour, "%Y-%m-%d").strftime("%d/%m/%Y")

        # Même session Stripe que verify_and_do (payment = yes), avec expiration 1 h et l'agent qui a fait la demande
        fake_request = RequestFactory().post(
            path="/create-payment-session-verify-calculate/",
            data=json.dumps({
                "product_name": f"Prolongation N° : {reservation_obj.name}",
                "description": f"Réservation du {reservation_obj.model_name} du : ( {date_depart} à {heure_depart} lieu de prise : {lieu_depart_obj.name})→({date_retour} à {heure_retour} lieu de retour : {lieu_retour_obj.name})",
                "images": [reservation_obj.vehicule.modele.photo_link_pay] if reservation_obj.vehicule and reservation_obj.vehicule.modele.photo_link_pay else [],
                "unit_amount": int(remaining_to_pay * 100),
                "quantity": 1,
                "currency": "eur",
                "reservation_id": reservation_obj.id,
                "montant_total": new_total,
                "montant_paye": remaining_to_pay,
                "email": reservation_obj.email,
                "ref": ref,
                "lieu_depart": lieu_depart,
                "lieu_retour": lieu_retour,
                "date_depart": date_depart,
                "heure_depart": heure_depart,
                "date_retour": date_retour,
                "heure_retour": heure_retour,
                "did_by": did_by,
                "expires_in_minutes": 60,
            }),
            content_type="application/json"
        )
        payment_session_response = create_payment_session_verify_calculate(fake_request)
        payment_session_data = json.loads(payment_session_response.content)
        if payment_session_response.status_code != 200:
            return JsonResponse({"error": payment_session_data.get("error", "Erreur création session de paiement.")}, status=500, json_dumps_params={"ensure_ascii": False})
        payment_url = payment_session_data.get("url", "")

        reservation_obj.changes = "yes"
        reservation_obj.save()

        html_message = render_to_string('email/complement_payment.html', {
            "reference": reservation_obj.name,
            "client_name": reservation_obj.client.name,
            "payment_method": "En ligne",
            "payment_amount": round(remaining_to_pay, 2),
            "reste": round( float(new_total) - float(reservation_obj.montant_paye)  - float(remaining_to_pay), 2),
            "url": payment_url,
            "model_name": reservation_obj.model_name,
            "total_days": new_total_days,
            "caution": reservation_obj.opt_protection_caution,
            # nouvelles dates / lieux demandés
            "date_depart": date_depart_fr,
            "heure_depart": heure_depart,
            "lieu_depart": lieu_depart_obj.name,
            "number_depart": lieu_depart_obj.mobile,
            "address_depart": lieu_depart_obj.address,
            "lieu_depart_id": f"{settings.API_BASE_URL}/location-description/?lieu_id={lieu_depart_obj.id}",
            "date_retour": date_retour_fr,
            "heure_retour": heure_retour,
            "lieu_retour": lieu_retour_obj.name,
            "number_retour": lieu_retour_obj.mobile,
            "address_retour": lieu_retour_obj.address,
            "lieu_retour_id": f"{settings.API_BASE_URL}/location-description/?lieu_id={lieu_retour_obj.id}",
        })
        send_mail_historique(reservation_obj.id, "paiement_prolongation", 
            f"Safar El Amir – Réservation n° {reservation_obj.name} – Paiement de la modification de votre réservation",
            strip_tags(html_message),
            settings.DEFAULT_FROM_EMAIL,
            [reservation_obj.email],
            html_message=html_message,
            fail_silently=False,
        )

        return JsonResponse({
            "success": "yes",
            "montant": round(remaining_to_pay, 2),
            "email": reservation_obj.email,
            "session_id": payment_session_data.get("session_id", ""),
        }, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        logger.exception("payment_request_ma_reservation_view")
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})


def verify_client_view(request):
    email = request.GET.get("email")
    nom = request.GET.get("nom")
    prenom = request.GET.get("prenom")
    birthday = request.GET.get("birthday")
    permis = request.GET.get("permis")
    phone = request.GET.get("phone")
    nom_nd = request.GET.get("nom_nd")
    prenom_nd = request.GET.get("prenom_nd")
    birthday_nd = request.GET.get("birthday_nd")
    permis_nd = request.GET.get("permis_nd")

    if not nom or not prenom:
        return JsonResponse({"error": "Les paramètres 'nom' et 'prenom' sont requis."}, status=400)

    try:
        if not nom_nd :
            resultats = verify_client(
                email = email,
                nom = nom,
                prenom = prenom,
                birthday = birthday,
                permis = permis,
                phone =  phone,
            )
            return JsonResponse({"client_id": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
        if nom_nd :
            resultats = verify_client(
                email = email,
                nom = nom,
                prenom = prenom,
                birthday = birthday,
                permis = permis,
                phone =  phone,
            )
            resultats_nd = verify_client(
                email = email,
                nom = nom_nd,
                prenom = prenom_nd,
                birthday = birthday_nd,
                permis = permis_nd,
                phone = phone
            )
            return JsonResponse({"client_id": resultats, "nd_client_id":resultats_nd}, status=200, json_dumps_params={"ensure_ascii": False})

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})

def country_code_to_emoji(country_code):
    if not country_code:
        return None
    country_code = country_code.upper()
    try:
        return ''.join(chr(127397 + ord(c)) for c in country_code)
    except:
        return None

@csrf_exempt
@require_http_methods(["POST"])
def add_reservation_post_view(request):
    dbg = lambda *a: print("[RESA DEBUG]", *a, flush=True)  # DEBUG
    try:
        dbg("===== DEBUT add_reservation_post_view =====")
        dbg("body brut:", request.body)
        data = json.loads(request.body)
        lieu_depart = data.get("lieu_depart")
        lieu_retour = data.get("lieu_retour")
        date_depart = data.get("date_depart")
        heure_depart = data.get("heure_depart")
        date_retour = data.get("date_retour")
        heure_retour = data.get("heure_retour")
        vehicule_id = data.get("vehicule_id")
        opt_paiement = data.get("opt_paiement")
        opt_klm = data.get("opt_klm")
        opt_protection = data.get("opt_protection")
        opt_nd_driver = data.get("opt_nd_driver")
        opt_carburant = data.get("opt_carburant")
        opt_sb_a = data.get("opt_sb_a")
        opt_sb_b = data.get("opt_sb_b")
        opt_sb_c = data.get("opt_sb_c")
        client_id = data.get("client_id")
        nd_driver_id = data.get("nd_driver_id")
        num_vol = data.get("num_vol")
        token = data.get("token")
        prime_code = data.get("prime_code")
        ccountry_code = request.META.get("HTTP_X_COUNTRY_CODE")
        pays_drapeau = country_code_to_emoji(ccountry_code)

        langue = request.headers.get("X-Language")
        dbg("1. data:", data)
        dbg("1. country_code:", ccountry_code, "drapeau:", pays_drapeau, "langue:", langue)

        prix_jour = 0
        total = 0
        last_total = 0
        prix_unitaire = 0
        last_prix_unitaire = 0
        supp_total = 0 
        to_pay = 0
        ecart_montant = 0
        total_afficher_red = 0
        total_option = 0
        promo_value = 0
        client_solde = 0
        solde_consome = 0

        prime_red = 0
        parent_client = None
        

        lieu_depart_obj = Lieux.objects.filter(id=lieu_depart).first()
        dbg("2. lieu_depart_obj:", lieu_depart_obj, "zone:", getattr(lieu_depart_obj, "zone", None))

        if not all([date_depart, heure_depart, date_retour, heure_retour]):
            return JsonResponse({"error": "les dates et les heures doivent être remplis."}, status=400)
        
        date_heure_debut = parse_datetime(f"{date_depart}T{heure_depart}")
        date_heure_fin = parse_datetime(f"{date_retour}T{heure_retour}")
        date_depart_obj = datetime.strptime(date_depart, "%Y-%m-%d").date()
        date_retour_obj = datetime.strptime(date_retour, "%Y-%m-%d").date()
        total_days = (date_retour_obj - date_depart_obj).days
        duree = f"{total_days} jours"
        if date_heure_debut and date_heure_fin:
            date_heure_debut_formate = date_heure_debut.strftime("%d/%m/%Y %H:%M")
            date_heure_fin_formate = date_heure_fin.strftime("%d/%m/%Y %H:%M")
            date_debut_char = date_heure_debut.strftime("%d/%m/%Y")
            date_fin_char = date_heure_fin.strftime("%d/%m/%Y")
            heure_debut_char = date_heure_debut.strftime("%H:%M")
            heure_fi_char = date_heure_fin.strftime("%H:%M")
            du_au_string = f"{date_heure_debut_formate} → {date_heure_fin_formate}"
        else :
            return JsonResponse({"error": "Les dates ou heures fournies sont invalides."}, status=400)
        dbg("3. dates:", date_heure_debut, "->", date_heure_fin, "| total_days:", total_days)

        if client_id :
            client = ListeClient.objects.filter(id=client_id).first()
            if client :
                client_solde = Decimal(client.solde) if client.solde else 0
                client_red_pr = client.categorie_client.reduction if client.categorie_client.reduction and client.categorie_client is not None else 0
            else :
                return JsonResponse({"error": "client non trouver."}, status=400)
        else:
            return JsonResponse({"error": "client non fournis."}, status=400)
        dbg("4. client:", client.id, client, "| categorie:", client.categorie_client, "| red%:", client_red_pr, "| solde:", client_solde)

        if lieu_depart and lieu_retour:
            depart = Lieux.objects.filter(id=lieu_depart).first()
            retour = Lieux.objects.filter(id=lieu_retour).first()
            depart_retour_string = f"{depart.name} → {retour.name}"
        dbg("5. depart/retour:", locals().get("depart"), "->", locals().get("retour"))

        
        if vehicule_id :
            vehicule = Vehicule.objects.filter(id=vehicule_id).first()
            date_heure_debut_av = datetime.strptime(f"{date_depart} {heure_depart}", "%Y-%m-%d %H:%M")
            date_heure_fin_av = datetime.strptime(f"{date_retour} {heure_retour}", "%Y-%m-%d %H:%M")
            reservations_existantes = Reservation.objects.filter(
                vehicule=vehicule,
                date_heure_debut__lt=date_heure_fin_av, 
                date_heure_fin__gt=date_heure_debut_av,
                status="confirmee" 
            )

            dbg("6. vehicule:", vehicule, "| modele:", getattr(vehicule, "modele", None), "| categorie:", getattr(vehicule, "categorie", None))
            dbg("6. reservations en conflit:", list(reservations_existantes.values_list("id", flat=True)))
            if reservations_existantes:
                return JsonResponse({"error": "Le véhicule est déjà réservé ou loué pour cette période."}, status=400)
            promotions = Promotion.objects.filter(
                date_debut__lte=date_retour_obj, 
                date_fin__gte=date_depart_obj,     
                active_passive=True
            ).first()
            
            if promotions and promotions.zone_one != lieu_depart_obj.zone and promotions.zone_three != lieu_depart_obj.zone and promotions.zone_two != lieu_depart_obj.zone:
                promotions_records = Promotion.objects.filter(
                        date_debut__lte=date_retour, 
                        date_fin__gte=date_depart,    
                        active_passive=True
                    )
                for promo in promotions_records :
                    if promotions.zone_one != lieu_depart_obj.zone and promotions.zone_three != lieu_depart_obj.zone and promotions.zone_two != lieu_depart_obj.zone:
                        promotions = promo
            dbg("7. promotion retenue:", promotions, "| reduction:", getattr(promotions, "reduction", None),
                "| zones:", getattr(promotions, "zone_one", None), getattr(promotions, "zone_two", None), getattr(promotions, "zone_three", None))

            promo_value = 0

            if promotions:
                # Calculer le chevauchement entre la période de promo et la période de location
                debut_chevauchement = max(promotions.date_debut, date_depart_obj)
                fin_chevauchement = min(promotions.date_fin, date_retour_obj)
                
                # Calculer les jours de la même manière que total_days (sans +1)
                jours_promo = (fin_chevauchement - debut_chevauchement).days
                
                # Calculer la promotion proportionnelle
                promotion_base = promotions.reduction
                
                # Si toute la location est dans la promo, on garde 100% de la réduction
                if jours_promo >= total_days:
                    promotion_proportionnelle = promotion_base
                elif total_days > 0:
                    promotion_proportionnelle = (promotion_base * jours_promo) / total_days
                else:
                    promotion_proportionnelle = 0
                
                if promotions.tout_modele == "oui" and promotions.tout_zone == "oui":
                    promo_value = promotion_proportionnelle
                elif promotions.tout_modele == "oui" and promotions.tout_zone == "non":
                    if lieu_depart_obj.zone == promotions.zone_one or lieu_depart_obj.zone == promotions.zone_two or lieu_depart_obj.zone == promotions.zone_three :
                        promo_value = promotion_proportionnelle
                    else :
                        promo_value = 0
                elif (promotions.tout_modele == "non" or promotions.tout_modele == "aleatoire") and promotions.tout_zone == "oui":
                    if promotions.model_one == vehicule.modele:
                        model_one = promotions.model_one
                        promo_value = promotion_proportionnelle
                    else :
                        model_one = None
                    if promotions.model_two == vehicule.modele:
                        model_two = promotions.model_two
                        promo_value = promotion_proportionnelle
                    else :
                        model_two = None
                    if promotions.model_three == vehicule.modele:
                        model_three = promotions.model_three
                        promo_value = promotion_proportionnelle
                    else :
                        model_three = None
                    if promotions.model_four == vehicule.modele:
                        model_four = promotions.model_four
                        promo_value = promotion_proportionnelle
                    else :
                        model_four = None
                    if promotions.model_five == vehicule.modele:
                        model_five = promotions.model_five
                        promo_value = promotion_proportionnelle
                    else :
                        model_five = None
                elif (promotions.tout_modele == "non" or promotions.tout_modele == "aleatoire") and promotions.tout_zone == "non":
                    if lieu_depart_obj.zone == promotions.zone_one :
                        if promotions.model_one == vehicule.modele:
                            model_one = promotions.model_one
                            promo_value = promotion_proportionnelle
                        else :
                            model_one = None
                        if promotions.model_two == vehicule.modele:
                            model_two = promotions.model_two
                            promo_value = promotion_proportionnelle
                        else :
                            model_two = None
                        if promotions.model_three == vehicule.modele:
                            model_three = promotions.model_three
                            promo_value = promotion_proportionnelle
                        else :
                            model_three = None
                        if promotions.model_four == vehicule.modele:
                            model_four = promotions.model_four
                            promo_value = promotion_proportionnelle
                        else :
                            model_four = None
                        if promotions.model_five == vehicule.modele:
                            model_five = promotions.model_five
                            promo_value = promotion_proportionnelle
                        else :
                            model_five = None
                    elif lieu_depart_obj.zone == promotions.zone_two :
                        if promotions.model_one == vehicule.modele:
                            model_one = promotions.model_one
                            promo_value = promotion_proportionnelle
                        else :
                            model_one = None
                        if promotions.model_two == vehicule.modele:
                            model_two = promotions.model_two
                            promo_value = promotion_proportionnelle
                        else :
                            model_two = None
                        if promotions.model_three == vehicule.modele:
                            model_three = promotions.model_three
                            promo_value = promotion_proportionnelle
                        else :
                            model_three = None
                        if promotions.model_four == vehicule.modele:
                            model_four = promotions.model_four
                            promo_value = promotion_proportionnelle
                        else :
                            model_four = None
                        if promotions.model_five == vehicule.modele:
                            model_five = promotions.model_five
                            promo_value = promotion_proportionnelle
                        else :
                            model_five = None
                    elif lieu_depart_obj.zone == promotions.zone_three :
                        if promotions.model_one == vehicule.modele:
                            model_one = promotions.model_one
                            promo_value = promotion_proportionnelle
                        else :
                            model_one = None
                        if promotions.model_two == vehicule.modele:
                            model_two = promotions.model_two
                            promo_value = promotion_proportionnelle
                        else :
                            model_two = None
                        if promotions.model_three == vehicule.modele:
                            model_three = promotions.model_three
                            promo_value = promotion_proportionnelle
                        else :
                            model_three = None
                        if promotions.model_four == vehicule.modele:
                            model_four = promotions.model_four
                            promo_value = promotion_proportionnelle
                        else :
                            model_four = None
                        if promotions.model_five == vehicule.modele:
                            model_five = promotions.model_five
                            promo_value = promotion_proportionnelle
                        else :
                            model_five = None
                    else :
                        promo_value = 0
            else:
                promo_value = 0
            # Promotion par catégorie client : si la promo ne s'applique pas à toutes les catégories,
            # la catégorie du client doit être parmi categorie_one..four (client obligatoire ici)
            if promotions and promotions.tout_categorie == "non":
                if client and client.categorie_client and (client.categorie_client == promotions.categorie_one or client.categorie_client == promotions.categorie_two or client.categorie_client == promotions.categorie_three or client.categorie_client == promotions.categorie_four):
                    promo_value = promo_value
                else :
                    promo_value = 0
            # ── Meilleure promo pour ce véhicule (même règle que search_result_vehicule) ──
            # On prend la promo la plus haute qui s'applique à la zone, à la catégorie du client et au modèle du véhicule
            meilleure_promo = None
            meilleure_value = 0
            promos_ok = []
            promos_actives = Promotion.objects.filter(
                date_debut__lte=date_retour_obj,
                date_fin__gte=date_depart_obj,
                active_passive=True
            )
            for promo_c in promos_actives :
                # Zone
                if promo_c.tout_zone == "oui":
                    zone_ok = True
                elif lieu_depart_obj.zone == promo_c.zone_one or lieu_depart_obj.zone == promo_c.zone_two or lieu_depart_obj.zone == promo_c.zone_three :
                    zone_ok = True
                else :
                    zone_ok = False

                # Catégorie client
                if promo_c.tout_categorie == "oui":
                    categorie_ok = True
                elif client and client.categorie_client and (client.categorie_client == promo_c.categorie_one or client.categorie_client == promo_c.categorie_two or client.categorie_client == promo_c.categorie_three or client.categorie_client == promo_c.categorie_four):
                    categorie_ok = True
                else :
                    categorie_ok = False

                # Modèle
                if promo_c.tout_modele == "oui":
                    modele_ok = True
                elif vehicule.modele == promo_c.model_one or vehicule.modele == promo_c.model_two or vehicule.modele == promo_c.model_three or vehicule.modele == promo_c.model_four or vehicule.modele == promo_c.model_five :
                    modele_ok = True
                else :
                    modele_ok = False

                if not zone_ok or not categorie_ok or not modele_ok :
                    continue

                if promo_c.reduction and promo_c.reduction > 0 :
                    promos_ok.append(promo_c)

            # Jour par jour : chaque jour prend la meilleure promo qui le couvre,
            # puis la remise = moyenne des remises sur tous les jours (même règle que search_result_vehicule)
            somme_reduction = 0
            jours_par_promo = {}
            for i in range(total_days):
                jour = date_depart_obj + timedelta(days=i + 1)
                promo_jour = None
                for promo_c in promos_ok :
                    if promo_c.date_debut <= jour <= promo_c.date_fin :
                        if promo_jour is None or promo_c.reduction > promo_jour.reduction :
                            promo_jour = promo_c
                if promo_jour is not None :
                    somme_reduction += promo_jour.reduction
                    jours_par_promo[promo_jour.id] = jours_par_promo.get(promo_jour.id, 0) + promo_jour.reduction
                    # Promo enregistrée = celle qui apporte le plus de remise
                    if meilleure_promo is None or jours_par_promo[promo_jour.id] > jours_par_promo.get(meilleure_promo.id, 0):
                        meilleure_promo = promo_jour
            if total_days > 0 :
                meilleure_value = somme_reduction / total_days
            dbg("7a. promo jours:", jours_par_promo, "| somme:", somme_reduction, "| total_days:", total_days)

            if meilleure_promo is not None :
                promotions = meilleure_promo
                promo_value = meilleure_value
            else :
                promo_value = 0
            dbg("7b. meilleure promo:", meilleure_promo, "| value:", promo_value)
            dbg("8. promo_value:", promo_value)

            tarifs_periodiques = Tarifs.objects.filter(
                Q(nbr_de__lte=total_days, nbr_au__gte=total_days),
                modele=vehicule.modele,
                zone=depart.zone
            ).filter(
                Q(date_depart_one__lte=date_retour_obj, date_fin_one__gte=date_depart_obj) |
                Q(date_depart_two__lte=date_retour_obj, date_fin_two__gte=date_depart_obj) |
                Q(date_depart_three__lte=date_retour_obj, date_fin_three__gte=date_depart_obj) |
                Q(date_depart_four__lte=date_retour_obj, date_fin_four__gte=date_depart_obj)
            )

            

            # Construire les périodes avec leurs prix
            periodes_prix = []
            for t in tarifs_periodiques:
                for debut_field, fin_field in [
                    ('date_depart_one', 'date_fin_one'),
                    ('date_depart_two', 'date_fin_two'),
                    ('date_depart_three', 'date_fin_three'),
                    ('date_depart_four', 'date_fin_four'),
                ]:
                    debut = getattr(t, debut_field)
                    fin = getattr(t, fin_field)
                    if debut and fin and debut <= date_retour_obj and fin >= date_depart_obj:
                        periodes_prix.append((debut, fin, t.prix))
            dbg("9. tarifs trouves:", list(tarifs_periodiques.values_list("id", flat=True)), "| periodes_prix:", periodes_prix)

            if not periodes_prix:
                return JsonResponse({"error": "tarifs invalides."}, status=400)

            # Calculer le coût total pondéré par période
            cout_total_tarif = Decimal(0)
            jours_couverts = 0

            

            for debut, fin, prix in periodes_prix:
                chevauchement_debut = max(debut, date_depart_obj)
                chevauchement_fin = min(fin, date_retour_obj)
                jours = (chevauchement_fin - chevauchement_debut).days
                if jours > 0:
                    jours_couverts += jours
                    cout_total_tarif += Decimal(str(prix)) * jours
            
            if jours_couverts == 0:
                return JsonResponse({"error": "tarifs invalides."}, status=400)

            prix_jour = cout_total_tarif / jours_couverts  # prix moyen pondéré
            total += cout_total_tarif
            dbg("10. jours_couverts:", jours_couverts, "| cout_total_tarif:", cout_total_tarif, "| prix_jour:", prix_jour, "| total:", total)



            type_reduction = None
            valeur_reduction = 0
            if client_red_pr and client_red_pr > 0 and client_red_pr >= promo_value:
                last_total = (100 - client_red_pr) * total / 100
                type_reduction = "prime_reduction"
                valeur_reduction = int(round(client_red_pr))
            elif promo_value > client_red_pr:
                last_total = (Decimal(100) - Decimal(str(promo_value))) * total / Decimal(100)
                type_reduction = "promotion"
                valeur_reduction = int(round(promo_value))

            else:
                last_total = total

            # ── Promotion dynamique (remplissage du planning), même règle que search_result_vehicule ──
            pourcentage_base = client_red_pr if type_reduction == "prime_reduction" else (promo_value if type_reduction == "promotion" else 0)
            tarif_dyn = TarifsDynamique.objects.filter(active=True).order_by('id').first()
            pourcentage_dyn = promo_dynamique_pourcentage(
                tarif_dyn,
                vehicule,
                timezone.make_aware(date_heure_debut_av).astimezone(dt_timezone.utc),
                timezone.make_aware(date_heure_fin_av).astimezone(dt_timezone.utc),
            )
            nouveau_pourcentage = appliquer_promo_dynamique(pourcentage_base, pourcentage_dyn, tarif_dyn.limit_pourcentage if tarif_dyn else None)
            if nouveau_pourcentage > float(pourcentage_base or 0):
                last_total = (Decimal(100) - Decimal(str(nouveau_pourcentage))) * total / Decimal(100)
                type_reduction = "promotion_dynamique"
                valeur_reduction = int(round(nouveau_pourcentage))
            dbg("11. promo dynamique -> ajout:", pourcentage_dyn, "| base:", pourcentage_base, "| total %:", nouveau_pourcentage, "| type:", type_reduction)
            dbg("11. apres reduction -> last_total:", last_total, "(red client:", client_red_pr, "promo:", promo_value, ")")


            # Solde soustrait en plus de la promo / réduction client (minimum 5 €)
            if client_solde > 0:
                if client_solde > (last_total - 5):
                    solde_consome = last_total - 5
                    last_total = 5
                else:
                    solde_consome = client_solde
                    last_total = last_total - client_solde
            dbg("12. apres solde -> solde_consome:", solde_consome, "| last_total:", last_total)
        else:
            return JsonResponse({"error": "vehucule invalides."}, status=400)
        last_total = Decimal(last_total)
        frais_dossier = Options.objects.filter(option_code="FRAIS_DOSSIER", zone= lieu_depart_obj.zone).first()
        if frais_dossier:
            total += Decimal(frais_dossier.prix) * total_days if frais_dossier.type_option == "jour" else Decimal(frais_dossier.prix)
            last_total += Decimal(frais_dossier.prix) * total_days if frais_dossier.type_option == "jour" else Decimal(frais_dossier.prix)
        dbg("13. frais_dossier:", frais_dossier, "| prix:", getattr(frais_dossier, "prix", None),
            "| type_option:", getattr(frais_dossier, "type_option", None), "| type_tarif:", getattr(frais_dossier, "type_tarif", None),
            "| total:", total, "| last_total:", last_total)
        frais_liv = 0
        frais_livraison = FraisLivraison.objects.filter(depart_id=lieu_depart, retour_id=lieu_retour)
        if frais_livraison :
            for frais in frais_livraison:
                total += Decimal(frais.montant) if frais else 0
                last_total += Decimal(frais.montant) if frais else 0
                frais_liv += Decimal(frais.montant) if frais else 0
        else :
            lieu_depart = int(lieu_depart)
            lieu_retour = int(lieu_retour)
            trajets = list(FraisLivraison.objects.all().values('depart_id', 'retour_id', 'montant'))
            chemins_possibles = [(lieu_depart, 0, set())]  # (position, total, lieux_visités)

            meilleur_cout = None

            while chemins_possibles:
                pos, cout, visites = chemins_possibles.pop()
                visites = visites | {pos}

                for t in trajets:
                    if t['depart_id'] == pos and t['retour_id'] not in visites:
                        nouveau_cout = cout + (t['montant'] or 0)
                        if t['retour_id'] == lieu_retour:
                            if meilleur_cout is None or nouveau_cout < meilleur_cout:
                                meilleur_cout = nouveau_cout
                        else:
                            chemins_possibles.append((t['retour_id'], nouveau_cout, visites))
           
            total += Decimal((meilleur_cout or 0)) 
            last_total += Decimal((meilleur_cout or 0)) 
            frais_liv += Decimal((meilleur_cout or 0))
        dbg("14. frais_livraison:", frais_liv, "| total:", total, "| last_total:", last_total)

        supplements_one = Supplement.objects.filter(
            Q(heure_debut__lte=heure_depart, heure_fin__gte=heure_depart) 
        ).first()

        total += Decimal(supplements_one.montant) if supplements_one else 0
        supp_total += Decimal(supplements_one.montant) if supplements_one else 0
        last_total += Decimal(supplements_one.montant) if supplements_one else 0


        supplements_two = Supplement.objects.filter(
            Q(heure_debut__lte=heure_retour, heure_fin__gte=heure_retour)
        ).first()
        total += Decimal(supplements_two.montant) if supplements_two else 0
        supp_total += Decimal(supplements_two.montant) if supplements_two else 0
        last_total += Decimal(supplements_two.montant) if supplements_two else 0
        dbg("15. supplements:", supplements_one, supplements_two, "| supp_total:", supp_total, "| total:", total, "| last_total:", last_total)

        ecart =Supplement.objects.filter(valeur__gt=0).first()
        start_hour = float(heure_depart[:2]) + float(heure_depart[3:])/60
        end_hour = float(heure_retour[:2]) + float(heure_retour[3:])/60
        duration = end_hour - start_hour

        
        
        if duration > ecart.reatrd:
            ecart_montant = (prix_jour * ecart.valeur) / 100
            total+= Decimal(ecart_montant)
            last_total+= Decimal(ecart_montant)
        prix_unitaire = total / total_days
        total_afficher = total
        total_afficher_red = last_total
        last_prix_unitaire = last_total / total_days
        free_options = free_options_f(client_id=client_id)
        dbg("16. ecart:", ecart, "| duration:", duration, "| ecart_montant:", ecart_montant)
        dbg("16. prix_unitaire:", prix_unitaire, "| last_prix_unitaire:", last_prix_unitaire, "| total:", total, "| last_total:", last_total)
        dbg("16. free_options:", free_options)

        if opt_paiement == "yes" :
            if free_options and free_options[0].get("option_six") == True:
                paiement_anticipe = Options.objects.filter(option_code="P_ANTICIPE", zone= lieu_depart_obj.zone).first()
                opt_payment_name = paiement_anticipe.name
                opt_payment_unit = 0
                opt_payment_total = 0
                to_pay = prix_jour
                total_option += opt_payment_total
                total += opt_payment_total
                last_total += opt_payment_total
            else:
                paiement_anticipe = Options.objects.filter(option_code="P_ANTICIPE", zone= lieu_depart_obj.zone).first()
                opt_payment_name = paiement_anticipe.name
                opt_payment_unit = float(paiement_anticipe.prix) if paiement_anticipe.prix else 0.0
                opt_payment_total = Decimal(paiement_anticipe.prix) * total_days if paiement_anticipe.type_option =="jour" else Decimal(paiement_anticipe.prix)
                to_pay = prix_jour
                total_option += opt_payment_total
                total += opt_payment_total
                last_total += opt_payment_total
        else :
            to_pay = 0
            paiement_anticipe = None
            opt_payment_name = None
            opt_payment_unit = 0
            opt_payment_total = 0
        dbg("17. paiement anticipe:", opt_paiement, "| option:", paiement_anticipe, "| total option:", opt_payment_total, "| to_pay:", to_pay)


        klm_illimite_b = None
        klm_a_illimite = None
        klm_illimite_c = None
        
        if opt_klm == "yes" :
            
            if free_options and free_options[0].get("option_seven") == True:
                klm_a_illimite = Options.objects.filter(option_code="KLM_ILLIMITED", zone= lieu_depart_obj.zone).first()
                opt_klm_a_name = klm_a_illimite.name
                opt_klm_a_unit = 0
                opt_klm_a_total = 0
                opt_klm_a_categorie = klm_a_illimite.categorie.id
            else :
                klm_a_illimite = Options.objects.filter(option_code="KLM_ILLIMITED", zone= lieu_depart_obj.zone).first()
                opt_klm_a_name = klm_a_illimite.name
                opt_klm_a_unit = float(klm_a_illimite.prix) if klm_a_illimite.prix else 0.0
                opt_klm_a_total = klm_a_illimite.prix * total_days if klm_a_illimite.type_tarif == "jour" else klm_a_illimite.prix
                opt_klm_a_categorie = klm_a_illimite.categorie.id

            if free_options and free_options[0].get("option_seven") == True:
                klm_illimite_b = Options.objects.filter(option_code="KLM_ILLIMITED_B", zone= lieu_depart_obj.zone).first()
                opt_klm_b_name = klm_illimite_b.name
                opt_klm_b_unit = 0
                opt_klm_b_total = 0
                opt_klm_b_categorie = klm_illimite_b.categorie.id
            else :
                klm_illimite_b = Options.objects.filter(option_code="KLM_ILLIMITED_B", zone= lieu_depart_obj.zone).first()
                opt_klm_b_name = klm_illimite_b.name
                opt_klm_b_unit = float(klm_illimite_b.prix) if klm_illimite_b.prix else 0.0
                opt_klm_b_total = klm_illimite_b.prix * total_days if klm_illimite_b.type_tarif == "jour" else klm_illimite_b.prix
                opt_klm_b_categorie = klm_illimite_b.categorie.id
            
            if free_options and free_options[0].get("option_seven") == True:
                klm_illimite_c = Options.objects.filter(option_code="KLM_ILLIMITED_C", zone= lieu_depart_obj.zone).first()
                opt_klm_c_name = klm_illimite_c.name
                opt_klm_c_unit = 0
                opt_klm_c_total = 0
                opt_klm_c_categorie = klm_illimite_c.categorie.id
            else :
                klm_illimite_c = Options.objects.filter(option_code="KLM_ILLIMITED_C", zone= lieu_depart_obj.zone).first()
                opt_klm_c_name = klm_illimite_c.name
                opt_klm_c_unit = float(klm_illimite_c.prix) if klm_illimite_c.prix else 0.0
                opt_klm_c_total = klm_illimite_c.prix * total_days if klm_illimite_c.type_tarif == "jour" else klm_illimite_c.prix
                opt_klm_c_categorie = klm_illimite_c.categorie.id

            if vehicule.categorie.id == opt_klm_a_categorie :
                opt_klm = klm_a_illimite
                opt_klm_name = opt_klm_a_name
                opt_klm_unit = opt_klm_a_unit
                opt_klm_total = opt_klm_a_total
            elif vehicule.categorie.id == opt_klm_b_categorie :
                opt_klm = klm_illimite_b
                opt_klm_name = opt_klm_b_name
                opt_klm_unit = opt_klm_b_unit
                opt_klm_total = opt_klm_b_total
            elif vehicule.categorie.id == opt_klm_c_categorie :
                opt_klm = klm_illimite_c
                opt_klm_name = opt_klm_c_name
                opt_klm_unit = opt_klm_c_unit
                opt_klm_total = opt_klm_c_total
            else :
                opt_klm = None
                opt_klm_name = None
                opt_klm_unit = 0
                opt_klm_total = 0
            
            total += opt_klm_total
            last_total += opt_klm_total
            total_option += opt_klm_total

        else :
            opt_klm = None
            opt_klm_name = None
            opt_klm_unit = 0
            opt_klm_total = 0
        dbg("18. klm:", opt_klm, "| name:", opt_klm_name, "| unit:", opt_klm_unit, "| total:", opt_klm_total)

        if opt_protection == "BASE" :
            base_a = Options.objects.filter(option_code="BASE_P_1", zone= lieu_depart_obj.zone).first()
            base_a_name = base_a.name
            base_a_unit = float(base_a.prix) if base_a.prix else 0.0
            base_a_total = Decimal(base_a.prix) * total_days if base_a.type_tarif == "jour" else Decimal(base_a.prix)
            base_a_category = base_a.categorie.id
            base_a_caution = base_a.caution
            base_b = Options.objects.filter(option_code="BASE_P_2", zone= lieu_depart_obj.zone).first()
            base_b_name = base_b.name
            base_b_unit = float(base_b.prix) if base_b.prix else 0.0
            base_b_total = Decimal(base_b.prix) * total_days if base_b.type_tarif == "jour" else Decimal(base_b.prix)
            base_b_category = base_b.categorie.id
            base_b_caution = base_b.caution
            base_c = Options.objects.filter(option_code="BASE_P_3", zone= lieu_depart_obj.zone).first()
            base_c_name = base_c.name
            base_c_unit = float(base_c.prix) if base_c.prix else 0.0
            base_c_total = Decimal(base_c.prix) * total_days if base_c.type_tarif == "jour" else Decimal(base_c.prix)
            base_c_category = base_c.categorie.id
            base_c_caution = base_c.caution

            if vehicule.categorie.id == base_a_category :
                protection = base_a
                protection_name = base_a_name
                protection_unit = base_a_unit
                protection_total = base_a_total
                protection_caution = base_a_caution
            elif vehicule.categorie.id == base_b_category :
                protection = base_b
                protection_name = base_b_name
                protection_unit = base_b_unit
                protection_total = base_b_total
                protection_caution = base_b_caution
            elif vehicule.categorie.id == base_c_category :
                protection = base_c
                protection_name = base_c_name
                protection_unit = base_c_unit
                protection_total = base_c_total
                protection_caution = base_c_caution
            else :
                protection = None
                protection_name = None
                protection_unit = 0
                protection_total = 0
                protection_caution = 0

            total += protection_total
            last_total += protection_total
            total_option += protection_total
        
        elif opt_protection == "STANDART" :
            standart_a = Options.objects.filter(option_code="STANDART_P_1", zone= lieu_depart_obj.zone).first()
            standart_a_name = standart_a.name
            standart_a_unit = float(standart_a.prix) if standart_a.prix else 0.0
            standart_a_total = Decimal(standart_a.prix) * total_days if standart_a.type_tarif == "jour" else Decimal(standart_a.prix)
            standart_a_caution = standart_a.caution

            standart_b = Options.objects.filter(option_code="STANDART_P_2", zone= lieu_depart_obj.zone).first()
            standart_b_name = standart_b.name
            standart_b_unit = float(standart_b.prix) if standart_b.prix else 0.0
            standart_b_total = Decimal(standart_b.prix) * total_days if standart_b.type_tarif == "jour" else Decimal(standart_b.prix)
            standart_b_caution = standart_b.caution
            
            standart_c = Options.objects.filter(option_code="STANDART_P_3", zone= lieu_depart_obj.zone).first()
            standart_c_name = standart_c.name
            standart_c_unit = float(standart_c.prix) if standart_c.prix else 0.0
            standart_c_total = Decimal(standart_c.prix) * total_days if standart_c.type_tarif == "jour" else Decimal(standart_c.prix)
            standart_c_caution = standart_c.caution
            if vehicule.categorie == standart_a.categorie :
                protection = standart_a
                protection_name = standart_a_name
                protection_unit = standart_a_unit
                protection_total = standart_a_total
                protection_caution = standart_a_caution
            elif vehicule.categorie == standart_b.categorie :
                protection = standart_b
                protection_name = standart_b_name
                protection_unit = standart_b_unit
                protection_total = standart_b_total
                protection_caution = standart_b_caution
            elif vehicule.categorie == standart_c.categorie :
                protection = standart_c
                protection_name = standart_c_name
                protection_unit = standart_c_unit
                protection_total = standart_c_total
                protection_caution = standart_c_caution
            else :
                protection = None
                protection_name = None
                protection_unit = 0
                protection_total = 0
                protection_caution = 0
            total += protection_total
            last_total += protection_total
            total_option += protection_total

        elif opt_protection == "MAX" :
            if free_options and free_options[0].get("option_eight") == True:
                max_a = Options.objects.filter(option_code="MAX_P_1", zone= lieu_depart_obj.zone).first()
                max_a_name = max_a.name
                max_a_unit = 0
                max_a_total = 0
                max_a_caution = max_a.caution
            else : 
                max_a = Options.objects.filter(option_code="MAX_P_1", zone= lieu_depart_obj.zone).first()
                max_a_name = max_a.name
                if max_a.type_tarif == "jour" :
                    max_a_total = Decimal(max_a.prix * total_days) if max_a.min_prix < max_a.prix * total_days else Decimal(max_a.min_prix)
                else :
                    max_a_total = Decimal(max_a.prix)  if max_a.min_prix < max_a.prix * total_days else Decimal(max_a.min_prix)
                max_a_unit = float(max_a_total / total_days)
                max_a_caution = max_a.caution
            
            if free_options and free_options[0].get("option_eight") == True:
                max_b = Options.objects.filter(option_code="MAX_P_2", zone= lieu_depart_obj.zone).first()
                max_b_name = max_b.name
                max_b_unit = 0
                max_b_total = 0
                max_b_caution = max_b.caution
            else :
                max_b = Options.objects.filter(option_code="MAX_P_2", zone= lieu_depart_obj.zone).first()
                max_b_name = max_b.name
                
                max_b_unit = float(max_b.prix)
                max_b_total = Decimal(max_b.prix) * total_days if max_b.type_tarif == "jour" else Decimal(max_b.prix)
                max_b_caution = max_b.caution

            if free_options and free_options[0].get("option_eight") == True:
                max_c = Options.objects.filter(option_code="MAX_P_3", zone= lieu_depart_obj.zone).first()
                max_c_name = max_c.name
                max_c_unit = 0
                max_c_total = 0
                max_c_caution = max_c.caution
            else :
                max_c = Options.objects.filter(option_code="MAX_P_3", zone= lieu_depart_obj.zone).first()
                max_c_name = max_c.name
                max_c_unit = float(max_c.prix)
                max_c_total = Decimal(max_c.prix) * total_days if max_c.type_tarif == "jour" else Decimal(max_c.prix)
                max_c_caution = max_c.caution
            
            if vehicule.categorie == max_a.categorie :
                protection = max_a
                protection_name = max_a_name
                protection_unit = max_a_unit
                protection_total = max_a_total
                protection_caution = max_a_caution
            elif vehicule.categorie == max_b.categorie :
                protection = max_b
                protection_name = max_b_name
                protection_unit = max_b_unit
                protection_total = max_b_total
                protection_caution = max_b_caution
            elif vehicule.categorie == max_c.categorie :
                protection = max_c
                protection_name = max_c_name
                protection_unit = max_c_unit
                protection_total = max_c_total
                protection_caution = max_c_caution
            else :
                protection = None
                protection_name = None
                protection_unit = 0
                protection_total = 0
                protection_caution = 0

            if "VIP" in client.categorie_client.name :
                protection_unit = 0
                protection_total = 0
            elif protection_total < 30 :
                protection_total = 30
                
            total += protection_total
            last_total += protection_total
            total_option += protection_total

        else :
            protection = None
            protection_name = None
            protection_unit = 0
            protection_total = 0
            protection_caution = 0
        dbg("19. protection:", opt_protection, "->", protection, "| unit:", protection_unit, "| total:", protection_total, "| caution:", protection_caution)

        if opt_carburant == "yes":
            if free_options and free_options[0].get("option_two") == True:
                carburant = Options.objects.filter(option_code="P_CARBURANT", zone= lieu_depart_obj.zone).first()
                carburant_name = carburant.name
                carburant_unit = 0
                carburant_total = 0
                total += carburant_total
                last_total += carburant_total
                total_option += carburant_total
            else:
                carburant = Options.objects.filter(option_code="P_CARBURANT", zone= lieu_depart_obj.zone).first()
                carburant_name = carburant.name
                carburant_unit = float(carburant.prix) if carburant.prix else 0.0
                carburant_total = Decimal(carburant.prix) * total_days if carburant.type_tarif == "jour" else Decimal(carburant.prix)
                total += carburant_total
                last_total += carburant_total
                total_option += carburant_total
        else :
            carburant = None
            carburant_name = None
            carburant_unit = 0
            carburant_total = 0
        dbg("20. carburant:", carburant, "| total:", carburant_total)

        if opt_sb_a == "yes":
            if free_options and free_options[0].get("option_three") == True:
                sb_a = Options.objects.filter(option_code="S_BEBE_5", zone= lieu_depart_obj.zone).first()
                sb_a_name = sb_a.name
                sb_a_unit = 0
                sb_a_total = 0
                total += sb_a_total
                last_total += sb_a_total
                total_option += sb_a_total
            else :
                sb_a = Options.objects.filter(option_code="S_BEBE_5", zone= lieu_depart_obj.zone).first()
                sb_a_name = sb_a.name
                sb_a_unit = float(sb_a.prix) if sb_a.prix else 0.0
                sb_a_total = Decimal(sb_a.prix) * total_days if sb_a.type_tarif == "jour" else Decimal(sb_a.prix)
                total += sb_a_total
                last_total += sb_a_total
                total_option += sb_a_total 
        else :
            sb_a = None
            sb_a_name = None
            sb_a_unit = 0
            sb_a_total = 0
        
        if opt_sb_b == "yes":
            if free_options and free_options[0].get("option_four") == True:
                sb_b = Options.objects.filter(option_code="S_BEBE_13", zone= lieu_depart_obj.zone).first()
                sb_b_name = sb_b.name
                sb_b_unit = 0
                sb_b_total = 0
                total += sb_b_total 
                last_total += sb_b_total
                total_option += sb_b_total
            else:
                sb_b = Options.objects.filter(option_code="S_BEBE_13", zone= lieu_depart_obj.zone).first()
                sb_b_name = sb_b.name
                sb_b_unit = float(sb_b.prix) if sb_b.prix else 0.0
                sb_b_total = Decimal(sb_b.prix) * total_days if sb_b.type_tarif == "jour" else Decimal(sb_b.prix)
                total += sb_b_total 
                last_total += sb_b_total
                total_option += sb_b_total

        else :
            sb_b = None
            sb_b_name = None
            sb_b_unit = 0
            sb_b_total = 0
        
        if opt_sb_c == "yes":
            if free_options and free_options[0].get("option_five") == True:
                sb_c = Options.objects.filter(option_code="S_BEBE_18", zone= lieu_depart_obj.zone).first()
                sb_c_name = sb_c.name
                sb_c_unit = 0
                sb_c_total = 0
                total += sb_c_total
                last_total += sb_c_total
                total_option += sb_c_total
            else:
                sb_c = Options.objects.filter(option_code="S_BEBE_18", zone= lieu_depart_obj.zone).first()
                sb_c_name = sb_c.name
                sb_c_unit = float(sb_c.prix) if sb_c.prix else 0.0
                sb_c_total = Decimal(sb_c.prix) * total_days if sb_c.type_tarif == "jour" else Decimal(sb_c.prix)
                total += sb_c_total
                last_total += sb_c_total
                total_option += sb_c_total
        else :
            sb_c = None
            sb_c_name = None
            sb_c_unit = 0
            sb_c_total = 0
        dbg("21. sieges bebe: a=", sb_a_total, "b=", sb_b_total, "c=", sb_c_total)

        if opt_nd_driver == "yes":
            if nd_driver_id :
                
                nd_driver = ListeClient.objects.filter(id=nd_driver_id).first()
                nd_driver_name = nd_driver.name
                nd_driver_date_permis = nd_driver.date_de_permis
                nd_driver_birthday = nd_driver.date_de_naissance
                nd_driver_phone = nd_driver.telephone
                nd_driver_email = nd_driver.email
                nd_driver_risque = nd_driver.risque
                nd_driver_prime = nd_driver.code_prime
                nd_driver_category = nd_driver.categorie_client
                nd_driver_solde = nd_driver.solde

                if free_options and free_options[0].get("option_one") == True:
                    nd_driver_opt = Options.objects.filter(option_code="ND_DRIVER", zone= lieu_depart_obj.zone).first()
                    nd_driver_opt_name = nd_driver_opt.name
                    nd_driver_opt_unit = 0
                    nd_driver_opt_total = 0
                    total += nd_driver_opt_total
                    last_total += nd_driver_opt_total
                    total_option += nd_driver_opt_total
                else:
                    nd_driver_opt = Options.objects.filter(option_code="ND_DRIVER", zone= lieu_depart_obj.zone).first()
                    nd_driver_opt_name = nd_driver_opt.name
                    nd_driver_opt_unit = float(nd_driver_opt.prix) if nd_driver_opt.prix else 0.0
                    nd_driver_opt_total = Decimal(nd_driver_opt.prix) * total_days if nd_driver_opt.type_tarif == "jour" else nd_driver_opt.prix
                    total += nd_driver_opt_total
                    last_total += nd_driver_opt_total
                    total_option += nd_driver_opt_total
            else :
                return JsonResponse({"error": "nd client invalides."}, status=400)
        else :
            nd_driver = None
            nd_driver_name = None
            nd_driver_date_permis = None
            nd_driver_birthday = None
            nd_driver_phone = None
            nd_driver_email = None
            nd_driver_risque = None
            nd_driver_prime = None
            nd_driver_category = None
            nd_driver_solde = 0
            nd_driver_opt = None
            nd_driver_opt_name = None
            nd_driver_opt_unit = 0
            nd_driver_opt_total = 0
        dbg("22. 2nd conducteur:", nd_driver, "| option total:", nd_driver_opt_total)
        dbg("22. total_option:", total_option, "| total:", total, "| last_total:", last_total)

        taux_change = TauxChange.objects.get(id=2)
        change = taux_change.montant
        dbg("23. taux change:", change)

        if prime_code:
            parent_client = ListeClient.objects.filter(code_prime=prime_code).first() 
            if parent_client :
                resa_client = Reservation.objects.filter(client=parent_client).first()
                client_resa = Reservation.objects.filter(client=client).first()
                if resa_client and not client_resa:
                    parent_sold = SoldeParrainage.objects.filter(name="Solde Parrainage").first()
                    prime_red = float(parent_sold.parrain_solde) if parent_sold.parrain_solde is not None else 0
                    last_total = float(last_total) - float(prime_red) 
                else :
                    prime_red = 0
        dbg("24. prime_code:", prime_code, "| parrain:", parent_client, "| prime_red:", prime_red, "| last_total:", last_total)

        kilometrage_autorise = 0

        if "VIP" in client.categorie_client.name:
            kilometrage_autorise = total_days * 275
        else:
            kilometrage_autorise = total_days * 250
        dbg("25. kilometrage_autorise:", kilometrage_autorise)
        dbg("25. AVANT CREATE -> total:", total, "| total_afficher:", total_afficher, "| last_total:", last_total, "| total_afficher_red:", total_afficher_red)

        reservation = Reservation.objects.create(
            create_date=timezone.now(),
            status="en_attend",
            etat_reservation="reserve",
            type_caution="espece",
            date_heure_debut = date_heure_debut ,
            date_heure_fin = date_heure_fin,
            date_depart_char = date_debut_char,
            date_retour_char = date_fin_char,
            heure_depart_char = heure_debut_char,
            heure_retour_char = heure_fi_char,
            du_au = du_au_string,
            nbr_jour_reservation = total_days,
            duree_dereservation = duree,
            lieu_depart = depart,
            zone = depart.zone,
            address_fr = depart.address,
            address_en = depart.address_en,
            address_ar = depart.address_ar,
            lieu_retour = retour,
            depart_retour = depart_retour_string,
            vehicule = vehicule,
            modele = vehicule.modele,
            categorie = vehicule.categorie,
            carburant = vehicule.carburant,
            matricule = vehicule.matricule,
            numero = vehicule.numero,
            model_name = vehicule.model_name,
            marketing_text_fr = vehicule.marketing_text_fr,
            photo_link_nd = vehicule.photo_link_nd,
            photo_link = vehicule.photo_link,
            nombre_deplace = vehicule.nombre_deplace,
            nombre_de_porte = vehicule.nombre_de_porte,
            nombre_de_bagage = vehicule.nombre_de_bagage,
            boite_vitesse = vehicule.boite_vitesse,
            age_min = vehicule.age_min,
            client = client,
            client_create_date = client.create_date if client.create_date is not None else None,
            nom = client.nom,
            prenom = client.prenom,
            email = client.email,
            date_de_naissance = client.date_de_naissance,
            permis_date=client.date_de_permis,
            mobile = client.mobile,
            telephone = client.telephone,
            risque = client.risque,
            note = client.note,
            categorie_client = client.categorie_client,
            code_prime = client.code_prime,
            solde = client.solde,
            nom_nd_condicteur = nd_driver.nom if nd_driver else None,
            prenom_nd_condicteur = nd_driver.prenom if nd_driver else None,
            date_de_permis=nd_driver_date_permis if nd_driver else None,
            date_nd_condicteur=nd_driver_birthday if nd_driver else None, 
            email_nd_condicteur=nd_driver_email if nd_driver else None, 
            opt_klm = opt_klm ,
            opt_klm_name = opt_klm_name,
            opt_klm_price = float(opt_klm_unit) if opt_klm_unit else 0.00,
            opt_klm_total = Decimal(opt_klm_total) if opt_klm_total else 0,
            opt_payment = paiement_anticipe,
            opt_payment_name = opt_payment_name,
            opt_payment_price = float(opt_payment_unit) if opt_payment_unit else 0.00,
            opt_payment_total = Decimal(opt_payment_total) if opt_payment_total else 0,
            opt_protection = protection,
            opt_protection_name = protection_name,
            opt_protection_caution= Decimal(protection_caution) if protection_caution else 0,
            opt_protection_price=float(protection_unit) if protection_unit else 0.00,
            opt_protection_total=Decimal(protection_total) if protection_total else 0,
            opt_nd_driver=nd_driver_opt,
            opt_nd_driver_name=nd_driver_opt_name,
            opt_nd_driver_price=float(nd_driver_opt_unit) if nd_driver_opt_unit else 0.00,
            opt_nd_driver_total=Decimal(nd_driver_opt_total) if nd_driver_opt_total else 0,
            opt_plein_carburant=carburant,
            opt_plein_carburant_name=carburant_name,
            opt_plein_carburant_prix= float(carburant_unit) if carburant_unit else 0.00,
            opt_plein_carburant_total=Decimal(carburant_total) if carburant_total else 0,
            opt_siege_a = sb_a,
            opt_siege_a_name=sb_a_name,
            opt_siege_a_prix=float(sb_a_unit) if sb_a_unit else 0.00,
            opt_siege_a_total=Decimal(sb_a_total) if sb_a_total else 0,
            opt_siege_b = sb_b,
            opt_siege_b_name= sb_b_name,
            opt_siege_b_prix=float(sb_b_unit) if sb_b_unit else 0.00,
            opt_siege_b_total=Decimal(sb_b_total) if sb_b_total else 0,
            opt_siege_c=sb_c,
            opt_siege_c_prix=float(sb_c_unit) if sb_c_unit else 0.00,
            opt_siege_c_name=sb_c_name,
            opt_siege_c_total=Decimal(sb_c_total) if sb_c_unit else 0,
            num_vol=num_vol,
            frais_de_dossier = Decimal(frais_dossier.prix),
            prix_jour = Decimal(prix_jour),
            nbr_jour_one = Decimal(total_days),
            frais_de_livraison = Decimal(frais_liv),
            supplements = Decimal(supp_total) ,
            retour_tard = Decimal(ecart_montant),
            total_afficher = Decimal(total_afficher),
            prix_jour_afficher = float(prix_unitaire),
            options_total = Decimal(total_option),
            total = Decimal(total) ,
            reduction = client_red_pr if  client_red_pr > promo_value else promo_value,
            type_reduction = type_reduction,
            valeur_reduction = valeur_reduction,
            total_afficher_reduit = Decimal(total_afficher_red),
            prix_jour_afficher_reduit = float(last_prix_unitaire),
            total_reduit = Decimal(last_total),
            total_reduit_euro = float(last_total),
            reste_payer = float(last_total),
            exchange_amount = float(change),
            country_code = pays_drapeau,
            check_list = "non",
            avis_google = "non",
            avis_tustpilot = "non",
            avis_tripadvisor = "non",
            update_category = "non",
            feuil_red = - prime_red,
            parrain = parent_client,
            kilometrage_autorise = kilometrage_autorise,
            solde_utilise = solde_consome,
            promotion = promotions if promo_value and promo_value > client_red_pr else None
        )  

        enregistrer_historique_statut(reservation, "creation", None, reservation.status,
                                      "backoffice" if data.get("did_by") else "client", did_by=data.get("did_by"))
        if reservation.status == "confirmee":
            notif_reservation_confirmee(reservation)

        montant_a_paye = to_pay if to_pay>0 else last_total
        dbg("26. reservation creee id:", reservation.id, "name:", reservation.name, "| montant_a_paye:", montant_a_paye)

        if ccountry_code == "DZ" :
            dbg("27. pays DZ -> pas de paiement")
            return JsonResponse({"payment":False,"message": "Réservation créée avec succès.", "reservation_id": reservation.id}, status=201)
        
        else :
            request_factory = RequestFactory()
            fake_request = request_factory.post(
                path="/create-payment-session-reservation/",
                data=json.dumps({
                    "product_name": f"Réservation N° : {reservation.name}",
                    "description": f"Réservation du {reservation.model_name} du {date_depart} à {heure_depart} au {date_retour} à {heure_retour}",
                    "images": [vehicule.modele.photo_link_pay] if vehicule.modele.photo_link_pay else [],
                    "unit_amount": int(float(montant_a_paye) * 100),
                    "quantity": 1,
                    "currency": "eur",
                    "reservation_id": reservation.id,
                    "montant_total":float(last_total),
                    "montant_paye":float(montant_a_paye),
                    "email": reservation.email,
                    "token":token

                }),
                content_type="application/json"
            )
            payment_session_response = create_payment_session_reservation(fake_request)
            dbg("27. reponse paiement:", payment_session_response.status_code, payment_session_response.content)
            if payment_session_response.status_code == 200:
                payment_session_data = json.loads(payment_session_response.content)
                session_id = payment_session_data.get("session_id", "")
                payment_url = payment_session_data.get("url", "")
                return JsonResponse({"payment":True,"message": "Réservation créée avec succès.", "reservation_id": reservation.id, "session_id": session_id, "payment_url": payment_url}, status=201)
            else:
                return JsonResponse({"payment":False,"error": "Échec de la création de la session de paiement.", "response": payment_session_response.content.decode('utf-8')}, status=500)
    except json.JSONDecodeError:
        dbg("ERREUR JSON invalide")
        return JsonResponse({"error": "Données JSON invalides."}, status=400)
    except Exception as e:
        import traceback  # DEBUG
        dbg("EXCEPTION:", repr(e))
        traceback.print_exc()
        return JsonResponse({"error": str(e)}, status=500)

@csrf_exempt
def create_payment_session_reservation(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "Only POST requests are allowed"}, status=405)

        data = json.loads(request.body)
        product_name = data.get("product_name")
        description = data.get("description")
        images = data.get("images", [])
        unit_amount = data.get("unit_amount")
        quantity = data.get("quantity")
        currency = data.get("currency", "eur")
        reservation_id = data.get("reservation_id")
        customer_email = data.get("email")
        token = data.get("token")


        if not all([product_name, description, unit_amount, quantity]):
            return JsonResponse({"error": "Missing required fields"}, status=400)

        unit_amount = int(unit_amount)
        quantity = int(quantity)

        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": currency,
                        "product_data": {
                            "name": product_name,
                            "description": description,
                            "images": images,
                        },
                        "unit_amount": unit_amount,
                    },
                    "quantity": quantity,
                },
            ],
            mode="payment",
            success_url=f"{settings.SITE_BASE_URL}/confirmation/{reservation_id}?token={token}",
            cancel_url=f"{settings.SITE_BASE_URL}/cancel",
            customer_email=customer_email,
            metadata={
                "reservation_id": str(reservation_id),
                "montant_total": str(data.get("montant_total", 0)), 
                "montant_paye": str(data.get("montant_paye", 0)),
                "type":"reservation"
            }
        )

        return JsonResponse({"session_id": checkout_session.id, "url": checkout_session.url}, status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@csrf_exempt
def stripe_webhook_reservation_(request):
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")
    print("SECRET UTILISÉ:", settings.STRIPE_WEBHOOK_SECRET)
    endpoint_secret = settings.STRIPE_WEBHOOK_SECRET 


    try:
        event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
    except ValueError:
        return JsonResponse({"error": "Invalid payload"}, status=400)
    except stripe.error.SignatureVerificationError:
        return JsonResponse({"error": "Invalid signature"}, status=400)

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        type_id = session.get("metadata", {}).get("type")

        if type_id == "reservation":
            print("========== [WEBHOOK RESERVATION] DÉBUT ==========")
            try:
                reservation_id = session.get("metadata", {}).get("reservation_id")
                montant_total = session.get("metadata", {}).get("montant_total")
                montant_paye = session.get("metadata", {}).get("montant_paye")
                print(f"[DEBUG] reservation_id={reservation_id!r} montant_total={montant_total!r} montant_paye={montant_paye!r}")

                montant_total = float(montant_total) if montant_total else 0
                montant_paye = float(montant_paye) if montant_paye else 0
                montant_paye_dec = Decimal(montant_paye) if montant_paye else Decimal("0.00")
                print(f"[DEBUG] montant_total={montant_total} montant_paye={montant_paye} montant_paye_dec={montant_paye_dec}")

                reservation = Reservation.objects.filter(id=reservation_id).first()
                print(f"[DEBUG] reservation trouvée ? -> {reservation}")
                if not reservation:
                    print(f"[ERREUR] AUCUNE réservation avec id={reservation_id!r} en base PROD")
                    return JsonResponse({"status": "reservation not found"}, status=200)

                print(f"[DEBUG] status actuel = {reservation.status!r}")
                if reservation.status != "confirmee":
                    statut_avant_historique = reservation.status
                    reservation.status = "confirmee"
                    reservation.montant_paye = montant_paye_dec
                    reservation.reste_payer = float(reservation.total_reduit_euro) - float(montant_paye_dec)
                    reservation.save()
                    print("[DEBUG] ✅ status passé à 'confirmee' et sauvegardé")
                    enregistrer_historique_statut(reservation, "changement_statut", statut_avant_historique, "confirmee", "systeme")
                    notif_reservation_confirmee(reservation)

                    print(f"[DEBUG] parrain={reservation.parrain!r} feuil_red={reservation.feuil_red!r}")
                    if reservation.parrain and reservation.feuil_red != 0:
                        solde_rec = SoldeParrainage.objects.filter(id=1).first()
                        print(f"[DEBUG] solde_rec (id=1) = {solde_rec!r}")
                        HistoriqueSolde.objects.create(
                            client=reservation.client, reservation=reservation,
                            create_date=timezone.now(), montant=solde_rec.parrain_solde, type="filleul",
                        )
                        HistoriqueSolde.objects.create(
                            client=reservation.client, reservation=reservation,
                            create_date=timezone.now(), montant=solde_rec.parrain_solde, type="consomation",
                        )
                        print("[DEBUG] ✅ historiques parrainage créés")

                    print(f"[DEBUG] solde_utilise = {reservation.solde_utilise!r}")
                    if reservation.solde_utilise and reservation.solde_utilise > 0:
                        reservation.client.solde = reservation.client.solde - reservation.solde_utilise
                        reservation.client.save()
                        HistoriqueSolde.objects.create(
                            client=reservation.client, reservation=reservation,
                            create_date=timezone.now(), montant=reservation.solde_utilise, type="consomation",
                        )
                        print("[DEBUG] ✅ solde client mis à jour")

                    print("[DEBUG] --- préparation des dates ---")
                    date_heure_depart = reservation.date_heure_debut
                    date_heure_retour = reservation.date_heure_fin
                    date_debut = date_heure_depart.strftime("%d %B %Y")
                    heure_debut = date_heure_depart.strftime("%H:%M")
                    date_fin = date_heure_retour.strftime("%d %B %Y")
                    heure_fin = date_heure_retour.strftime("%H:%M")
                    print(f"[DEBUG] dates OK: {date_debut} {heure_debut} -> {date_fin} {heure_fin}")

                    print("[DEBUG] --- récupération TauxChange id=2 ---")
                    taux = TauxChange.objects.filter(id=2).first()
                    print(f"[DEBUG] taux (id=2) = {taux!r}")
                    taux_change = taux.montant
                    print(f"[DEBUG] taux_change = {taux_change}")

                    print(f"[DEBUG] lieu_depart={reservation.lieu_depart!r} lieu_retour={reservation.lieu_retour!r}")
                    print(f"[DEBUG] client={reservation.client!r} email={reservation.email!r}")

                    print("[DEBUG] --- rendu du template email ---")
                    sujet = f"Confirmation de votre reservation N°= {reservation.name}"
                    expediteur = settings.DEFAULT_FROM_EMAIL
                    html_message = render_to_string('email/confirmation_email.html', {
                        "id": reservation.id,
                        "referance": reservation.name,
                        "mobile_one": reservation.lieu_depart.mobile,
                        "adresse_one": reservation.lieu_depart.address,
                        "mobile_two": reservation.lieu_retour.mobile,
                        "adresse_two": reservation.lieu_retour.address,
                        'client': reservation.client.nom,
                        'client_prenom': reservation.client.prenom,
                        'durrée': reservation.duree_dereservation,
                        'model_name': reservation.model_name,
                        'reste_paye': round((float(montant_total or 0) - float(montant_paye or 0)) * float(taux_change), 2),
                        'caution': round(float(reservation.opt_protection_caution or 0) * float(taux_change), 2),
                        "date_depart_char": reservation.date_depart_char,
                        "date_retour_char": reservation.date_retour_char,
                        "heure_depart_char": reservation.heure_depart_char,
                        "heure_retour_char": reservation.heure_retour_char,
                        'date_depart': date_debut,
                        'heure_depart': heure_debut,
                        'date_retoure': date_fin,
                        'haure_retour': heure_fin,
                        'lieu_depart': reservation.lieu_depart.name,
                        'lieu_depart_id': f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
                        'lieu_retour': reservation.lieu_retour.name,
                        'lieu_retour_id': f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
                        'base_url': settings.API_BASE_URL,
                    })
                    print("[DEBUG] ✅ template rendu")

                    print(f"[DEBUG] --- envoi email à {reservation.email} via {expediteur} ---")
                    send_mail_historique(reservation.id, "confirmation", 
                        sujet, strip_tags(html_message), expediteur,
                        [reservation.email], html_message=html_message, fail_silently=False,
                    )
                    print("[DEBUG] ✅ email envoyé")

                    montant_total_dec = Decimal(montant_total) if montant_total else Decimal("0.00")
                    montant_paye_dec2 = Decimal(montant_paye) if montant_paye else Decimal("0.00")
                    taux_change = Decimal(taux.montant) if taux else Decimal("1.00")

                    print("[DEBUG] --- création Payment ---")
                    payment = Payment.objects.create(
                        reservation=reservation, vehicule=reservation.vehicule, modele=reservation.modele,
                        zone=reservation.lieu_depart.zone, total_reduit_euro=montant_total_dec,
                        montant=montant_paye_dec2, montant_dzd=0,
                        montant_eur_dzd=montant_paye_dec2 * taux_change, montant_dzd_eur=0,
                        note="Paiement effectué via Stripe",
                        total_reduit_dinar=montant_total_dec * taux_change,
                        ecart_eur=montant_total_dec - montant_paye_dec2,
                        ecart_da=(montant_total_dec - montant_paye_dec2) * taux_change,
                        mode_paiement="carte", total_encaisse=montant_paye_dec2,
                    )
                    print(f"[DEBUG] ✅ Payment créé id={payment.id}")

                    print(f"[DEBUG] opt_protection={reservation.opt_protection!r}")
                    print("[DEBUG] --- création Livraison (livraison) ---")
                    livraison = Livraison.objects.create(
                        reservation=reservation, name=reservation.name,
                        opt_protection_caution=reservation.opt_protection.caution,
                        opt_protection=reservation.opt_protection.name,
                        opt_carburant=reservation.opt_plein_carburant,
                        opt_carburant_check=True if reservation.opt_plein_carburant else False,
                        opt_klm=reservation.opt_klm,
                        opt_klm_check=True if reservation.opt_klm else False,
                        opt_nd_driver=reservation.opt_nd_driver,
                        opt_nd_driver_check=True if reservation.opt_nd_driver else False,
                        opt_sb_a=reservation.opt_siege_a,
                        opt_sb_a_check=True if reservation.opt_siege_a else False,
                        opt_sb_b=reservation.opt_siege_b,
                        opt_sb_b_check=True if reservation.opt_siege_b else False,
                        opt_sb_c=reservation.opt_siege_c,
                        opt_sb_c_check=True if reservation.opt_siege_c else False,
                        status=reservation.status,
                        date_heure_debut=reservation.date_heure_debut,
                        date_heure_fin=reservation.date_heure_fin,
                        date_de_reservation=reservation.create_date,
                        nbr_jour_reservation=reservation.nbr_jour_reservation,
                        duree_dereservation=reservation.duree_dereservation,
                        lieu_depart=reservation.lieu_depart, zone=reservation.zone,
                        lieu_retour=reservation.lieu_retour, lieu_retour_zone=reservation.lieu_retour.zone,
                        vehicule=reservation.vehicule, modele=reservation.modele,
                        carburant=reservation.carburant, client=reservation.client,
                        nom=reservation.nom, prenom=reservation.prenom, email=reservation.email,
                        mobile=reservation.mobile, total_reduit_euro=reservation.reste_payer,
                        total_payer=reservation.reste_payer, stage='reserve', lv_type="livraison",
                        action_lieu=reservation.lieu_depart.name, action_date=reservation.date_heure_debut,
                        date_depart_char_lv=reservation.date_depart_char or None,
                        date_retour_char_lv=reservation.date_retour_char or None,
                        heure_depart_char_lv=reservation.heure_depart_char or None,
                        heure_retour_char_lv=reservation.heure_retour_char or None,
                        num_vol=reservation.num_vol or None,
                        payer_type='espece', type_caution='en_ligne',
                        categorie_client=reservation.categorie_client,
                    )
                    print(f"[DEBUG] ✅ Livraison créée id={livraison.id}")

                    print("[DEBUG] --- création Livraison (restitution) ---")
                    restitution = Livraison.objects.create(
                        reservation=reservation, name=reservation.name,
                        opt_protection_caution=reservation.opt_protection.caution,
                        opt_protection=reservation.opt_protection.name,
                        opt_carburant=reservation.opt_plein_carburant,
                        opt_carburant_check=True if reservation.opt_plein_carburant else False,
                        opt_klm=reservation.opt_klm,
                        opt_klm_check=True if reservation.opt_klm else False,
                        opt_nd_driver=reservation.opt_nd_driver,
                        opt_nd_driver_check=True if reservation.opt_nd_driver else False,
                        opt_sb_a=reservation.opt_siege_a,
                        opt_sb_a_check=True if reservation.opt_siege_a else False,
                        opt_sb_b=reservation.opt_siege_b,
                        opt_sb_b_check=True if reservation.opt_siege_b else False,
                        opt_sb_c=reservation.opt_siege_c,
                        opt_sb_c_check=True if reservation.opt_siege_c else False,
                        status=reservation.status,
                        date_heure_debut=reservation.date_heure_debut,
                        date_heure_fin=reservation.date_heure_fin,
                        date_de_reservation=reservation.create_date,
                        nbr_jour_reservation=reservation.nbr_jour_reservation,
                        duree_dereservation=reservation.duree_dereservation,
                        lieu_depart=reservation.lieu_depart, zone=reservation.zone,
                        lieu_retour=reservation.lieu_retour, lieu_retour_zone=reservation.lieu_retour.zone,
                        vehicule=reservation.vehicule, modele=reservation.modele,
                        carburant=reservation.carburant, client=reservation.client,
                        nom=reservation.nom, prenom=reservation.prenom, email=reservation.email,
                        mobile=reservation.mobile, total_reduit_euro=reservation.reste_payer,
                        total_payer=reservation.reste_payer, stage='reserve', lv_type="restitution",
                        action_lieu=reservation.lieu_retour.name, action_date=reservation.date_heure_fin,
                        date_depart_char_lv=reservation.date_depart_char or None,
                        date_retour_char_lv=reservation.date_retour_char or None,
                        heure_depart_char_lv=reservation.heure_depart_char or None,
                        heure_retour_char_lv=reservation.heure_retour_char or None,
                        num_vol=reservation.num_vol or None,
                        payer_type='espece', type_caution='en_ligne',
                        categorie_client=reservation.categorie_client,
                    )
                    print(f"[DEBUG] ✅ Restitution créée id={restitution.id}")
                    print(f"[DEBUG] 🎉 Traitement COMPLET pour reservation ID: {reservation_id}")
                else:
                    print(f"[DEBUG] ⏭️ status déjà 'confirmee' -> bloc sauté (retry Stripe ?)")

            except Exception as e:
                print("========== [WEBHOOK RESERVATION] ❌ EXCEPTION ==========")
                print(f"[ERREUR] {type(e).__name__}: {e}")
                traceback.print_exc()
                print("=======================================================")
            print("========== [WEBHOOK RESERVATION] FIN ==========")
            
        elif type_id == "verify_calculate":
            session = event["data"]["object"]
            reservation_id = session.get("metadata", {}).get("reservation_id")
            lieu_depart_id = session.get("metadata", {}).get("lieu_depart_id")
            lieu_retour_id = session.get("metadata", {}).get("lieu_retour_id")
            date_depart = session.get("metadata", {}).get("date_depart")
            heure_depart = session.get("metadata", {}).get("heure_depart")
            date_retour = session.get("metadata", {}).get("date_retour")
            heure_retour = session.get("metadata", {}).get("heure_retour")
            montant_paye = session.get("metadata", {}).get("montant_paye")
            did_by = session.get("metadata", {}).get("did_by") or 52
            auteur_did_by = session.get("metadata", {}).get("did_by")

            reservation = Reservation.objects.get(id=reservation_id)

            if reservation.changes == "yes":

                taux = TauxChange.objects.filter(id=2).first()
                taux_change = taux.montant

                montant = float(montant_paye)/100

                payment = Payment.objects.create(
                    reservation=reservation,
                    vehicule=reservation.vehicule,  
                    modele=reservation.modele,  
                    zone=reservation.lieu_depart.zone,  
                    total_reduit_euro=float(reservation.total_reduit_euro),
                    montant=montant,
                    montant_dzd=0,
                    montant_eur_dzd=montant * float(taux_change),
                    montant_dzd_eur=0,  
                    note="Complement effectué via Stripe",  
                    total_reduit_dinar=float(reservation.total_reduit_euro) * float(taux_change),
                    ecart_eur=float(reservation.reste_payer) - montant,
                    ecart_da=(float(reservation.reste_payer) - montant) * float(taux_change),
                    mode_paiement="carte", 
                    total_encaisse = float(reservation.montant_paye) + montant,  
                )
                payment.save()

                resultats = verify_and_do(
                    ref=reservation.name,
                    lieu_depart = lieu_depart_id,
                    lieu_retour = lieu_retour_id,
                    date_depart = date_depart,
                    heure_depart = heure_depart,
                    date_retour = date_retour,
                    heure_retour = heure_retour,
                    backoffice = "yes",
                    did_by = did_by ,
                    payment = None,
                    amount__paid = Decimal(str(montant)),
                    auteur_did_by = auteur_did_by
                )
            reservation.refresh_from_db() 
            
            reservation.changes = "no"
            reservation.montant_paye += Decimal(str(montant))
            reservation.reste_payer = reservation.reste_payer - Decimal(str(montant))
            reservation.save()

            livraisons = Livraison.objects.filter(reservation=reservation)
            for liv in livraisons:
                liv.total_reduit_euro = reservation.reste_payer - Decimal(str(montant))
                liv.save()

            print(f"Paiement réussi pour la modification du réservation ID: {reservation_id}")
        elif type_id == "protection":
            session = event["data"]["object"]
            reservation_id = session.get("metadata", {}).get("reservation_id")
            to_pay = session.get("metadata", {}).get("to_pay")
            protection_id = session.get("metadata", {}).get("protection_id")
            

            protection = Options.objects.get(id=protection_id)
            reservation = Reservation.objects.get(id=reservation_id)
            old_total = reservation.total_reduit_euro
            actual_protection = reservation.opt_protection
            caution_actual = reservation.opt_protection_caution

            historique_options_avant = snapshot_historique_options(reservation)
            reservation.opt_protection = protection 
            reservation.opt_protection_name = protection.name
            reservation.opt_protection_price = protection.prix if protection.prix * reservation.nbr_jour_reservation >= protection.min_prix else protection.min_prix / reservation.nbr_jour_reservation
            reservation.opt_protection_total = protection.prix * reservation.nbr_jour_reservation if protection.prix * reservation.nbr_jour_reservation >= protection.min_prix else protection.min_prix
            reservation.opt_protection_caution = protection.caution
            reservation.opt_protection_date = date.today()

            
            reservation.total_reduit_euro += Decimal(to_pay)
            reservation.montant_paye += Decimal(to_pay)
            reservation.reste_payer = Decimal(reservation.total_reduit_euro) - Decimal(reservation.montant_paye)

            reservation.save()

            livraison = Livraison.objects.filter(reservation=reservation)
            for lv in livraison:
                lv.opt_protection_caution = reservation.opt_protection_caution
                lv.opt_protection = reservation.opt_protection.name if reservation.opt_protection else None
                lv.save()
            enregistrer_historique_options(reservation, historique_options_avant)

            taux = TauxChange.objects.filter(id=2).first()
            taux_change = taux.montant

            payment = Payment.objects.create(
                reservation=reservation,
                vehicule=reservation.vehicule,  
                modele=reservation.modele,  
                zone=reservation.lieu_depart.zone,  
                total_reduit_euro=float(reservation.total_reduit_euro),
                montant=Decimal(to_pay),
                montant_dzd=0,
                montant_eur_dzd=float(to_pay) * float(taux_change),
                montant_dzd_eur=0,  
                note="Complement effectué via Stripe",  
                total_reduit_dinar=float(reservation.total_reduit_euro) * float(taux_change),
                ecart_eur=float(reservation.reste_payer) - float(to_pay),
                ecart_da=(float(reservation.reste_payer) - float(to_pay)) * float(taux_change),
                mode_paiement="carte", 
                total_encaisse = float(reservation.montant_paye) + float(to_pay),  
            )
            payment.save()

            protection_char = None
            new_protection_char = None

            if actual_protection and "MAX" in actual_protection.option_code:
                protection_char = "Maximale"
            elif actual_protection and "STANDART" in actual_protection.option_code:
                protection_char = "Standart"
            else:
                protection_char = "Basique"

            if "MAX" in reservation.opt_protection.option_code:
                new_protection_char = "Maximale"
            elif "STANDART" in reservation.opt_protection.option_code:
                new_protection_char = "Standart"
            else:
                new_protection_char = "Basique"

            livraison = Livraison.objects.filter(reservation=reservation)

            caution_record = GestionCaution.objects.filter(reservation=reservation).first()

            if caution_record:
                to_refund = caution_actual - protection.caution
                if to_refund > 0:
                    fake_request = RequestFactory().post(
                        "/refund-caution/",
                        data=json.dumps({
                            "caution_id": caution_record.id,
                            "montant_remboursement": to_refund,
                            "changement": "yes"
                        }),
                        content_type="application/json"
                    )
                    refund_response = refund_caution(fake_request)

                    try:
                        refund_data = json.loads(refund_response.content)
                        if refund_response.status_code != 200:
                            logger.error(
                                "Erreur remboursement caution_id=%s : %s",
                                caution_record.id, refund_data.get("error")
                            )
                    except json.JSONDecodeError:
                        logger.error(
                            "Réponse invalide lors du remboursement caution_id=%s",
                            caution_record.id
                        )

            for lv in livraison:
                lv.total_reduit_euro = reservation.reste_payer if reservation.reste_payer else lv.total_reduit_euro
                lv.opt_protection_caution = reservation.opt_protection_caution
                lv.save()

            sujet = f"Confirmation de vos changements sur la  reservation N°= {reservation.name}"
            expediteur = settings.DEFAULT_FROM_EMAIL

            html_message = render_to_string('email/achat_protection_option_email.html', {
                "id":reservation.id,
                "referance":reservation.name,
                "mobile_one":reservation.lieu_depart.mobile,
                "adresse_one":reservation.lieu_depart.address,
                "mobile_two":reservation.lieu_retour.mobile,
                "adresse_two":reservation.lieu_retour.address,
                'client': reservation.client.nom,
                'client_prenom':reservation.client.prenom,
                'durrée':reservation.duree_dereservation,
                'model_name':reservation.model_name,
                'reste_paye':reservation.reste_payer,
                'caution':reservation.opt_protection_caution,
                "date_depart_char" : reservation.date_depart_char,
                "date_retour_char" : reservation.date_retour_char,
                "heure_depart_char" : reservation.heure_depart_char,
                "heure_retour_char" : reservation.heure_retour_char,
                'date_depart':reservation.date_depart_char,
                'heure_depart':reservation.heure_depart_char,
                'date_retoure':reservation.date_retour_char,
                'haure_retour':reservation.heure_retour_char,
                'lieu_depart':reservation.lieu_depart.name,
                'lieu_depart_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
                'lieu_retour':reservation.lieu_retour.name,
                'lieu_retour_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
                'base_url': settings.API_BASE_URL,
                "protection_char": protection_char,
                "caution_actual": caution_actual,
                "nd_driver": reservation.opt_nd_driver_name, 
                "max_klm": reservation.opt_klm_name,
                "carburant": reservation.opt_plein_carburant_name,
                "sb_a": reservation.opt_siege_a_name,
                "sb_b": reservation.opt_siege_b_name,
                "sb_c": reservation.opt_siege_c_name,
                "old_nd_driver": reservation.opt_nd_driver_name,
                "old_max_klm": reservation.opt_klm_name,
                "old_carburant": reservation.opt_plein_carburant_name,
                "old_sb_a": reservation.opt_siege_a_name,
                "old_sb_b": reservation.opt_siege_b_name,
                "old_sb_c": reservation.opt_siege_c_name,
                "new_protection_char": new_protection_char,
                "new_protection_price": reservation.opt_protection_total,
                "new_protection_caution": reservation.opt_protection_caution,
                "cation_diff": int(caution_actual) - int(reservation.opt_protection_caution),
                "initial_amount": old_total,
                "extra_fees": reservation.opt_protection_total,
                "total_amount": reservation.total_reduit_euro,
                "deposit_paid": reservation.montant_paye,
                "remaining_balance": reservation.reste_payer,
                "caution_deposer": "oui" if reservation.type_caution == "depose" else "non",
                "mode": "protection",
                # en mode protection les options ne sont pas facturees -> aucun badge
                "nd_driver_price": None,
                "max_klm_price": None,
                "carburant_price": None,
                "sb_a_price": None,
                "sb_b_price": None,
                "sb_c_price": None,
                "total_supplements": reservation.opt_protection_total,

            })

            send_mail(
                sujet,
                strip_tags(html_message),  
                expediteur,
                [reservation.email],
                html_message=html_message,
                fail_silently=False,
            )
            print(f"Paiement réussi pour la modification du réservation ID: {reservation_id}")
        elif type_id == "caution":
            ref = session.get("metadata", {}).get("ref")
            montant_caution = session.get("metadata", {}).get("montant_caution")
            payment_intent_id = session.get("payment_intent")
            stripe_charge_id = None

            if payment_intent_id:
                payment_intent = stripe.PaymentIntent.retrieve(payment_intent_id)
                stripe_charge_id = payment_intent.get("latest_charge")
            
            try:
                reservation = Reservation.objects.get(name=ref)

                reservation.type_caution = "depose"
                reservation.save()

                livraisons = Livraison.objects.filter(reservation=reservation)
                for lv in livraisons:
                    lv.type_caution = 'depose'
                    lv.save()

                caution = GestionCaution.objects.create(
                    name=reservation.name,
                    reservation=reservation,
                    date_heure_debut=reservation.date_heure_debut,
                    date_heure_fin=reservation.date_heure_fin,
                    date_de_reservation=reservation.create_date,
                    nbr_jour_reservation=reservation.nbr_jour_reservation,
                    caution=int(float(montant_caution)) if montant_caution else 0,
                    status_reservation='reserve',
                    status='depose',
                    date_creation=now(),
                    stripe_payment_intent_id=payment_intent_id,
                    stripe_charge_id=stripe_charge_id,
                    paiement_encaisse=True,
                    date_encaissement=now(),
                )
                caution.save()

                try:
                    sujet = f"Caution encaissée - Réservation N°{reservation.name}"
                    expediteur = settings.DEFAULT_FROM_EMAIL

                    html_message = render_to_string('email/deposit_confirmed_email.html', {
                        'client': reservation.client.name,
                        'referance': reservation.name,
                        'montant_caution': montant_caution,
                    })

                    send_mail(
                        sujet,
                        strip_tags(html_message),
                        expediteur,
                        [reservation.email],
                        html_message=html_message,
                        fail_silently=True,
                    )
                except Exception as email_error:
                    print(f"⚠️ Erreur envoi email: {email_error}")

                print(f"✅ Caution créée pour la réservation: {ref}")

            except Reservation.DoesNotExist:
                print(f"❌ Réservation introuvable: {ref}")
                return JsonResponse({"error": "Reservation not found"}, status=404)
        elif type_id == "add_option":
            reservation_id = session.get("metadata", {}).get("reservation_id")
            unit_amount = session.get("metadata", {}).get("unit_amount")
            unit_amount = float(unit_amount) / 100
            ref = session.get("metadata", {}).get("ref") 
            klm = session.get("metadata", {}).get("klm")
            carburant = session.get("metadata", {}).get("carburant")
            sb_a = session.get("metadata", {}).get("sb_a")
            sb_b = session.get("metadata", {}).get("sb_b")
            sb_c = session.get("metadata", {}).get("sb_c")
            nd_driver = session.get("metadata", {}).get("nd_driver")
            nom = session.get("metadata", {}).get("nom")
            prenom = session.get("metadata", {}).get("prenom")
            birthday = session.get("metadata", {}).get("birthday")
            permis_date = session.get("metadata", {}).get("permis_date")

            reservation = Reservation.objects.filter(name=ref).first()
            lieu_depart_obj = reservation.lieu_depart

            # valeurs AVANT ajout des options (pour l'email comparatif)
            old_total = reservation.total_reduit_euro
            caution_actual = reservation.opt_protection_caution
            actual_protection = reservation.opt_protection
            old_nd_driver = reservation.opt_nd_driver_name
            old_max_klm = reservation.opt_klm_name
            old_carburant = reservation.opt_plein_carburant_name
            old_sb_a = reservation.opt_siege_a_name
            old_sb_b = reservation.opt_siege_b_name
            old_sb_c = reservation.opt_siege_c_name
            # prix des options ajoutees PAR CETTE ACTION (None = pas touchee)
            nd_driver_price = max_klm_price = carburant_price = sb_a_price = sb_b_price = sb_c_price = None

            if actual_protection and "MAX" in actual_protection.option_code:
                protection_char = new_protection_char = "Maximale"
            elif actual_protection and "STANDART" in actual_protection.option_code:
                protection_char = new_protection_char = "Standart"
            else:
                protection_char = new_protection_char = "Basique"

            if reservation.add_options == "yes":

                historique_options_avant = snapshot_historique_options(reservation)
                request_result = add_options_request(ref=ref,
                                                    klm=klm,
                                                    nd_driver=nd_driver,
                                                    carburant=carburant,
                                                    sb_a=sb_a,
                                                    sb_b=sb_b,
                                                    sb_c=sb_c,
                                                    country_code="FR")
                
                nd_driver_put = request_result.get("nd_driver", None)
                if nd_driver_put is not None :

                    if not nom or not prenom or not birthday or not permis_date:
                        return JsonResponse({"modified":False ,"message": "les cordonnées du 2 eme condicteur sont requis"}, status=400)
                    
                    nd_driver_name = nd_driver_put.get("nd_driver_name",None)
                    nd_driver_option = Options.objects.filter(name=nd_driver_name, zone= lieu_depart_obj.zone).first()
                    reservation.nom_nd_condicteur = nom
                    reservation.prenom_nd_condicteur = prenom
                    reservation.date_nd_condicteur = birthday
                    reservation.date_de_permis = permis_date
                    reservation.opt_nd_driver = nd_driver_option
                    reservation.opt_nd_driver_name = nd_driver_option.name
                    reservation.opt_nd_driver_price = nd_driver_option.prix
                    reservation.opt_nd_driver_total = nd_driver_option.prix * reservation.nbr_jour_reservation
                    nd_driver_price = nd_driver_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += nd_driver_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += nd_driver_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_nd_driver_date = date.today()
                    reservation.save()  
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_nd_driver = reservation.opt_nd_driver
                        lv.opt_nd_driver_check = True
                        lv.save()             

                klm_put = request_result.get("klm", None)
                if klm_put is not None :
                    
                    category = reservation.categorie
                    klm_name = klm_put.get("klM_name",None)
                    klm_option = Options.objects.filter(name=klm_name,categorie=category, zone= lieu_depart_obj.zone).first()
                    reservation.opt_klm = klm_option
                    reservation.opt_klm_name = klm_option.name
                    reservation.opt_klm_price = klm_option.prix
                    reservation.opt_klm_total = klm_option.prix * reservation.nbr_jour_reservation
                    max_klm_price = klm_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += klm_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += klm_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_klm_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_klm = reservation.opt_klm
                        lv.opt_klm_check = True
                        lv.save()

                carburant_put = request_result.get("carburant", None)
                if carburant_put is not None :

                    carburant_name = carburant_put.get("carburant_name",None)
                    carburant_option = Options.objects.filter(name=carburant_name, zone= lieu_depart_obj.zone).first()
                    reservation.opt_plein_carburant = carburant_option
                    reservation.opt_plein_carburant_name = carburant_option.name
                    reservation.opt_plein_carburant_prix = carburant_option.prix
                    reservation.opt_plein_carburant_total = carburant_option.prix
                    carburant_price = carburant_option.prix
                    reservation.reste_payer += carburant_option.prix 
                    reservation.total_reduit_euro += carburant_option.prix
                    reservation.opt_plein_carburant_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_carburant = reservation.opt_plein_carburant
                        lv.opt_carburant_check = True
                        lv.save()

                sb_a_put = request_result.get("sb_a", None)
                if sb_a_put is not None :

                    sb_a_name = sb_a_put.get("sb_a_name",None)
                    sb_a_option = Options.objects.filter(name=sb_a_name, zone= lieu_depart_obj.zone).first()
                    reservation.opt_siege_a = sb_a_option
                    reservation.opt_siege_a_name = sb_a_option.name
                    reservation.opt_siege_a_prix = sb_a_option.prix
                    reservation.opt_siege_a_total = sb_a_option.prix * reservation.nbr_jour_reservation
                    sb_a_price = sb_a_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += sb_a_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += sb_a_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_siege_a_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_sb_a = reservation.opt_siege_a
                        lv.opt_sb_a_check = True
                        lv.save()

                sb_b_put = request_result.get("sb_b", None)
                if sb_b_put is not None :
                    sb_b_name = sb_b_put.get("sb_b_name",None)
                    sb_b_option = Options.objects.filter(name=sb_b_name, zone= lieu_depart_obj.zone).first()

                    reservation.opt_siege_b = sb_b_option
                    reservation.opt_siege_b_name = sb_b_option.name
                    reservation.opt_siege_b_prix = sb_b_option.prix
                    reservation.opt_siege_b_total = sb_b_option.prix * reservation.nbr_jour_reservation
                    sb_b_price = sb_b_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += sb_b_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += sb_b_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_siege_b_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_sb_b = reservation.opt_siege_b
                        lv.opt_sb_b_check = True
                        lv.save()

                sb_c_put = request_result.get("sb_c", None)
                if sb_c_put is not None :
                    sb_c_name = sb_c_put.get("sb_c_name",None)
                    sb_c_option = Options.objects.filter(name=sb_c_name, zone= lieu_depart_obj.zone).first()
                    reservation.opt_siege_c = sb_c_option
                    reservation.opt_siege_c_name = sb_c_option.name
                    reservation.opt_siege_c_prix = sb_c_option.prix
                    reservation.opt_siege_c_total = sb_c_option.prix * reservation.nbr_jour_reservation
                    sb_c_price = sb_c_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += sb_c_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += sb_c_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_siege_c_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_sb_c = reservation.opt_siege_c
                        lv.opt_sb_c_check = True
                        lv.save()
                
                enregistrer_historique_options(reservation, historique_options_avant)
                taux = TauxChange.objects.filter(id=2).first()
                taux_change = taux.montant

                payment = Payment.objects.create(
                    reservation=reservation,
                    vehicule=reservation.vehicule,  
                    modele=reservation.modele,  
                    zone=reservation.lieu_depart.zone,  
                    total_reduit_euro=float(reservation.total_reduit_euro),
                    montant=Decimal(unit_amount),
                    montant_dzd=0,
                    montant_eur_dzd=float(unit_amount) * float(taux_change),
                    montant_dzd_eur=0,  
                    note="Complement effectué via Stripe",  
                    total_reduit_dinar=float(reservation.total_reduit_euro) * float(taux_change),
                    ecart_eur=float(reservation.reste_payer) - float(unit_amount),
                    ecart_da=(float(reservation.reste_payer) - float(unit_amount)) * float(taux_change),
                    mode_paiement="carte", 
                    total_encaisse = float(reservation.montant_paye) + float(unit_amount),  
                )
                payment.save()

                reservation.montant_paye += Decimal(unit_amount)
                reservation.reste_payer = float(reservation.total_reduit_euro) - float(reservation.montant_paye)
                reservation.add_options = "no"
                reservation.save()

                sujet = f"Confirmation de vos changements sur la  reservation N°= {reservation.name}"
                expediteur = settings.DEFAULT_FROM_EMAIL

                html_message = render_to_string('email/achat_protection_option_email.html', {
                    "id":reservation.id,
                    "referance":reservation.name,
                    "mobile_one":reservation.lieu_depart.mobile,
                    "adresse_one":reservation.lieu_depart.address,
                    "mobile_two":reservation.lieu_retour.mobile,
                    "adresse_two":reservation.lieu_retour.address,
                    'client': reservation.client.nom,
                    'client_prenom':reservation.client.prenom,
                    'durrée':reservation.duree_dereservation,
                    'model_name':reservation.model_name,
                    'reste_paye':reservation.reste_payer,
                    'caution':reservation.opt_protection_caution,
                    "date_depart_char" : reservation.date_depart_char,
                    "date_retour_char" : reservation.date_retour_char,
                    "heure_depart_char" : reservation.heure_depart_char,
                    "heure_retour_char" : reservation.heure_retour_char,
                    'date_depart':reservation.date_depart_char,
                    'heure_depart':reservation.heure_depart_char,
                    'date_retoure':reservation.date_retour_char,
                    'haure_retour':reservation.heure_retour_char,
                    'lieu_depart':reservation.lieu_depart.name,
                    'lieu_depart_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
                    'lieu_retour':reservation.lieu_retour.name,
                    'lieu_retour_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
                    'base_url': settings.API_BASE_URL,
                    "protection_char": protection_char,
                    "caution_actual": caution_actual,
                    "nd_driver": reservation.opt_nd_driver_name, 
                    "max_klm": reservation.opt_klm_name,
                    "carburant": reservation.opt_plein_carburant_name,
                    "sb_a": reservation.opt_siege_a_name,
                    "sb_b": reservation.opt_siege_b_name,
                    "sb_c": reservation.opt_siege_c_name,
                    "old_nd_driver": old_nd_driver,
                    "old_max_klm": old_max_klm,
                    "old_carburant": old_carburant,
                    "old_sb_a": old_sb_a,
                    "old_sb_b": old_sb_b,
                    "old_sb_c": old_sb_c,
                    "new_protection_char": new_protection_char,
                    "new_protection_price": unit_amount,
                    "new_protection_caution": reservation.opt_protection_caution,
                    "cation_diff": 0,
                    "initial_amount": old_total,
                    "extra_fees": unit_amount,
                    "total_amount": reservation.total_reduit_euro,
                    "deposit_paid": reservation.montant_paye,
                    "remaining_balance": reservation.reste_payer,
                    "caution_deposer": "non",
                    "mode": "options",
                    # en mode options la protection ne bouge pas -> badges sur les options ajoutees
                    "nd_driver_price": nd_driver_price,
                    "max_klm_price": max_klm_price,
                    "carburant_price": carburant_price,
                    "sb_a_price": sb_a_price,
                    "sb_b_price": sb_b_price,
                    "sb_c_price": sb_c_price,
                    "total_supplements": sum(v for v in [nd_driver_price, max_klm_price, carburant_price, sb_a_price, sb_b_price, sb_c_price] if v),

                })

                send_mail(
                    sujet,
                    strip_tags(html_message),  
                    expediteur,
                    [reservation.email],
                    html_message=html_message,
                    fail_silently=False,
                )
            
            print(f"Paiement réussi pour l'ajout des options pour la réservation ID: {reservation_id}")
        elif type_id == "Complet":
            reservation_id = session.get("metadata", {}).get("reservation_id")
            reste_payer = session.get("metadata", {}).get("reste_payer")
            reservation = Reservation.objects.get(id=reservation_id)
            if not reservation:
                return JsonResponse({"error": "reservation non trouvé"}, status=400)
            
            if reservation.is_complement == True:
                taux = TauxChange.objects.filter(id=2).first()
                taux_change = taux.montant

                montant = float(reste_payer)/100

                payment = Payment.objects.create(
                    reservation=reservation,
                    vehicule=reservation.vehicule,  
                    modele=reservation.modele,  
                    zone=reservation.lieu_depart.zone,  
                    total_reduit_euro=float(reservation.total_reduit_euro),
                    montant=montant,
                    montant_dzd=0,
                    montant_eur_dzd=montant * float(taux_change),
                    montant_dzd_eur=0,  
                    note="Complement effectué via Stripe",  
                    total_reduit_dinar=float(reservation.total_reduit_euro) * float(taux_change),
                    ecart_eur=float(reservation.reste_payer) - montant,
                    ecart_da=(float(reservation.reste_payer) - montant) * float(taux_change),
                    mode_paiement="carte", 
                    total_encaisse = float(reservation.montant_paye) + montant,  
                )
                payment.save()

                reservation.reste_payer = reservation.reste_payer - Decimal(montant)
                reservation.montant_paye += Decimal(montant)
                reservation.total_revenue += float(montant)
                reservation.is_complement = False
                reservation.save()

                livraison = Livraison.objects.filter(reservation=reservation)
                
                for lv in livraison:
                    lv.total_reduit_euro -= Decimal(montant)
                    lv.save()

                if reservation.status == "en_attend":
                    fake_request = RequestFactory().get(
                        "/confirme-reservation/",
                        {"reservation_id": reservation.id},
                    )
                    confirm_response = confirme_reservation_view(fake_request)
                    if confirm_response.status_code != 200:
                        logger.error(
                            "Confirmation automatique impossible après complément (réservation %s) : %s",
                            reservation.id, confirm_response.content.decode("utf-8", errors="ignore"),
                        )

                        # Alerte à l'équipe : le client a payé mais le véhicule n'est plus disponible
                        try:
                            raison = json.loads(confirm_response.content).get("operation", "")
                        except ValueError:
                            raison = ""

                        try:
                            sujet_alerte = f"⚠️ Réservation {reservation.name} – Véhicule plus disponible après paiement du complément"
                            html_alerte = f"""
                                <p>Bonjour,</p>
                                <p>Le client <strong>{reservation.client.name or ''}</strong> ({reservation.email or ''} – {reservation.mobile or ''})
                                a réglé le complément de paiement de la réservation <strong>{reservation.name}</strong>,
                                mais il a pris du temps pour régler son compte et le véhicule n'est plus disponible.
                                La réservation n'a donc pas pu être confirmée automatiquement.</p>
                                <ul>
                                    <li>Modèle : {reservation.model_name}</li>
                                    <li>Véhicule : {reservation.vehicule}</li>
                                    <li>Départ : {reservation.date_depart_char} à {reservation.heure_depart_char} – {reservation.lieu_depart.name}</li>
                                    <li>Retour : {reservation.date_retour_char} à {reservation.heure_retour_char} – {reservation.lieu_retour.name}</li>
                                    <li>Montant payé (complément) : {round(montant, 2)} €</li>
                                    <li>Total payé : {reservation.montant_paye} €</li>
                                    <li>Raison : {raison or 'Le véhicule n est pas disponible.'}</li>
                                </ul>
                                <p><strong>Action requise :</strong> changer le véhicule de la réservation,
                                ou rembourser le montant au client et annuler la réservation.</p>
                            """
                            send_mail(
                                sujet_alerte,
                                strip_tags(html_alerte),
                                settings.DEFAULT_FROM_EMAIL,
                                ["contact@safarelamir.com"],
                                html_message=html_alerte,
                                fail_silently=False,
                            )
                        except Exception as e:
                            logger.error("Envoi alerte véhicule indisponible impossible (réservation %s) : %s", reservation.id, e)
        else:
            print(f"Paiement réussi mais modification non reussi !!!!!!!!")

    return JsonResponse({"status": "success"}, status=200)

@csrf_exempt
@require_http_methods(["POST"])
def create_caution_payment_link_permanent(request):
    try:
        data = json.loads(request.body)
        ref = data.get("ref")
        montant_caution = data.get("montant_caution")
        
        if not all([ref, montant_caution]):
            return JsonResponse({
                "error": "Champs requis manquants: ref, montant_caution"
            }, status=400)
        reservation = Reservation.objects.get(name=ref)
        email = reservation.email
        description = None

        description = f"Caution de garantie | Afin de garantir votre location du véhicule ({reservation.model_name} du {reservation.date_depart_char} à {reservation.heure_depart_char} au {reservation.date_retour_char} à {reservation.heure_retour_char}), une caution est requise. Cette caution sera automatiquement remboursée en intégralité sous 7 jours ouvrés, à la fin de la réservation, après restitution conforme du véhicule (état, carburant, kilométrage et ponctualité). Ce lien reste actif et vous permet de déposer votre caution en ligne (caution par empreinte débitée) jusqu'à votre arrivée."

        montant_centimes = int(float(montant_caution) * 100)
        
        product = stripe.Product.create(
            name=f"Caution - Réservation {ref}",
            description=description
        )
        price = stripe.Price.create(
            product=product.id,
            unit_amount=montant_centimes,
            currency="eur",
        )
        
        payment_link = stripe.PaymentLink.create(
            line_items=[
                {
                    "price": price.id,
                    "quantity": 1,
                },
            ],
            metadata={
                "type": "caution",
                "ref": str(ref),
                "montant_caution": str(montant_caution),
            },
            after_completion={
                "type": "redirect",
                "redirect": {
                    "url": f"{settings.SITE_BASE_URL}/manage?email={reservation.email}&reference={reservation.name}"
                }
            }
        )
        
        return JsonResponse({
            "success": True,
            "payment_link_id": payment_link.id,
            "payment_url": f"{payment_link.url}?prefilled_email={email}", 
            "message": "Lien de paiement permanent créé avec succès"
        }, status=200)
        
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
    
@csrf_exempt
@require_http_methods(["POST"])
def refund_caution(request):
    try:
        data = json.loads(request.body)
        caution_id = data.get("caution_id")
        montant_remboursement = data.get("montant_remboursement")
        restitution_id = data.get("restitution_id")
        raison = data.get("raison", "Remboursement de caution")
        changement = data.get("changement")

        if not caution_id:
            return JsonResponse({"error": "Le champ 'caution_id' est requis"}, status=400)

        if montant_remboursement is None:
            montant_remboursement = 0

        try:
            montant_remboursement = float(montant_remboursement)
        except (ValueError, TypeError):
            return JsonResponse({"error": "Le montant doit être un nombre valide"}, status=400)

        if montant_remboursement < 0:
            return JsonResponse({"error": "Le montant à rembourser doit être supérieur à 0"}, status=400)

        try:
            gestion_caution = GestionCaution.objects.get(id=caution_id)
        except GestionCaution.DoesNotExist:
            return JsonResponse({"error": "Caution introuvable"}, status=404)

        if gestion_caution.status == 'rembourse':
            return JsonResponse({"error": "Cette caution a déjà été remboursée totalement"}, status=400)

        if not gestion_caution.stripe_charge_id:
            return JsonResponse({"error": "Aucun ID de charge Stripe trouvé pour cette caution"}, status=400)

        montant_deja_rembourse = float(gestion_caution.montant_rembourse or 0)
        solde_restant = float(gestion_caution.caution) - montant_deja_rembourse

        if montant_remboursement > solde_restant:
            return JsonResponse({
                "error": f"Le montant demandé ({montant_remboursement}€) dépasse le solde restant à rembourser ({solde_restant}€)"
            }, status=400)

        montant_centimes = int(montant_remboursement * 100)
        refund = None

        if montant_centimes > 0:

            try:
                refund = stripe.Refund.create(
                    charge=gestion_caution.stripe_charge_id,
                    amount=montant_centimes,
                    reason="requested_by_customer",
                    metadata={
                        "caution_id": str(caution_id),
                        "raison": raison,
                    }
                )
            except stripe.error.StripeError as e:
                return JsonResponse({"error": f"Erreur Stripe: {str(e)}"}, status=400)

        total_rembourse = montant_deja_rembourse + montant_remboursement
        reservation = gestion_caution.reservation
        taux = TauxChange.objects.get(id=2)
        taux_change = taux.montant

        if refund:
            gestion_caution.stripe_refund_id = refund.id
        gestion_caution.montant_rembourse = total_rembourse
        gestion_caution.date_remboursement = timezone.now()
        if changement != "yes":
            if total_rembourse == float(gestion_caution.caution):
                gestion_caution.status = 'rembourse' 
            elif total_rembourse > 0 and  total_rembourse < float(gestion_caution.caution) :
                gestion_caution.status = 'partiel_rembourse'
                total = float(gestion_caution.caution) - float(total_rembourse)
                payment = Payment.objects.create(
                    reservation=reservation,
                    vehicule=reservation.vehicule,  
                    modele=reservation.modele,  
                    zone=reservation.lieu_depart.zone,  
                    total_reduit_euro=total,
                    montant=total,
                    montant_dzd=0,
                    montant_eur_dzd=float(total) * float(taux_change),
                    montant_dzd_eur=0,  
                    note="Paiement effectué via Stripe",  
                    total_reduit_dinar=float(total) * float(taux_change),
                    ecart_eur=0,
                    ecart_da=0,
                    mode_paiement="carte", 
                    total_encaisse=total,  
                    create_date=timezone.now()
                )
                payment.save()
                
            elif total_rembourse == 0:
                gestion_caution.status = 'pas_rembourse'
                total = float(solde_restant)
                payment = Payment.objects.create(
                    reservation=reservation,
                    vehicule=reservation.vehicule,  
                    modele=reservation.modele,  
                    zone=reservation.lieu_depart.zone,  
                    total_reduit_euro=total,
                    montant=total,
                    montant_dzd=0,
                    montant_eur_dzd=float(total) * float(taux_change),
                    montant_dzd_eur=0,  
                    note="Paiement effectué via Stripe",  
                    total_reduit_dinar=float(total) * float(taux_change),
                    ecart_eur=0,
                    ecart_da=0,
                    mode_paiement="carte", 
                    total_encaisse=total,  
                    create_date=timezone.now()
                )
                payment.save()
                

        gestion_caution.save()

        mail = None

        try:
            sujet = f"Remboursement de caution - Réservation N°{gestion_caution.reservation.name}"
            expediteur = settings.DEFAULT_FROM_EMAIL

            solde_restant = float(gestion_caution.caution) - total_rembourse
            remboursement_total = total_rembourse >= float(gestion_caution.caution)
            

            html_message = render_to_string('email/caution_remboursee_email.html', {
                'client': gestion_caution.reservation.client.name,
                'referance': gestion_caution.reservation.name,
                'montant_rembourse':round(montant_remboursement, 2),
                'caution_totale': gestion_caution.caution,
                'solde_restant': round(solde_restant, 2),
                'remboursement_total': round(remboursement_total, 2),
                'url' : f"{settings.API_BASE_URL}/caution-receipt-download/?livraison_id={restitution_id}"
            })

            send_mail_historique(gestion_caution.reservation_id, "remboursement_caution", 
                sujet,
                strip_tags(html_message),
                expediteur,
                [gestion_caution.reservation.email],
                html_message=html_message,
                fail_silently=True,
            )
            mail = "yes"
            notif_caution_liberee(gestion_caution.reservation, html_message)
        except Exception as email_error:
            mail = "no"
            print(f"⚠️ Erreur envoi email: {email_error}")

        return JsonResponse({
            "success": True,
            "refund_id": refund.id if refund else None,
            "montant_rembourse": montant_remboursement,
            "total_rembourse": total_rembourse,
            "solde_restant": float(gestion_caution.caution) - total_rembourse,
            "status": gestion_caution.status,
            "message": "Remboursement effectué avec succès",
            "mail": mail
        }, status=200)

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)   
     
@csrf_exempt
def create_payment_link(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "Only POST requests are allowed"}, status=405)
        data = json.loads(request.body)
        product_name = data.get("product_name")
        description = data.get("description")
        images = data.get("images", [])
        unit_amount = data.get("unit_amount")
        quantity = data.get("quantity")
        currency = data.get("currency", "eur")
        if not all([product_name, description, unit_amount, quantity]):
            return JsonResponse({"error": "Missing required fields"}, status=400)
        unit_amount = int(unit_amount)
        quantity = int(quantity)

        product = stripe.Product.create(
            name=product_name,
            description=description,
            images=images
        )

        price = stripe.Price.create(
            product=product.id,
            unit_amount=unit_amount,
            currency=currency
        )

        payment_link = stripe.PaymentLink.create(
            line_items=[
                {
                    "price": price.id,
                    "quantity": quantity,
                },
            ],
        )

        return JsonResponse({"url": payment_link.url}, status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)

@csrf_exempt
def create_payment_session(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "Only POST requests are allowed"}, status=405)

        data = json.loads(request.body)
        product_name = data.get("product_name")
        description = data.get("description")
        images = data.get("images", [])
        unit_amount = data.get("unit_amount")
        quantity = data.get("quantity")
        currency = data.get("currency", "eur")
        reservation_id = data.get("reservation_id")

        if not all([product_name, description, unit_amount, quantity]):
            return JsonResponse({"error": "Missing required fields"}, status=400)

        unit_amount = int(unit_amount)
        quantity = int(quantity)

        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": currency,
                        "product_data": {
                            "name": product_name,
                            "description": description,
                            "images": images,
                        },
                        "unit_amount": unit_amount,
                    },
                    "quantity": quantity,
                },
            ],
            mode="payment",
            success_url= f"{settings.SITE_BASE_URL}/confirmation?id={reservation_id}",
            cancel_url=f"{settings.SITE_BASE_URL}/",
        )

        return JsonResponse({"session_id": checkout_session.id, "url": checkout_session.url}, status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)

@csrf_exempt
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META["HTTP_STRIPE_SIGNATURE"]
    event = None

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, endpoint_secret
        )
    except ValueError:
        return JsonResponse({"error": "Invalid payload"}, status=400)
    except stripe.error.SignatureVerificationError:
        return JsonResponse({"error": "Invalid signature"}, status=400)

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        handle_payment_success(session)
    elif event["type"] == "checkout.session.expired":
        session = event["data"]["object"]
        handle_payment_expired(session)

    return JsonResponse({"status": "success"}, status=200)

def handle_payment_success(session):
    print(f"Paiement réussi pour la session {session['id']}")

def handle_payment_expired(session):
    print(f"Paiement expiré pour la session {session['id']}")

def new_modeles_view(request):

    try:
        resultats = new_models()
        return JsonResponse({"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})

@csrf_exempt
@require_http_methods(["PUT"])
def add_options_put_view(request):
    def _dbg(*a):
        print("[ADD_OPT]", *a, flush=True)

    _dbg("=" * 70)
    _dbg("ENTREE add_options_put_view")
    try:
        data = json.loads(request.body)
        ref = data.get("ref")
        klm = data.get("klm")
        nd_driver = data.get("nd_driver")
        carburant = data.get("carburant")
        sb_a = data.get("sb_a")
        sb_b = data.get("sb_b")
        sb_c = data.get("sb_c")
        nom = data.get("nom")
        prenom = data.get("prenom")
        birthday = data.get("birthday")
        permis_date = data.get("permis_date")
        country_code = request.META.get("HTTP_X_COUNTRY_CODE")
        _dbg("payload:", data)
        _dbg("ref=", ref, "| country_code=", country_code)
        _dbg("klm=", klm, "nd_driver=", nd_driver, "carburant=", carburant,
             "sb_a=", sb_a, "sb_b=", sb_b, "sb_c=", sb_c)
        _dbg("2e conducteur -> nom=", nom, "prenom=", prenom, "birthday=", birthday, "permis=", permis_date)

        total_to_pay = 0
        is_edit = "no"
        description_one = "Le montant indiqué sera prélevé afin de valider les modifications apportées à votre location : "
        description_two = "Important : ⚠️ Attention : cette opération est irréversible. Tout remboursement en cas de rétractation est soumis aux conditions générales applicables. Merci de vérifier attentivement les options sélectionnées avant de confirmer votre paiement."
        description_nd_driver = ""
        description_klm = ""
        description_carburant = ""
        description_sb_a = ""
        description_sb_b = ""
        description_sb_c = ""
        description_finale = ""

        if not ref:
            _dbg("RETOUR:", 'return JsonResponse({"error": "Le champ \'ref\' est requis."}, status=400)')
            return JsonResponse({"error": "Le champ 'ref' est requis."}, status=400)


        reservation = Reservation.objects.filter(name=ref).first()
        _dbg("reservation trouvee:", bool(reservation), "|", getattr(reservation, "name", None))
        if reservation is None:
            _dbg("!!! AUCUNE reservation pour ref=", ref)
        lieu_depart_obj = reservation.lieu_depart

        # valeurs AVANT ajout des options (pour l'email comparatif)
        old_total = reservation.total_reduit_euro
        caution_actual = reservation.opt_protection_caution
        actual_protection = reservation.opt_protection
        old_nd_driver = reservation.opt_nd_driver_name
        old_max_klm = reservation.opt_klm_name
        old_carburant = reservation.opt_plein_carburant_name
        old_sb_a = reservation.opt_siege_a_name
        old_sb_b = reservation.opt_siege_b_name
        old_sb_c = reservation.opt_siege_c_name
        # prix des options ajoutees PAR CETTE ACTION (None = pas touchee)
        nd_driver_price = max_klm_price = carburant_price = sb_a_price = sb_b_price = sb_c_price = None

        if actual_protection and "MAX" in actual_protection.option_code:
            protection_char = new_protection_char = "Maximale"
        elif actual_protection and "STANDART" in actual_protection.option_code:
            protection_char = new_protection_char = "Standart"
        else:
            protection_char = new_protection_char = "Basique"

        _dbg("--- ETAT AVANT ---")
        _dbg("protection=", protection_char, "| caution_actual=", caution_actual)
        _dbg("old_total=", old_total, "| reste_payer=", reservation.reste_payer,
             "| montant_paye=", reservation.montant_paye, "| nbr_jours=", reservation.nbr_jour_reservation)
        _dbg("opt_payment_name=", repr(reservation.opt_payment_name))
        _dbg("options avant -> nd_driver=", old_nd_driver, "| klm=", old_max_klm,
             "| carburant=", old_carburant, "| sb_a=", old_sb_a, "| sb_b=", old_sb_b, "| sb_c=", old_sb_c)

        historique_options_avant = snapshot_historique_options(reservation)
        request_result = add_options_request(ref=ref,
                                                klm=klm,
                                                nd_driver=nd_driver,
                                                carburant=carburant,
                                                sb_a=sb_a,
                                                sb_b=sb_b,
                                                sb_c=sb_c,
                                                country_code=country_code )
        _dbg("--- add_options_request ---")
        _dbg("request_result:", request_result)
        
        nd_driver_put = request_result.get("nd_driver", None)
        _dbg("--- option nd_driver --- put=", nd_driver_put)
        if nd_driver_put is not None :
            if not nom or not prenom or not birthday or not permis_date:
                _dbg("RETOUR:", 'return JsonResponse({"modified":False ,"message": "les cordonnées du 2 eme condicteur sont requis"}, status=400)')
                return JsonResponse({"modified":False ,"message": "les cordonnées du 2 eme condicteur sont requis"}, status=400)
            nd_driver_discount = nd_driver_put.get("nd_driver_last_price",None)
            _dbg("   nd_driver: discount =", nd_driver_discount)
            nd_driver_name = nd_driver_put.get("nd_driver_name",None)
            nd_driver_option = Options.objects.filter(name=nd_driver_name, zone= lieu_depart_obj.zone).first()
            _dbg("   nd_driver: option =", getattr(nd_driver_option, "name", None),
                 "| prix =", getattr(nd_driver_option, "prix", None),
                 "| id =", getattr(nd_driver_option, "id", None))
            if nd_driver_discount is None:
                if not reservation.opt_payment_name:
                    description_nd_driver = f"{nd_driver_option.name} : {nd_driver_option.prix * reservation.nbr_jour_reservation} € |"
                    total_to_pay += nd_driver_option.prix * reservation.nbr_jour_reservation
                    _dbg("   -> A PAYER VIA STRIPE | total_to_pay =", total_to_pay)
                else:
                    is_edit = "yes"
                    _dbg("   -> AJOUT IMMEDIAT (deja paye) | is_edit = yes")
                    reservation.nom_nd_condicteur = nom
                    reservation.prenom_nd_condicteur = prenom
                    reservation.date_nd_condicteur = birthday
                    reservation.date_de_permis = permis_date
                    reservation.opt_nd_driver = nd_driver_option
                    reservation.opt_nd_driver_name = nd_driver_option.name
                    reservation.opt_nd_driver_price = nd_driver_option.prix
                    reservation.opt_nd_driver_total = nd_driver_option.prix * reservation.nbr_jour_reservation
                    nd_driver_price = nd_driver_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += nd_driver_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += nd_driver_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_nd_driver_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_nd_driver = reservation.opt_nd_driver
                        lv.opt_nd_driver_check = True
                        lv.save()
            else:
                reservation.nom_nd_condicteur = nom
                reservation.prenom_nd_condicteur = prenom
                reservation.date_nd_condicteur = birthday
                reservation.date_de_permis = permis_date
                reservation.opt_nd_driver = nd_driver_option
                reservation.opt_nd_driver_name = nd_driver_option.name
                reservation.opt_nd_driver_price = 0
                reservation.opt_nd_driver_total = 0
                nd_driver_price = 0
                reservation.opt_nd_driver_date = date.today()
                reservation.save()
                livraison = Livraison.objects.filter(reservation=reservation)
                for lv in livraison:
                    lv.opt_nd_driver = reservation.opt_nd_driver
                    lv.opt_nd_driver_check = True
                    lv.save()

        klm_put = request_result.get("klm", None)
        _dbg("--- option klm --- put=", klm_put)
        if klm_put is not None :
            
            klm_discount = klm_put.get("klM_last_price",None)
            _dbg("   klm: discount =", klm_discount)
            category = reservation.categorie
            klm_name = klm_put.get("klM_name",None)

            klm_option = Options.objects.filter(name=klm_name,categorie=category, zone= lieu_depart_obj.zone).first()
            _dbg("   klm: option =", getattr(klm_option, "name", None),
                 "| prix =", getattr(klm_option, "prix", None),
                 "| id =", getattr(klm_option, "id", None))
            if klm_option is None: 
                _dbg("RETOUR:", 'return JsonResponse({"modified":False ,"message": "klm_option is none"}, status=400)')
                return JsonResponse({"modified":False ,"message": "klm_option is none"}, status=400)

            if klm_discount is None:
                if not reservation.opt_payment_name:
                    description_klm = f"{klm_option.name} : {klm_option.prix * reservation.nbr_jour_reservation} € |"
                    total_to_pay += klm_option.prix * reservation.nbr_jour_reservation
                    _dbg("   -> A PAYER VIA STRIPE | total_to_pay =", total_to_pay)
                else:
                    is_edit = "yes"
                    _dbg("   -> AJOUT IMMEDIAT (deja paye) | is_edit = yes")
                    reservation.opt_klm = klm_option
                    reservation.opt_klm_name = klm_option.name
                    reservation.opt_klm_price = klm_option.prix
                    reservation.opt_klm_total = klm_option.prix * reservation.nbr_jour_reservation
                    max_klm_price = klm_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += klm_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += klm_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_klm_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_klm = reservation.opt_klm
                        lv.opt_klm_check = True
                        lv.save()
            else:
                reservation.opt_klm = klm_option
                reservation.opt_klm_name = klm_option.name
                reservation.opt_klm_price = 0
                reservation.opt_klm_total = 0
                max_klm_price = 0
                reservation.opt_klm_date = date.today()
                reservation.save()
                livraison = Livraison.objects.filter(reservation=reservation)
                for lv in livraison:
                    lv.opt_klm = reservation.opt_klm
                    lv.opt_klm_check = True
                    lv.save()

        carburant_put = request_result.get("carburant", None)
        _dbg("--- option carburant --- put=", carburant_put)
        if carburant_put is not None :
            carburant_discount = carburant_put.get("carburant_last_price",None)
            _dbg("   carburant: discount =", carburant_discount)
            carburant_name = carburant_put.get("carburant_name",None)
            carburant_option = Options.objects.filter(name=carburant_name, zone= lieu_depart_obj.zone).first()
            _dbg("   carburant: option =", getattr(carburant_option, "name", None),
                 "| prix =", getattr(carburant_option, "prix", None),
                 "| id =", getattr(carburant_option, "id", None))
            if carburant_discount is None:
                if not reservation.opt_payment_name:
                    description_carburant = f"{carburant_option.name} : {carburant_option.prix} € |"
                    total_to_pay += carburant_option.prix
                    _dbg("   -> A PAYER VIA STRIPE | total_to_pay =", total_to_pay)
                else:
                    is_edit = "yes"
                    _dbg("   -> AJOUT IMMEDIAT (deja paye) | is_edit = yes")
                    reservation.opt_plein_carburant = carburant_option
                    reservation.opt_plein_carburant_name = carburant_option.name
                    reservation.opt_plein_carburant_prix = carburant_option.prix
                    reservation.opt_plein_carburant_total = carburant_option.prix
                    carburant_price = carburant_option.prix
                    reservation.reste_payer += carburant_option.prix 
                    reservation.total_reduit_euro += carburant_option.prix
                    reservation.opt_plein_carburant_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_carburant = reservation.opt_plein_carburant
                        lv.opt_carburant_check = True
                        lv.save()
            else:
                reservation.opt_plein_carburant = carburant_option
                reservation.opt_plein_carburant_name = carburant_option.name
                reservation.opt_plein_carburant_prix = 0
                reservation.opt_plein_carburant_total = 0
                carburant_price = 0
                reservation.opt_plein_carburant_date = date.today()
                reservation.save()
                livraison = Livraison.objects.filter(reservation=reservation)
                for lv in livraison:
                    lv.opt_carburant = reservation.opt_plein_carburant
                    lv.opt_carburant_check = True
                    lv.save()
        
        sb_a_put = request_result.get("sb_a", None)
        _dbg("--- option sb_a --- put=", sb_a_put)
        if sb_a_put is not None :
            sb_a_discount = sb_a_put.get("sb_a_last_price",None)
            _dbg("   sb_a: discount =", sb_a_discount)
            sb_a_name = sb_a_put.get("sb_a_name",None)
            sb_a_option = Options.objects.filter(name=sb_a_name, zone= lieu_depart_obj.zone).first()
            _dbg("   sb_a: option =", getattr(sb_a_option, "name", None),
                 "| prix =", getattr(sb_a_option, "prix", None),
                 "| id =", getattr(sb_a_option, "id", None))
            if sb_a_discount is None:
                if not reservation.opt_payment_name:
                    description_sb_a = f"{sb_a_option.name} : {sb_a_option.prix * reservation.nbr_jour_reservation} € |"
                    total_to_pay += sb_a_option.prix * reservation.nbr_jour_reservation
                    _dbg("   -> A PAYER VIA STRIPE | total_to_pay =", total_to_pay)
                else:
                    is_edit = "yes"
                    _dbg("   -> AJOUT IMMEDIAT (deja paye) | is_edit = yes")
                    reservation.opt_siege_a = sb_a_option
                    reservation.opt_siege_a_name = sb_a_option.name
                    reservation.opt_siege_a_prix = sb_a_option.prix
                    reservation.opt_siege_a_total = sb_a_option.prix * reservation.nbr_jour_reservation
                    sb_a_price = sb_a_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += sb_a_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += sb_a_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_siege_a_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_sb_a = reservation.opt_siege_a
                        lv.opt_sb_a_check = True
                        lv.save()
            else:
                reservation.opt_siege_a = sb_a_option
                reservation.opt_siege_a_name = sb_a_option.name
                reservation.opt_siege_a_prix = 0
                reservation.opt_siege_a_total = 0
                sb_a_price = 0
                reservation.opt_siege_a_date = date.today()
                reservation.save()
                livraison = Livraison.objects.filter(reservation=reservation)
                for lv in livraison:
                    lv.opt_sb_a = reservation.opt_siege_a
                    lv.opt_sb_a_check = True
                    lv.save()

        sb_b_put = request_result.get("sb_b", None)
        _dbg("--- option sb_b --- put=", sb_b_put)
        if sb_b_put is not None :
            sb_b_discount = sb_b_put.get("sb_b_last_price",None)
            _dbg("   sb_b: discount =", sb_b_discount)
            sb_b_name = sb_b_put.get("sb_b_name",None)
            sb_b_option = Options.objects.filter(name=sb_b_name, zone= lieu_depart_obj.zone).first()
            _dbg("   sb_b: option =", getattr(sb_b_option, "name", None),
                 "| prix =", getattr(sb_b_option, "prix", None),
                 "| id =", getattr(sb_b_option, "id", None))
            if sb_b_discount is None:
                if not reservation.opt_payment_name:
                    description_sb_b = f"{sb_b_option.name} : {sb_b_option.prix * reservation.nbr_jour_reservation} € |"
                    total_to_pay += sb_b_option.prix * reservation.nbr_jour_reservation
                    _dbg("   -> A PAYER VIA STRIPE | total_to_pay =", total_to_pay)
                else:
                    is_edit = "yes"
                    _dbg("   -> AJOUT IMMEDIAT (deja paye) | is_edit = yes")
                    reservation.opt_siege_b = sb_b_option
                    reservation.opt_siege_b_name = sb_b_option.name
                    reservation.opt_siege_b_prix = sb_b_option.prix
                    reservation.opt_siege_b_total = sb_b_option.prix * reservation.nbr_jour_reservation
                    sb_b_price = sb_b_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += sb_b_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += sb_b_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_siege_b_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_sb_b = reservation.opt_siege_b
                        lv.opt_sb_b_check = True
                        lv.save()
            else:
                reservation.opt_siege_b = sb_b_option
                reservation.opt_siege_b_name = sb_b_option.name
                reservation.opt_siege_b_prix = 0
                reservation.opt_siege_b_total = 0
                sb_b_price = 0
                reservation.opt_siege_b_date = date.today()
                reservation.save()
                livraison = Livraison.objects.filter(reservation=reservation)
                for lv in livraison:
                    lv.opt_sb_b = reservation.opt_siege_b
                    lv.opt_sb_b_check = True
                    lv.save()

        sb_c_put = request_result.get("sb_c", None)
        _dbg("--- option sb_c --- put=", sb_c_put)
        if sb_c_put is not None :
            sb_c_discount = sb_c_put.get("sb_c_last_price",None)
            _dbg("   sb_c: discount =", sb_c_discount)
            sb_c_name = sb_c_put.get("sb_c_name",None)
            sb_c_option = Options.objects.filter(name=sb_c_name, zone= lieu_depart_obj.zone).first()
            _dbg("   sb_c: option =", getattr(sb_c_option, "name", None),
                 "| prix =", getattr(sb_c_option, "prix", None),
                 "| id =", getattr(sb_c_option, "id", None))
            if sb_c_discount is None:
                if not reservation.opt_payment_name:
                    description_sb_c = f"{sb_c_option.name} : {sb_c_option.prix * reservation.nbr_jour_reservation} € |"
                    total_to_pay += sb_c_option.prix * reservation.nbr_jour_reservation
                    _dbg("   -> A PAYER VIA STRIPE | total_to_pay =", total_to_pay)
                else:
                    is_edit = "yes"
                    _dbg("   -> AJOUT IMMEDIAT (deja paye) | is_edit = yes")
                    reservation.opt_siege_c = sb_c_option
                    reservation.opt_siege_c_name = sb_c_option.name
                    reservation.opt_siege_c_prix = sb_c_option.prix
                    reservation.opt_siege_c_total = sb_c_option.prix * reservation.nbr_jour_reservation
                    sb_c_price = sb_c_option.prix * reservation.nbr_jour_reservation
                    reservation.reste_payer += sb_c_option.prix * reservation.nbr_jour_reservation
                    reservation.total_reduit_euro += sb_c_option.prix * reservation.nbr_jour_reservation
                    reservation.opt_siege_c_date = date.today()
                    reservation.save()
                    livraison = Livraison.objects.filter(reservation=reservation)
                    for lv in livraison:
                        lv.opt_sb_c = reservation.opt_siege_c
                        lv.opt_sb_c_check = True
                        lv.save()
            else:
                reservation.opt_siege_c = sb_c_option
                reservation.opt_siege_c_name = sb_c_option.name
                reservation.opt_siege_c_prix = 0
                reservation.opt_siege_c_total = 0
                sb_c_price = 0
                reservation.opt_siege_c_date = date.today()
                reservation.save()
                livraison = Livraison.objects.filter(reservation=reservation)
                for lv in livraison:
                    lv.opt_sb_c = reservation.opt_siege_c
                    lv.opt_sb_c_check = True
                    lv.save()
        
        _dbg("--- RECAP ---")
        _dbg("is_edit=", is_edit, "| total_to_pay=", total_to_pay)
        _dbg("total_reduit_euro=", reservation.total_reduit_euro, "(avant:", old_total, ")")
        _dbg("reste_payer=", reservation.reste_payer, "| montant_paye=", reservation.montant_paye)
        _dbg("options apres -> nd_driver=", reservation.opt_nd_driver_name, "| klm=", reservation.opt_klm_name,
             "| carburant=", reservation.opt_plein_carburant_name, "| sb_a=", reservation.opt_siege_a_name,
             "| sb_b=", reservation.opt_siege_b_name, "| sb_c=", reservation.opt_siege_c_name)
        enregistrer_historique_options(reservation, historique_options_avant)
        if is_edit == "yes":
            sujet = f"Confirmation de vos changements sur la  reservation N°= {reservation.name}"
            expediteur = settings.DEFAULT_FROM_EMAIL
            # supplement reellement ajoute par cet appel
            supplement_options = reservation.total_reduit_euro - old_total
            _dbg("EMAIL: supplement_options =", supplement_options, "| destinataire =", reservation.email)
            def _m(lbl, v):
                _dbg("   %-24s = %-14r  (%s)" % (lbl, v, type(v).__name__))
            
            _dbg("--- MONTANTS ENVOYES A L'EMAIL ---")
            _m("initial_amount", old_total)
            _m("extra_fees", supplement_options)
            _m("total_amount", reservation.total_reduit_euro)
            _m("deposit_paid", reservation.montant_paye)
            _m("remaining_balance", reservation.reste_payer)
            _m("total_supplements", sum(v for v in [nd_driver_price, max_klm_price, carburant_price, sb_a_price, sb_b_price, sb_c_price] if v))
            _dbg("--- CONTROLES DE COHERENCE ---")
            try:
                _somme = old_total + supplement_options
                _dbg("   initial + frais      =", old_total, "+", supplement_options, "=", _somme,
                     "| total_amount =", reservation.total_reduit_euro,
                     "|", "OK" if _somme == reservation.total_reduit_euro else "!!! INCOHERENT")
            except Exception as _e:
                _dbg("   !!! addition impossible (types incompatibles):", type(old_total).__name__,
                     "+", type(supplement_options).__name__, "->", _e)
            try:
                _ecart = float(reservation.total_reduit_euro) - float(reservation.montant_paye) - float(reservation.reste_payer)
                _dbg("   total - acompte      =", float(reservation.total_reduit_euro) - float(reservation.montant_paye),
                     "| remaining_balance =", reservation.reste_payer,
                     "| ecart =", _ecart, "|", "OK" if abs(_ecart) < 0.01 else "!!! INCOHERENT")
            except Exception as _e:
                _dbg("   !!! controle solde impossible:", _e)
            _dbg("--- PRIX PAR OPTION (None = non touchee par cette action) ---")
            _m("nd_driver_price", nd_driver_price)
            _m("max_klm_price", max_klm_price)
            _m("carburant_price", carburant_price)
            _m("sb_a_price", sb_a_price)
            _m("sb_b_price", sb_b_price)
            _m("sb_c_price", sb_c_price)
            _dbg("--- CHAMPS opt_*_total en base (cumul historique) ---")
            _dbg("   nd_driver=", reservation.opt_nd_driver_total, "| klm=", reservation.opt_klm_total,
                 "| carburant=", reservation.opt_plein_carburant_total, "| sb_a=", reservation.opt_siege_a_total,
                 "| sb_b=", reservation.opt_siege_b_total, "| sb_c=", reservation.opt_siege_c_total)
            _dbg("   opt_protection_total=", reservation.opt_protection_total, "| protection=", protection_char)

            html_message = render_to_string('email/achat_protection_option_email.html', {
                "id":reservation.id,
                "referance":reservation.name,
                "mobile_one":reservation.lieu_depart.mobile,
                "adresse_one":reservation.lieu_depart.address,
                "mobile_two":reservation.lieu_retour.mobile,
                "adresse_two":reservation.lieu_retour.address,
                'client': reservation.client.nom,
                'client_prenom':reservation.client.prenom,
                'durrée':reservation.duree_dereservation,
                'model_name':reservation.model_name,
                'reste_paye':reservation.reste_payer,
                'caution':reservation.opt_protection_caution,
                "date_depart_char" : reservation.date_depart_char,
                "date_retour_char" : reservation.date_retour_char,
                "heure_depart_char" : reservation.heure_depart_char,
                "heure_retour_char" : reservation.heure_retour_char,
                'date_depart':reservation.date_depart_char,
                'heure_depart':reservation.heure_depart_char,
                'date_retoure':reservation.date_retour_char,
                'haure_retour':reservation.heure_retour_char,
                'lieu_depart':reservation.lieu_depart.name,
                'lieu_depart_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
                'lieu_retour':reservation.lieu_retour.name,
                'lieu_retour_id':f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
                'base_url': settings.API_BASE_URL,
                "protection_char": protection_char,
                "caution_actual": caution_actual,
                "nd_driver": reservation.opt_nd_driver_name, 
                "max_klm": reservation.opt_klm_name,
                "carburant": reservation.opt_plein_carburant_name,
                "sb_a": reservation.opt_siege_a_name,
                "sb_b": reservation.opt_siege_b_name,
                "sb_c": reservation.opt_siege_c_name,
                "old_nd_driver": old_nd_driver,
                "old_max_klm": old_max_klm,
                "old_carburant": old_carburant,
                "old_sb_a": old_sb_a,
                "old_sb_b": old_sb_b,
                "old_sb_c": old_sb_c,
                "new_protection_char": new_protection_char,
                "new_protection_price": supplement_options,
                "new_protection_caution": reservation.opt_protection_caution,
                "cation_diff": 0,
                "initial_amount": old_total,
                "extra_fees": supplement_options,
                "total_amount": reservation.total_reduit_euro,
                "deposit_paid": reservation.montant_paye,
                "remaining_balance": reservation.reste_payer,
                "caution_deposer": "non",
                "mode": "options",
                # en mode options la protection ne bouge pas -> badges sur les options ajoutees
                "nd_driver_price": nd_driver_price,
                "max_klm_price": max_klm_price,
                "carburant_price": carburant_price,
                "sb_a_price": sb_a_price,
                "sb_b_price": sb_b_price,
                "sb_c_price": sb_c_price,
                "total_supplements": sum(v for v in [nd_driver_price, max_klm_price, carburant_price, sb_a_price, sb_b_price, sb_c_price] if v),

            })

            send_mail(
                sujet,
                strip_tags(html_message),  
                expediteur,
                [reservation.email],
                html_message=html_message,
                fail_silently=False,
            )

        _dbg("EMAIL envoye (ou non concerne). Passage au bloc paiement.")
        if total_to_pay > 0 :
            description_finale = f"{description_one} {description_nd_driver} {description_klm} {description_carburant} {description_sb_a} {description_sb_b} {description_sb_c} {description_two}"
            reservation.add_options = "yes"
            reservation.save()
            request_factory = RequestFactory()
            fake_request = request_factory.post(
                path="/create-payment-session-option/",
                data=json.dumps({
                    "product_name": f"Prolongation N° : {reservation.name}",                           
                    "description": description_finale,
                    "images": [reservation.vehicule.modele.photo_link_pay] if reservation.vehicule.modele.photo_link_pay else [],
                    "unit_amount": int(float(total_to_pay) * 100),
                    "quantity": 1,
                    "currency": "eur",
                    "reservation_id": reservation.id,
                    "email": reservation.email,
                    "ref": ref, 
                    "klm": klm,
                    "carburant": carburant,
                    "sb_a": sb_a,
                    "sb_b": sb_b,
                    "sb_c": sb_c,
                    "nd_driver": nd_driver,
                    "nom": nom,
                    "prenom": prenom,
                    "birthday": birthday,
                    "permis_date": permis_date

                }),
                content_type="application/json"
            )
            payment_session_response = create_payment_session_option(fake_request)
            _dbg("stripe session status =", payment_session_response.status_code)
            if payment_session_response.status_code == 200:
                payment_session_data = json.loads(payment_session_response.content)
                session_id = payment_session_data.get("session_id", "")
                payment_url = payment_session_data.get("url", "")
                
                _dbg("RETOUR:", 'return JsonResponse({"modified": True ,')
                return JsonResponse({"modified": True ,
                                        "session_id": session_id,
                                        "payment_url": payment_url,
                                        "message": "medification effectuer avec succee"}, status=200)

            _dbg("RETOUR:", 'return JsonResponse({"modified":True ,"message": "medification effectuer avec succee"}, status=200)')
            return JsonResponse({"modified":True ,"message": "medification effectuer avec succee"}, status=200)

        # sortie quand il n'y a rien a payer (is_edit seul) : sans ce return
        # la vue renvoie None -> "The view didn't return an HttpResponse object" -> 500
        _dbg("RETOUR: fin sans paiement (is_edit seul)")
        return JsonResponse({"modified": True, "message": "medification effectuer avec succee"}, status=200)

    except json.JSONDecodeError:
        _dbg("RETOUR:", 'return JsonResponse({"error": "Données JSON invalides."}, status=400)')
        return JsonResponse({"error": "Données JSON invalides."}, status=400)
    except Exception as e:
        print("[ADD_OPT] EXCEPTION:", e, flush=True)
        traceback.print_exc()
        _dbg("RETOUR:", 'return JsonResponse({"error": str(e)}, status=500)')
        return JsonResponse({"error": str(e)}, status=500)

@csrf_exempt
def create_payment_session_option(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "Only POST requests are allowed"}, status=405)

        data = json.loads(request.body)
        product_name = data.get("product_name")
        description = data.get("description")
        images = data.get("images", [])
        unit_amount = data.get("unit_amount")
        quantity = data.get("quantity")
        currency = data.get("currency", "eur")
        reservation_id = data.get("reservation_id")
        customer_email = data.get("email")
        ref = data.get("ref") 
        klm = data.get("klm")
        carburant = data.get("carburant")
        sb_a = data.get("sb_a")
        sb_b = data.get("sb_b")
        sb_c = data.get("sb_c")
        nd_driver = data.get("nd_driver")
        nom = data.get("nom")
        prenom = data.get("prenom")
        birthday = data.get("birthday")
        permis_date = data.get("permis_date")

        if not all([product_name, description, unit_amount, quantity]):
            return JsonResponse({"error": "Missing required fields"}, status=400)

        unit_amount = int(unit_amount)
        quantity = int(quantity)

        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": currency,
                        "product_data": {
                            "name": product_name,
                            "description": description,
                            "images": images,
                        },
                        "unit_amount": unit_amount,
                    },
                    "quantity": quantity,
                },
            ],
            mode="payment",
            success_url= f"{settings.SITE_BASE_URL}/manage?email={customer_email}&reference={ref}",
            cancel_url=f"{settings.SITE_BASE_URL}/manage?email={customer_email}&reference={ref}",
            customer_email=customer_email,
            metadata={
                "reservation_id": str(reservation_id),
                "unit_amount": unit_amount,
                "ref": ref, 
                "klm": klm,
                "carburant": carburant,
                "sb_a": sb_a,
                "sb_b": sb_b,
                "sb_c": sb_c,
                "nd_driver": nd_driver,
                "nom": nom,
                "prenom": prenom,
                "birthday": birthday,
                "permis_date": permis_date,
                "type":"add_option"
            }
        )

        return JsonResponse({"session_id": checkout_session.id, "url": checkout_session.url}, status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)

def add_options_request_view(request):
    ref = request.GET.get("ref")
    nd_driver = request.GET.get("nd_driver")
    carburant = request.GET.get("carburant")
    sb_a = request.GET.get("sb_a")
    sb_b = request.GET.get("sb_b")
    sb_c = request.GET.get("sb_c")
    klm = request.GET.get("klm")
    country_code = request.headers.get("X-Country-Code")

    if not ref or not nd_driver or not carburant or not sb_a or not sb_b or not sb_c:
        return JsonResponse({"error": "Tout les parametres sont requis."}, status=400)
    
    try:
        resultats = add_options_request(
            ref=ref,
            klm=klm,
            nd_driver=nd_driver,
            carburant=carburant,
            sb_a=sb_a,
            sb_b=sb_b,
            sb_c=sb_c,
            country_code = country_code
        )
        return JsonResponse({"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})



def mes_reservations_view(request):
    client_id = request.GET.get("client_id")
    country_code = request.headers.get("X-Country-Code") 

    if not client_id :
        return JsonResponse({"error": "Le paramètres 'client_id' est requis."}, status=400)

    try:
        resultats = mes_reservations(
            client_id=client_id,
            country_code=country_code
        )
        return JsonResponse({"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})

@require_http_methods(["PUT"])
@csrf_exempt
def cancel_do_view(request):
    try:
        data = json.loads(request.body)
        ref = data.get("ref")
        reason = data.get("reason")
        country_code = request.headers.get("X-Country-Code")

        if not ref:
            return JsonResponse({"error": "Le champ 'ref' est requis."}, status=400)

        if not reason:
            return JsonResponse({"error": "Le champ 'reason' est requis."}, status=400)

        annuler_raison = AnnulerRaison.objects.filter(id=reason).first()
        reservation = Reservation.objects.filter(name=ref).first()
        if not reservation or not annuler_raison:
            return JsonResponse({"error": "Réservation non trouvée avec la référence spécifiée."}, status=404)
        livraisons = Livraison.objects.filter(reservation=reservation)
        if livraisons.exists():
            livraisons.delete()
        today = date.today()
        date_reservation = reservation.date_heure_debut.date()
        total = reservation.montant_paye
        periode_existe = Periode.objects.filter(
                date_debut__lte=date_reservation,
                date_fin__gte=date_reservation
            ).first()
        un_jour = 0
        if periode_existe :
            annulation = ConditionAnnulation.objects.filter(id=1).first()
            jours_restants = (date_reservation - today).days
            if (periode_existe.saison == annulation.haute_saison and jours_restants < annulation.haute_montant) or (periode_existe.saison == annulation.basse_saison and jours_restants < annulation.basse_montant):
                un_jour = reservation.prix_jour + 15
            elif (periode_existe.saison == annulation.haute_saison and jours_restants >= annulation.haute_montant) or (periode_existe.saison == annulation.basse_saison and jours_restants >= annulation.basse_montant):
                un_jour = 15
        else : 
            un_jour = reservation.prix_jour + 15
        
        if total and float(total) > float(un_jour) :
            rembourssement = True
            montant_rembourse = float(total) - float(un_jour) 
        else:
            rembourssement = False
            montant_rembourse = 00.0
        
        if rembourssement and montant_rembourse > 0:
            refund = RefundTable(
                reservation=reservation,
                amount=montant_rembourse,  
                status="en_attent",
                action_date=timezone.now()
            )
            refund.save()

        statut_avant_historique = reservation.status
        reservation.status = "annule"
        reservation.etat_reservation = "annule"
        reservation.annuler_raison = annuler_raison
        reservation.cancelation_date = timezone.now()
        reservation.save()
        # Historique : back-office si l'appel vient de cancel-from-system (Odoo), sinon client (espace client)
        if data.get("source_historique") == "backoffice":
            enregistrer_historique_statut(reservation, "changement_statut", statut_avant_historique, "annule", "backoffice",
                                          did_by=data.get("did_by"), raison=annuler_raison.name)
        else:
            enregistrer_historique_statut(reservation, "changement_statut", statut_avant_historique, "annule", "client",
                                          raison=annuler_raison.name)

        cautions = None
        cautions = GestionCaution.objects.filter(reservation=reservation)

        if cautions:
            for caution in cautions:
                fake_request = RequestFactory().post(
                    "/refund-caution/",
                    data=json.dumps({
                        "caution_id": caution.id,
                        "montant_remboursement": caution.caution,
                    }),
                    content_type="application/json"
                )
                refund_response = refund_caution(fake_request)

                try:
                    refund_data = json.loads(refund_response.content)
                    if refund_response.status_code != 200:
                        logger.error(
                            "Erreur remboursement caution_id=%s : %s",
                            caution.id, refund_data.get("error")
                        )
                except json.JSONDecodeError:
                    logger.error(
                        "Réponse invalide lors du remboursement caution_id=%s",
                        caution.id
                    ) 

        sujet = f"Annulation de votre reservation N°= {reservation.name}"
        expediteur = settings.DEFAULT_FROM_EMAIL
        
        html_message = render_to_string('email/annulation_email.html', {
            "referance":reservation.name,
            "annuler_raison":reservation.annuler_raison.name,
            "client":reservation.client.name,
            "receipt_url":f"{settings.API_BASE_URL}/cancel-receipt-download/?reservation_id={reservation.id}"
        })
        
        
        send_mail_historique(reservation.id, "annulation", 
            sujet,
            strip_tags(html_message),  
            expediteur,
            [reservation.email],
            html_message=html_message,
            fail_silently=False,
        )
        send_mail_historique(reservation.id, "annulation", 
            sujet,
            strip_tags(html_message),  
            expediteur,
            ["contact@safarelamir.com"],
            html_message=html_message,
            fail_silently=False,
        )
        taux = TauxChange.objects.filter(id=2).first()
        taux_change = taux.montant

        return JsonResponse({"rembourssement":rembourssement ,
                             "frais_annulation":un_jour * taux_change if country_code == "DZ" else un_jour,
                             "refund_amount":montant_rembourse * taux_change if country_code == "DZ" else montant_rembourse,
                             "message": "Modification effectuée avec succès."}, status=200)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Données JSON invalides."}, status=400)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def cancel_request_view(request):
    ref = request.GET.get("ref")
    country_code = request.headers.get("X-Country-Code")

    if not ref :
        return JsonResponse({"error": "Le paramètres 'ref' est requis."}, status=400)

    try:
        resultats = cencel_request(
            ref=ref,
            country_code=country_code
        )
        if "success" in resultats:
            return JsonResponse({"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
        else:
            return JsonResponse({"results": resultats}, status=404, json_dumps_params={"ensure_ascii": False})
    except ValueError as ve:
        return JsonResponse({"error": str(ve)}, status=400, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})
        
@csrf_exempt
def verify_and_calculate_view(request):
    ref = request.GET.get("ref")
    lieu_depart = request.GET.get("lieu_depart")
    lieu_retour = request.GET.get("lieu_retour")
    date_depart = request.GET.get("date_depart")
    heure_depart = request.GET.get("heure_depart")
    date_retour = request.GET.get("date_retour")
    heure_retour = request.GET.get("heure_retour")
    backoffice = request.GET.get("backoffice")
    country_code = request.headers.get("X-Country-Code")
     

    if not date_retour or not date_depart:
        return JsonResponse({"error": "Les paramètres 'date_retour' et 'date_depart' sont requis."}, status=400)
    if not lieu_depart:
        return JsonResponse({"error": "Le paramètre 'lieu_depart' est requis."}, status=400, json_dumps_params={"ensure_ascii": False})
    if not lieu_retour:
        return JsonResponse({"error": "Le paramètre 'lieu_retour' est requis."}, status=400, json_dumps_params={"ensure_ascii": False})
    if not heure_depart or not heure_retour:
        return JsonResponse({"error": "Les paramètres 'heure_depart' et 'heure_retour' sont requis."}, status=400, json_dumps_params={"ensure_ascii": False})

    try:
        resultats = verify_and_calculate(
            ref=ref,
            lieu_depart = lieu_depart,
            lieu_retour = lieu_retour,
            date_depart = date_depart,
            heure_depart = heure_depart,
            date_retour = date_retour,
            heure_retour = heure_retour,
            country_code = country_code,
            backoffice = backoffice
        )
        if isinstance(resultats, dict) and "error" in resultats:
            return JsonResponse({"error": resultats["error"]}, status=400, json_dumps_params={"ensure_ascii": False})
        return JsonResponse({"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})

def ma_reservation_view(request):
    ref = request.GET.get("ref")
    email = request.GET.get("email")
    country_code = request.headers.get("X-Country-Code")

    if not ref or not email:
        return JsonResponse({"error": "Les paramètres 'ref' et 'email' sont requis."}, status=400)

    try:
        resultats = ma_reservation_detail(
            ref=ref,
            email=email,
            country_code=country_code
        )
        protection = protections(ref=ref, email=email, country_code=country_code)
        options = option_ma_reservation(ref=ref, email=email, country_code=country_code)
        if not options or not protection or not resultats:
            return JsonResponse({"protections":protection,"options": options ,"results": resultats}, status=404, json_dumps_params={"ensure_ascii": False})
        return JsonResponse({"protections":protection,"options": options ,"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})

def otp_send_client(request):
    if request.method == "GET":
        try:
            email = request.GET.get("email")

            if not email :
                return JsonResponse({"sent": False, "message": "Tous les champs (email, nom, prénom) sont requis."})

            result = otp_send(email)
            if result["client_id"] != None and result["account"] != None:
                return JsonResponse({"sent":True, "success": True, "client_id": result["client_id"]})
            else:
                return JsonResponse({"sent":False, "success": False, "account": result["account"]})

        except Exception as e:
            return JsonResponse({"sent": False, "message": f"Erreur: {str(e)}"})

    return JsonResponse({"sent": False, "message": "Méthode non autorisée. Utilisez GET."})

@csrf_exempt
def otp_verify_client(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body.decode('utf-8'))
            email = data.get("email")
            otp = data.get("otp")
            client_id = data.get("client_id")

            if not email or not otp:
                return JsonResponse({"success": False, "message": "Email et OTP sont requis."})

            result = otp_verify(email, otp, client_id)
            return JsonResponse(result)
        except Exception as e:
            return JsonResponse({"success": False, "message": f"Erreur: {str(e)}"})

    return JsonResponse({"success": False, "message": "Méthode non autorisée. Utilisez POST."})

def search_result_view(request):
    lieu_depart_id = request.GET.get("lieu_depart_id")
    lieu_retour_id = request.GET.get("lieu_retour_id")
    date_depart = request.GET.get("date_depart")
    heure_depart = request.GET.get("heure_depart")
    date_retour = request.GET.get("date_retour")
    heure_retour = request.GET.get("heure_retour")
    client_id = request.GET.get("client_id")
    prime_code = request.GET.get("prime_code")
    country_code = request.GET.get("country_code")

    if not country_code :
        country_code = request.headers.get("X-Country-Code")

    if not date_depart or not date_retour:
        return JsonResponse({"error": "Les paramètres 'date_depart' et 'date_retour' sont requis."}, status=400)

    try:
        resultats = search_result_vehicule(
            lieu_depart_id=int(lieu_depart_id),
            lieu_retour_id=int(lieu_retour_id),
            date_depart=date_depart,
            heure_depart=heure_depart,
            date_retour=date_retour,
            heure_retour=heure_retour,
            client_id=client_id,
            prime_code=prime_code,
            country_code=country_code,
        )

        if isinstance(resultats, list):
            if country_code != "DZ":
                resultats = [
                    vehicule for vehicule in resultats
                    if not (
                        (vehicule.get("hors_zone") or vehicule.get("hors_ville"))
                        and vehicule.get("last_total", 0) < 230
                    )
                ]
            else:
                resultats = [
                    vehicule for vehicule in resultats
                    if not (
                        (vehicule.get("hors_zone") or vehicule.get("hors_ville"))
                        and vehicule.get("last_total", 0) < 62100
                    )
                ]

        free_options = []
        if client_id :
            free_options = free_options_f(client_id)
        return JsonResponse({"free_options":free_options,"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})

def search_price_view(request):
    lieu_depart_id = request.GET.get("lieu_depart_id")
    lieu_retour_id = request.GET.get("lieu_retour_id")
    date_depart = request.GET.get("date_depart")
    heure_depart = request.GET.get("heure_depart")
    date_retour = request.GET.get("date_retour")
    heure_retour = request.GET.get("heure_retour")

    if not date_depart or not date_retour:
        return JsonResponse({"error": "Les paramètres 'date_depart' et 'date_retour' sont requis."}, status=400)

    try:
        # Appeler le service pour rechercher les tarifs
        resultats = rechercher_tarifs(
            lieu_depart_id=int(lieu_depart_id),
            lieu_retour_id=int(lieu_retour_id),
            date_depart=date_depart,
            heure_depart=heure_depart,
            date_retour=date_retour,
            heure_retour=heure_retour,
        )
        return JsonResponse({"results": resultats}, status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def search_vehicles(request):
    lieu_depart_id = request.GET.get("lieu_depart_id")
    lieu_retour_id = request.GET.get("lieu_retour_id")
    date_depart = request.GET.get("date_depart")
    heure_depart = request.GET.get("heure_depart")
    date_retour = request.GET.get("date_retour")
    heure_retour = request.GET.get("heure_retour")

    try:
        vehicles = rechercher_vehicules_disponibles(
            lieu_depart_id=int(lieu_depart_id),
            lieu_retour_id=int(lieu_retour_id),
            date_depart=date_depart,
            heure_depart=heure_depart,
            date_retour=date_retour,
            heure_retour=heure_retour,
        )
        vehicle_data = list(vehicles.values())
        return JsonResponse({"success": True, "vehicles": vehicle_data})
    except ValueError as e:
        return JsonResponse({"success": False, "error": str(e)})

def home(request):
    return HttpResponse("This is the homepage")

def zone_list(request):
    zones = Zone.objects.all()
    return render(request, 'zone_list.html', {'zones': zones})

def lieux_list(request):
    lieux = Lieux.objects.all()
    return render(request, 'lieux_list.html', {'lieux': lieux})

class LieuxViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Lieux.objects.all().order_by('id')
    serializer_class = LieuxSerializer

    def list(self, request):
        queryset = Lieux.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        lieu = self.queryset.get(pk=pk)
        serializer = self.serializer_class(lieu)
        return Response(serializer.data)

    def update(self, request, pk=None):
        lieu = self.queryset.get(pk=pk)
        serializer = self.serializer_class(lieu,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        lieu = self.queryset.get(pk=pk)
        lieu.delete()
        return Response(status=204)



class CategorieViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Categorie.objects.all()
    serializer_class = CategorieSerializer

    def list(self, request):
        queryset = Categorie.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        categorie = self.queryset.get(pk=pk)
        serializer = self.serializer_class(categorie)
        return Response(serializer.data)

    def update(self, request, pk=None):
        categorie = self.queryset.get(pk=pk)
        serializer = self.serializer_class(categorie,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        categorie = self.queryset.get(pk=pk)
        categorie.delete()
        return Response(status=204)


class ModeleViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Modele.objects.all()
    serializer_class = ModeleSerializer

    def list(self, request):
        queryset = Modele.objects.filter(
            vehicule__active_test=True
        ).distinct()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        modele = self.queryset.get(pk=pk)
        serializer = self.serializer_class(modele)
        return Response(serializer.data)

    def update(self, request, pk=None):
        modele = self.queryset.get(pk=pk)
        serializer = self.serializer_class(modele,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        modele = self.queryset.get(pk=pk)
        modele.delete()
        return Response(status=204)


class VehiculeViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Vehicule.objects.all()
    serializer_class = VehiculeSerializer

    def list(self, request):
        queryset = Vehicule.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        vehicule = self.queryset.get(pk=pk)
        serializer = self.serializer_class(vehicule)
        return Response(serializer.data)

    def update(self, request, pk=None):
        vehicule = self.queryset.get(pk=pk)
        serializer = self.serializer_class(vehicule,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        vehicule = self.queryset.get(pk=pk)
        vehicule.delete()
        return Response(status=204)


class CategorieClientViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = CategorieClient.objects.all()
    serializer_class = CategorieClientSerializer

    def list(self, request):
        queryset = CategorieClient.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        categorie_client = self.queryset.get(pk=pk)
        serializer = self.serializer_class(categorie_client)
        return Response(serializer.data)

    def update(self, request, pk=None):
        categorie_client = self.queryset.get(pk=pk)
        serializer = self.serializer_class(categorie_client,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        categorie_client = self.queryset.get(pk=pk)
        categorie_client.delete()
        return Response(status=204)

class SoldeParrainageViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = SoldeParrainage.objects.all()
    serializer_class = SoldeParrainageSerializer

    def list(self, request):
        queryset = SoldeParrainage.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        solde_parrainage = self.queryset.get(pk=pk)
        serializer = self.serializer_class(solde_parrainage)
        return Response(serializer.data)

    def update(self, request, pk=None):
        solde_parrainage = self.queryset.get(pk=pk)
        serializer = self.serializer_class(solde_parrainage,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        solde_parrainage = self.queryset.get(pk=pk)
        solde_parrainage.delete()
        return Response(status=204)

class ListeClientViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = ListeClient.objects.all()
    serializer_class = ListeClientSerializer

    def list(self, request):
        queryset = ListeClient.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        liste_client = self.queryset.get(pk=pk)
        serializer = self.serializer_class(liste_client)
        return Response(serializer.data)

    def update(self, request, pk=None):
        liste_client = self.queryset.get(pk=pk)
        serializer = self.serializer_class(liste_client,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        liste_client = self.queryset.get(pk=pk)
        liste_client.delete()
        return Response(status=204)

class SaisonViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Saison.objects.all()
    serializer_class = SaisonSerializer

    def list(self, request):
        queryset = Saison.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        saison = self.queryset.get(pk=pk)
        serializer = self.serializer_class(saison)
        return Response(serializer.data)

    def update(self, request, pk=None):
        saison = self.queryset.get(pk=pk)
        serializer = self.serializer_class(saison,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        saison = self.queryset.get(pk=pk)
        saison.delete()
        return Response(status=204)

class PeriodeViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Periode.objects.all()
    serializer_class = PeriodeSerializer

    def list(self, request):
        queryset = Periode.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        periode = self.queryset.get(pk=pk)
        serializer = self.serializer_class(periode)
        return Response(serializer.data)

    def update(self, request, pk=None):
        periode = self.queryset.get(pk=pk)
        serializer = self.serializer_class(periode,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        periode = self.queryset.get(pk=pk)
        periode.delete()
        return Response(status=204)

class NombreDeJourViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = NombreDeJour.objects.all()
    serializer_class = NombreDeJourSerializer

    def list(self, request):
        queryset = NombreDeJour.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        nb_jour = self.queryset.get(pk=pk)
        serializer = self.serializer_class(nb_jour)
        return Response(serializer.data)

    def update(self, request, pk=None):
        nb_jour = self.queryset.get(pk=pk)
        serializer = self.serializer_class(nb_jour,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        nb_jour = self.queryset.get(pk=pk)
        nb_jour.delete()
        return Response(status=204)


class TarifsViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Tarifs.objects.all()
    serializer_class = TarifsSerializer

    def list(self, request):
        queryset = Tarifs.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        tarif = self.queryset.get(pk=pk)
        serializer = self.serializer_class(tarif)
        return Response(serializer.data)

    def update(self, request, pk=None):
        tarif = self.queryset.get(pk=pk)
        serializer = self.serializer_class(tarif,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        tarif = self.queryset.get(pk=pk)
        tarif.delete()
        return Response(status=204)

class OptionsViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Options.objects.all()
    serializer_class = OptionsSerializer

    def list(self, request):
        queryset = Options.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        option = self.queryset.get(pk=pk)
        serializer = self.serializer_class(option)
        return Response(serializer.data)

    def update(self, request, pk=None):
        option = self.queryset.get(pk=pk)
        serializer = self.serializer_class(option,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        option = self.queryset.get(pk=pk)
        option.delete()
        return Response(status=204)


class FraisLivraisonViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = FraisLivraison.objects.all()
    serializer_class = FraisLivraisonSerializer

    def list(self, request):
        queryset = FraisLivraison.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        frais_livraison = self.queryset.get(pk=pk)
        serializer = self.serializer_class(frais_livraison)
        return Response(serializer.data)

    def update(self, request, pk=None):
        frais_livraison = self.queryset.get(pk=pk)
        serializer = self.serializer_class(frais_livraison,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        frais_livraison = self.queryset.get(pk=pk)
        frais_livraison.delete()
        return Response(status=204)


class SupplementViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Supplement.objects.all()
    serializer_class = SupplementSerializer

    def list(self, request):
        queryset = Supplement.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        supplement = self.queryset.get(pk=pk)
        serializer = self.serializer_class(supplement)
        return Response(serializer.data)

    def update(self, request, pk=None):
        supplement = self.queryset.get(pk=pk)
        serializer = self.serializer_class(supplement,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        supplement = self.queryset.get(pk=pk)
        supplement.delete()
        return Response(status=204)

class PromotionViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Promotion.objects.all()
    serializer_class = PromotionSerializer

    def list(self, request):
        queryset = Promotion.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        promotion = self.queryset.get(pk=pk)
        serializer = self.serializer_class(promotion)
        return Response(serializer.data)

    def update(self, request, pk=None):
        promotion = self.queryset.get(pk=pk)
        serializer = self.serializer_class(promotion,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        promotion = self.queryset.get(pk=pk)
        promotion.delete()
        return Response(status=204)


class ReservationViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Reservation.objects.all()
    serializer_class = ReservationSerializer

    def get_context(self, request):
        return {
            'request': request,
            'country_code': request.headers.get('X-Country-Code')
        }

    def list(self, request):
        queryset = Reservation.objects.all()
        serializer = self.serializer_class(queryset, many=True, context=self.get_context(request))
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data, context=self.get_context(request))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        reservation = self.queryset.get(pk=pk)
        serializer = self.serializer_class(reservation, context=self.get_context(request))
        return Response(serializer.data)

    def update(self, request, pk=None):
        reservation = self.queryset.get(pk=pk)
        serializer = self.serializer_class(reservation, data=request.data, context=self.get_context(request))
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def destroy(self, request, pk=None):
        reservation = self.queryset.get(pk=pk)
        reservation.delete()
        return Response(status=204)



    def destroy(self, request, pk=None):
        reservation = self.queryset.get(pk=pk)
        reservation.delete()
        return Response(status=204)


class LivraisonViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Livraison.objects.all()
    serializer_class = LivraisonSerializer

    def list(self, request):
        queryset = Livraison.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        livraison = self.queryset.get(pk=pk)
        serializer = self.serializer_class(livraison)
        return Response(serializer.data)

    def update(self, request, pk=None):
        livraison = self.queryset.get(pk=pk)
        serializer = self.serializer_class(livraison,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        livraison = self.queryset.get(pk=pk)
        livraison.delete()
        return Response(status=204)


class TauxChangeViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = TauxChange.objects.all()
    serializer_class = TauxChangeSerializer

    def list(self, request):
        queryset = TauxChange.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change)
        return Response(serializer.data)

    def update(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        taux_change.delete()
        return Response(status=204)


class BookCarViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = BookCar.objects.all()
    serializer_class = BookCarSerializer

    def list(self, request):
        queryset = BookCar.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change)
        return Response(serializer.data)

    def update(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        taux_change.delete()
        return Response(status=204)


class ConditionAnnulationViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = ConditionAnnulation.objects.all()
    serializer_class = ConditionAnnulationSerializer

    def list(self, request):
        queryset = ConditionAnnulation.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change)
        return Response(serializer.data)

    def update(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)



    def destroy(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        taux_change.delete()
        return Response(status=204)



class PaymentViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer

    def list(self, request):
        queryset = Payment.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change)
        return Response(serializer.data)

    def update(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def destroy(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        taux_change.delete()
        return Response(status=204)

class HistoriqueSoldeViewset(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]
    queryset = HistoriqueSolde.objects.all()
    serializer_class = HistoriqueSoldeSerializer

    def list(self, request):
        queryset = HistoriqueSolde.objects.all()
        serializer = self.serializer_class(queryset, many=True)
        return Response(serializer.data)

    def create(self, request):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def retrieve(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change)
        return Response(serializer.data)

    def update(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        serializer = self.serializer_class(taux_change,data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        else:
            return Response(serializer.errors, status=400)

    def destroy(self, request, pk=None):
        taux_change = self.queryset.get(pk=pk)
        taux_change.delete()
        return Response(status=204)

def caution_receipt_download(request):
    livraison_id = request.GET.get("livraison_id")

    if not livraison_id:
        return HttpResponse("Livraison non disponible", status=404)

    livraison = get_object_or_404(Livraison, id=livraison_id)

    caution = float(livraison.opt_protection_caution) if livraison.opt_protection_caution else 0.00
    degradation = float(livraison.degradation_limit_euro) if livraison.degradation_limit_euro else 0.00

    context = {
        "ref": livraison.reservation.name,
        "date_retour": livraison.reservation.date_heure_fin.date(),
        "caution": round(caution, 2),
        "montant_retenu": round(degradation, 2),
        "montant_remboursé": round(caution - degradation, 2),
    }

    html_string = render_to_string("caution_receipt.html", context)
    pdf_file = HTML(string=html_string).write_pdf()

    response = HttpResponse(pdf_file, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename="reçu_{livraison.reservation.name}.pdf"'

    return response


def cancel_receipt_download(request):
    reservation_id = request.GET.get("reservation_id")

    if not reservation_id:
        return HttpResponse("Reservation non disponible", status=404)

    reservation = get_object_or_404(Reservation, id=reservation_id)
    refunds = RefundTable.objects.filter(reservation=reservation)
    total_refund = 0
    for refund in refunds:
        if refund.status == 'en_attent' or refund.status == 'effectuer':
            total_refund += float(refund.amount)

    ref =  reservation.name

    fee = float(reservation.montant_paye) - float(total_refund)
    refund = float(total_refund)

    un_jour = round(fee, 2)
    montant_rembourse = round(refund, 2)
    total = reservation.montant_paye if reservation.montant_paye and reservation.montant_paye > 0 else 0.00

    context = {
        "ref": ref,
        "date_annule": reservation.cancelation_date.date(),
        "montant_rembourse": round(montant_rembourse, 2),
        "un_jour": round(un_jour, 2),
        "total":round(total, 2),
    }

    html_string = render_to_string("cancel_receipt.html", context)
    pdf_file = HTML(string=html_string).write_pdf()

    response = HttpResponse(pdf_file, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename="reçu_{reservation.name}.pdf"'

    return response

from django.core.mail import get_connection


def _classer_erreur_mail(e, etape):
    """Retourne (type_erreur, message) pour une exception levee pendant l'envoi d'un mail."""
    import smtplib, socket
    from django.template import TemplateDoesNotExist, TemplateSyntaxError
    if isinstance(e, (TemplateDoesNotExist, TemplateSyntaxError)) or etape == "template":
        return "template_error", "Erreur lors de la generation du contenu de l'email (template)."
    if isinstance(e, smtplib.SMTPAuthenticationError):
        return "smtp_auth_error", "Erreur serveur mail : authentification SMTP refusee."
    if isinstance(e, smtplib.SMTPRecipientsRefused):
        return "smtp_recipient_refused", "Erreur serveur mail : adresse destinataire refusee."
    if isinstance(e, smtplib.SMTPSenderRefused):
        return "smtp_sender_refused", "Erreur serveur mail : adresse expediteur refusee."
    if isinstance(e, (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, socket.timeout, TimeoutError, ConnectionError, socket.gaierror)):
        return "smtp_connection_error", "Erreur serveur mail : connexion impossible ou delai depasse."
    if isinstance(e, smtplib.SMTPException):
        return "smtp_error", "Erreur serveur mail (SMTP)."
    if isinstance(e, ValueError):
        return "invalid_email", "Adresse email invalide."
    return "other_error", "Erreur inconnue lors de l'envoi de l'email."


@csrf_exempt
def create_complement_payment_reservation(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "Only POST requests are allowed"}, status=405)

        data = json.loads(request.body)

        reservation_id = data.get("reservation_id")

        reservation = Reservation.objects.get(id=reservation_id)

        product_name = f"Réservation N° : {reservation.name}" if reservation else None
        description = f"Réservation du {reservation.model_name} du {reservation.date_depart_char} à {reservation.heure_depart_char} au {reservation.date_retour_char} à {reservation.heure_retour_char}" if reservation else None
        quantity = 1 
        if reservation.status != "confirmee" and reservation.opt_payment_name:
            unit_amount = float(reservation.prix_jour or 0) * 100
        else:
            unit_amount = float(reservation.reste_payer or 0) * 100
        montant_a_payer = round(unit_amount / 100, 2)
        images = [reservation.modele.photo_link_pay]
        customer_email = reservation.email

        if not all([product_name, description, unit_amount, quantity]):
            return JsonResponse({"error": "Missing required fields"}, status=400)

        unit_amount = int(unit_amount)
        quantity = int(quantity)

        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[
                {
                    "price_data": {
                        "currency": "eur",
                        "product_data": {
                            "name": product_name,
                            "description": description,
                            "images": images,
                        },
                        "unit_amount": unit_amount,
                    },
                    "quantity": quantity,
                },
            ],
            mode="payment",
            success_url=f"{settings.SITE_BASE_URL}/",
            cancel_url=f"{settings.SITE_BASE_URL}/",
            customer_email=customer_email,
            metadata={
                "reservation_id": str(reservation_id),
                "reste_payer": str(unit_amount), 
                "type":"Complet"
            }
        )

        mail_envoye = False
        mail_erreur = None
        etape = "template"
        try:
            sujet = f"Safar El Amir – Réservation n° {reservation.name} – Complément de paiement"
            expediteur = settings.DEFAULT_FROM_EMAIL

            html_message = render_to_string('email/complement_payment.html', {
                "reference": reservation.name,
                "client_name": reservation.client.name,
                "payment_method": "En ligne",
                "payment_amount": montant_a_payer,
                "reste": max(0, round(float(reservation.total_reduit_euro or 0) - float(reservation.montant_paye or 0) - montant_a_payer, 2)),
                "reste_amouont": 0,
                "url": checkout_session.url,
                "model_name": reservation.model_name,
                "total_days": reservation.nbr_jour_reservation,
                "caution": reservation.opt_protection_caution,
                "date_depart": reservation.date_depart_char,
                "heure_depart": reservation.heure_depart_char,
                "lieu_depart": reservation.lieu_depart.name,
                "number_depart": reservation.lieu_depart.mobile,
                "address_depart": reservation.lieu_depart.address,
                "lieu_depart_id": f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_depart.id}",
                "date_retour": reservation.date_retour_char,
                "heure_retour": reservation.heure_retour_char,
                "lieu_retour": reservation.lieu_retour.name,
                "number_retour": reservation.lieu_retour.mobile,
                "address_retour": reservation.lieu_retour.address,
                "lieu_retour_id": f"{settings.API_BASE_URL}/location-description/?lieu_id={reservation.lieu_retour.id}",
            })

            etape = "envoi"
            from django.core.validators import validate_email
            from django.core.exceptions import ValidationError
            if not customer_email or not str(customer_email).strip():
                raise ValueError("Email vide")
            try:
                validate_email(str(customer_email).strip())
            except ValidationError:
                raise ValueError(f"Email invalide : {customer_email}")

            send_mail_historique(reservation.id, "paiement", 
                sujet,
                strip_tags(html_message),
                expediteur,
                [customer_email],
                html_message=html_message,
                fail_silently=False,
                connection=get_connection(timeout=10),
            )
            mail_envoye = True
        except Exception as e:
            type_erreur, message_erreur = _classer_erreur_mail(e, etape)
            mail_erreur = {
                "type": type_erreur,
                "message": message_erreur,
                "detail": f"{type(e).__name__}: {e}",
            }
            print(f"[MAIL ECHEC] reservation={reservation_id} email={customer_email} type={type_erreur} exception={type(e).__name__}: {e}")
            logger.exception("Envoi mail complément de paiement impossible (réservation %s) : %s", reservation_id, e)

        return JsonResponse({
            "session_id": checkout_session.id,
            "url": checkout_session.url,
            "mail_envoye": mail_envoye,
            "mail_erreur": mail_erreur,
        }, status=200)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


# =============================================================================
# Nouveau flux compte client : otp-send -> otp-verify -> account
# Les vues otp_send_client / otp_verify_client ci-dessus restent en service.
# =============================================================================

def _corps_json(request):
    """Retourne (data, None) ou (None, reponse d'erreur)."""
    try:
        return json.loads(request.body.decode('utf-8')), None
    except (ValueError, UnicodeDecodeError):
        return None, JsonResponse(
            {"success": False, "error": "invalid_json",
             "message": "Corps de requête JSON invalide."}, status=400)


@csrf_exempt
def account_otp_send_view(request):
    """Etape 1 : POST {"email": "..."} -> envoie le code OTP."""
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "method_not_allowed",
                             "message": "Utilisez POST."}, status=405)

    data, erreur = _corps_json(request)
    if erreur:
        return erreur

    email = (data.get("email") or "").strip()
    if not email:
        return JsonResponse({"success": False, "error": "email_required",
                             "message": "L'adresse email est requise."}, status=400)

    envoye, motif = send_otp_code(email)
    if envoye:
        return JsonResponse({"success": True, "message": "Code envoyé."}, status=200)

    if motif == "unknown_email":
        return JsonResponse({"success": False, "error": "unknown_email",
                             "message": "Aucun compte ne correspond à cette adresse email."},
                            status=400)

    # Panne SMTP : on trace le detail cote serveur, pas cote client.
    logger.error("Envoi OTP impossible pour %s : %s", email, motif)
    return JsonResponse({"success": False, "error": "mail_error",
                         "message": "L'envoi de l'email a échoué, réessayez."}, status=502)


@csrf_exempt
def account_otp_verify_view(request):
    """Etape 2 : POST {"email": "...", "otp": "..."} -> client_id + token."""
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "method_not_allowed",
                             "message": "Utilisez POST."}, status=405)

    data, erreur = _corps_json(request)
    if erreur:
        return erreur

    email = (data.get("email") or "").strip()
    otp = str(data.get("otp") or "").strip()
    if not email or not otp:
        return JsonResponse({"success": False, "error": "missing_fields",
                             "message": "L'email et le code sont requis."}, status=400)

    resultat = check_otp_code(email, otp)

    if resultat["success"]:
        return JsonResponse({
            "success": True,
            "client_id": resultat["client_id"],
            "token": resultat["token"],
            "expires_in": ACCOUNT_TOKEN_MAX_AGE_DAYS * 24 * 3600,
        }, status=200)

    messages = {
        "unknown_email": "Aucun compte ne correspond à cette adresse email.",
        "no_pending_otp": "Aucun code en attente. Demandez un nouveau code.",
        "expired": "Ce code a expiré. Demandez un nouveau code.",
        "too_many_attempts": "Trop de tentatives. Demandez un nouveau code.",
        "incorrect": "Code incorrect.",
    }
    reponse = {
        "success": False,
        "error": resultat["error"],
        "message": messages.get(resultat["error"], "Code invalide."),
    }
    if "attempts_left" in resultat:
        reponse["attempts_left"] = resultat["attempts_left"]

    return JsonResponse(reponse, status=400)


def account_detail_view(request):
    """
    Etape 3 : GET avec l'entete `Authorization: Bearer <token>`.
    Le client_id est lu DANS le token, jamais dans la requete : un porteur de
    token ne peut donc consulter que son propre compte.
    """
    if request.method != "GET":
        return JsonResponse({"success": False, "error": "method_not_allowed",
                             "message": "Utilisez GET."}, status=405)

    entete = request.headers.get("Authorization", "")
    if not entete.startswith("Bearer "):
        return JsonResponse({"success": False, "error": "missing_token",
                             "message": "Entête Authorization: Bearer <token> requis."},
                            status=401)

    try:
        client_id = verify_account_token(entete[7:].strip())
    except SignatureExpired:
        return JsonResponse({"success": False, "error": "token_expired",
                             "message": "Session expirée, reconnectez-vous."}, status=401)
    except (BadSignature, ValueError):
        return JsonResponse({"success": False, "error": "invalid_token",
                             "message": "Token invalide."}, status=401)

    infos = get_account_info(client_id)
    if infos is None:
        return JsonResponse({"success": False, "error": "client_not_found",
                             "message": "Ce compte n'existe plus."}, status=404)

    return JsonResponse({"success": True, "client": infos},
                        status=200, encoder=DjangoJSONEncoder)


# =============================================================================
# Nouveau flux "ma reservation" : otp-send -> otp-verify -> detail
# ma_reservation_view / search-ma-reservation/ restent en service.
# =============================================================================

def _client_du_token(request):
    """
    Lit `Authorization: Bearer <token>` et retourne (client_id, None)
    ou (None, reponse d'erreur 401).
    """
    entete = request.headers.get("Authorization", "")
    if not entete.startswith("Bearer "):
        return None, JsonResponse(
            {"success": False, "error": "missing_token",
             "message": "Entête Authorization: Bearer <token> requis."}, status=401)
    try:
        return verify_account_token(entete[7:].strip()), None
    except SignatureExpired:
        return None, JsonResponse(
            {"success": False, "error": "token_expired",
             "message": "Session expirée, reconnectez-vous."}, status=401)
    except (BadSignature, ValueError):
        return None, JsonResponse(
            {"success": False, "error": "invalid_token",
             "message": "Token invalide."}, status=401)


@csrf_exempt
def reservation_otp_send_view(request):
    """Etape 1 : POST {"email": "...", "ref": "..."} -> envoie le code OTP."""
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "method_not_allowed",
                             "message": "Utilisez POST."}, status=405)

    data, erreur = _corps_json(request)
    if erreur:
        return erreur

    email = (data.get("email") or "").strip()
    ref = str(data.get("ref") or "").strip()
    if not email or not ref:
        return JsonResponse({"success": False, "error": "missing_fields",
                             "message": "L'email et la référence sont requis."}, status=400)

    envoye, motif = send_reservation_otp(email, ref)
    if envoye:
        return JsonResponse({"success": True, "message": "Code envoyé."}, status=200)

    if motif == "no_match":
        # Motif unique : ne pas reveler si la reference existe.
        return JsonResponse({"success": False, "error": "no_match",
                             "message": "Aucune réservation ne correspond à cette référence et cet email."},
                            status=400)

    logger.error("Envoi OTP réservation impossible (%s / %s) : %s", ref, email, motif)
    return JsonResponse({"success": False, "error": "mail_error",
                         "message": "L'envoi de l'email a échoué, réessayez."}, status=502)


@csrf_exempt
def reservation_otp_verify_view(request):
    """
    Etape 2 : POST {"email": "...", "otp": "..."} -> client_id + token.
    Meme verification et meme token que /account/otp-verify/.
    """
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "method_not_allowed",
                             "message": "Utilisez POST."}, status=405)

    data, erreur = _corps_json(request)
    if erreur:
        return erreur

    email = (data.get("email") or "").strip()
    otp = str(data.get("otp") or "").strip()
    if not email or not otp:
        return JsonResponse({"success": False, "error": "missing_fields",
                             "message": "L'email et le code sont requis."}, status=400)

    resultat = check_otp_code(email, otp)

    if resultat["success"]:
        return JsonResponse({
            "success": True,
            "client_id": resultat["client_id"],
            "token": resultat["token"],
            "expires_in": ACCOUNT_TOKEN_MAX_AGE_DAYS * 24 * 3600,
        }, status=200)

    messages = {
        "unknown_email": "Aucun compte ne correspond à cette adresse email.",
        "no_pending_otp": "Aucun code en attente. Demandez un nouveau code.",
        "expired": "Ce code a expiré. Demandez un nouveau code.",
        "too_many_attempts": "Trop de tentatives. Demandez un nouveau code.",
        "incorrect": "Code incorrect.",
    }
    reponse = {
        "success": False,
        "error": resultat["error"],
        "message": messages.get(resultat["error"], "Code invalide."),
    }
    if "attempts_left" in resultat:
        reponse["attempts_left"] = resultat["attempts_left"]

    return JsonResponse(reponse, status=400)


def reservation_detail_view(request):

    if request.method != "GET":
        return JsonResponse({"success": False, "error": "method_not_allowed",
                             "message": "Utilisez GET."}, status=405)

    client_id, erreur = _client_du_token(request)
    if erreur:
        return erreur

    ref = (request.GET.get("ref") or "").strip()
    if not ref:
        return JsonResponse({"success": False, "error": "ref_required",
                             "message": "Le paramètre 'ref' est requis."}, status=400)

    country_code = request.headers.get("X-Country-Code")

    try:
        payload, motif = get_reservation_for_client(client_id, ref, country_code)
    except Exception as e:
        logger.exception("Lecture réservation %s échouée", ref)
        return JsonResponse({"success": False, "error": "server_error",
                             "message": str(e)}, status=500,
                            json_dumps_params={"ensure_ascii": False})

    if motif == "client_not_found":
        return JsonResponse({"success": False, "error": "client_not_found",
                             "message": "Ce compte n'existe plus."}, status=404)
    if motif == "not_found":
        return JsonResponse({"success": False, "error": "not_found",
                             "message": "Réservation introuvable."}, status=404,
                            json_dumps_params={"ensure_ascii": False})
    if motif == "forbidden":
        # Aucune donnee de la reservation n'est renvoyee ici.
        return JsonResponse({"success": False, "error": "forbidden",
                             "message": "Cette réservation ne vous appartient pas."},
                            status=403, json_dumps_params={"ensure_ascii": False})

    return JsonResponse({"success": True, **payload}, status=200,
                        json_dumps_params={"ensure_ascii": False})


# ---------------------------------------------------------------------------
# Changer véhicule (appelé par Odoo) : contrat fixé côté Odoo, ne pas renommer
# ---------------------------------------------------------------------------
@csrf_exempt
def verify_change_vehicule_view(request):
    ref = request.GET.get("ref")
    vehicule_id = request.GET.get("vehicule_id")
    recalcul_tarif = request.GET.get("recalcul_tarif") or "no"
    print(f"[CHANGER VEHICULE] verify ref={ref} vehicule_id={vehicule_id} recalcul={recalcul_tarif} did_by={request.GET.get('did_by')}")

    vide = {"is_available": "no", "raison": "", "old_total": 0.0, "new_total": 0.0, "ecart": 0.0, "sens": "aucun"}
    try:
        reservation = Reservation.objects.filter(name=ref).first() if ref else None
        if not reservation:
            vide["raison"] = "Réservation introuvable."
            return JsonResponse({"results": vide}, status=200, json_dumps_params={"ensure_ascii": False})
        vehicule = Vehicule.objects.select_related('modele', 'categorie').filter(id=vehicule_id).first() if vehicule_id else None
        if not vehicule:
            vide["raison"] = "Véhicule introuvable."
            vide["old_total"] = vide["new_total"] = round(float(reservation.total_reduit_euro or 0), 2)
            return JsonResponse({"results": vide}, status=200, json_dumps_params={"ensure_ascii": False})

        resultats = cv_verifier(reservation, vehicule, recalcul_tarif)
        resultats.pop("_prix", None)
        return JsonResponse({"results": resultats}, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        traceback.print_exc()
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})


@csrf_exempt
def change_vehicule_view(request):
    ref = request.GET.get("ref")
    vehicule_id = request.GET.get("vehicule_id")
    recalcul_tarif = request.GET.get("recalcul_tarif") or "no"
    did_by = request.GET.get("did_by")
    print(f"[CHANGER VEHICULE] change ref={ref} vehicule_id={vehicule_id} recalcul={recalcul_tarif} did_by={did_by}")

    if not ref or not vehicule_id:
        return JsonResponse({"success": "no", "raison": "Paramètres ref et vehicule_id obligatoires."}, status=200, json_dumps_params={"ensure_ascii": False})
    try:
        resultat = cv_appliquer(ref, vehicule_id, recalcul_tarif, did_by)
        return JsonResponse(resultat, status=200, json_dumps_params={"ensure_ascii": False})
    except Exception as e:
        traceback.print_exc()
        return JsonResponse({"error": str(e)}, status=500, json_dumps_params={"ensure_ascii": False})


@csrf_exempt
def avec_chauffeur_post(request):
    # POST avec-chauffeur-post/ : nouvelle demande « Avec chauffeur » depuis le site
    if request.method != 'POST':
        return JsonResponse({"created": False, "message": "Seules les requêtes POST sont autorisées."}, status=405)
    try:
        from django.db import IntegrityError, transaction as db_transaction
        from django.utils.html import escape as html_escape

        data = json.loads(request.body.decode('utf-8'))

        def texte(cle):
            valeur = data.get(cle)
            if valeur is None:
                return None
            valeur = str(valeur).strip()
            return valeur if valeur else None

        type_prestation = texte('type_prestation')
        aeroport_id = texte('aeroport_id')
        trajet = texte('trajet')
        date_depart = texte('date_depart')
        heure_depart = texte('heure_depart')
        date_retour = texte('date_retour')
        heure_retour = texte('heure_retour')
        nombre_passagers = texte('nombre_passagers')
        nombre_bagages = texte('nombre_bagages')
        type_vehicule = texte('type_vehicule')
        numero_vol = texte('numero_vol')
        message_client = texte('message')
        nom = texte('nom')
        prenom = texte('prenom')
        telephone = texte('telephone')
        email = texte('email')

        # Champs obligatoires
        obligatoires = {
            'type_prestation': type_prestation,
            'aeroport_id': aeroport_id,
            'date_depart': date_depart,
            'heure_depart': heure_depart,
            'date_retour': date_retour,
            'heure_retour': heure_retour,
            'nom': nom,
            'prenom': prenom,
            'telephone': telephone,
            'email': email,
        }
        manquants = [cle for cle, valeur in obligatoires.items() if valeur is None]
        if manquants:
            return JsonResponse({"created": False, "message": f"Champs obligatoires manquants : {', '.join(manquants)}"}, status=400)

        # Valeurs autorisées (identiques à Odoo)
        if type_prestation not in dict(AvecChauffeur.TYPE_PRESTATION_CHOICES):
            return JsonResponse({"created": False, "message": f"type_prestation invalide : {type_prestation}"}, status=400)
        if type_vehicule is not None and type_vehicule not in dict(AvecChauffeur.TYPE_VEHICULE_CHOICES):
            return JsonResponse({"created": False, "message": f"type_vehicule invalide : {type_vehicule}"}, status=400)

        # Aéroport : uniquement un lieu de type 'airport'
        aeroport = Lieux.objects.filter(id=aeroport_id, lieu_type='airport').first() if aeroport_id.isdigit() else None
        if aeroport is None:
            return JsonResponse({"created": False, "message": "aeroport_id invalide : le lieu doit être un aéroport."}, status=400)

        # Dates AAAA-MM-JJ
        try:
            date_depart_obj = datetime.strptime(date_depart[:10], "%Y-%m-%d").date()
            date_retour_obj = datetime.strptime(date_retour[:10], "%Y-%m-%d").date()
        except ValueError:
            return JsonResponse({"created": False, "message": "Dates invalides (format AAAA-MM-JJ)."}, status=400)

        # Heures HH:MM -> heures décimales (14:30 -> 14.5)
        try:
            hd_h, hd_m = heure_depart.split(":")[:2]
            hr_h, hr_m = heure_retour.split(":")[:2]
            hd_h, hd_m, hr_h, hr_m = int(hd_h), int(hd_m), int(hr_h), int(hr_m)
        except ValueError:
            return JsonResponse({"created": False, "message": "Heures invalides (format HH:MM)."}, status=400)
        if not (0 <= hd_h <= 23 and 0 <= hd_m <= 59 and 0 <= hr_h <= 23 and 0 <= hr_m <= 59):
            return JsonResponse({"created": False, "message": "Heures invalides (entre 00:00 et 23:59)."}, status=400)
        heure_depart_dec = hd_h + hd_m / 60
        heure_retour_dec = hr_h + hr_m / 60

        if (date_retour_obj, heure_retour_dec) < (date_depart_obj, heure_depart_dec):
            return JsonResponse({"created": False, "message": "La date de retour doit être après la date de départ."}, status=400)

        # Nombres (optionnels)
        try:
            nombre_passagers = int(nombre_passagers) if nombre_passagers is not None else None
            nombre_bagages = int(nombre_bagages) if nombre_bagages is not None else None
        except ValueError:
            return JsonResponse({"created": False, "message": "nombre_passagers et nombre_bagages doivent être des nombres entiers."}, status=400)

        # Création : référence AC-AANNNN unique, statut 'demande', dates en UTC
        maintenant = timezone.now()
        annee = maintenant.strftime("%y")
        demande = None
        for essai in range(200):
            reference = f"AC-{annee}{random.randint(1000, 9999)}"
            if AvecChauffeur.objects.filter(name=reference).exists():
                continue
            try:
                with db_transaction.atomic():
                    demande = AvecChauffeur.objects.create(
                        name=reference,
                        statut='demande',
                        type_prestation=type_prestation,
                        aeroport=aeroport,
                        trajet=trajet,
                        date_depart=date_depart_obj,
                        heure_depart=heure_depart_dec,
                        date_retour=date_retour_obj,
                        heure_retour=heure_retour_dec,
                        nombre_passagers=nombre_passagers,
                        nombre_bagages=nombre_bagages,
                        type_vehicule=type_vehicule,
                        numero_vol=numero_vol,
                        message=message_client,
                        nom=nom,
                        prenom=prenom,
                        telephone=telephone,
                        email=email,
                        create_date=maintenant,
                        write_date=maintenant,
                    )
                break
            except IntegrityError:
                if AvecChauffeur.objects.filter(name=reference).exists():
                    continue
                raise
        if demande is None:
            return JsonResponse({"created": False, "message": "Impossible de générer une référence, réessayez."}, status=500)

        # Mail à l'administration (non bloquant)
        try:
            libelle_prestation = dict(AvecChauffeur.TYPE_PRESTATION_CHOICES).get(type_prestation, type_prestation)
            libelle_vehicule = dict(AvecChauffeur.TYPE_VEHICULE_CHOICES).get(type_vehicule, "-") if type_vehicule else "-"
            date_reception = timezone.localtime(maintenant).strftime("%d/%m/%Y à %H:%M")
            depart_txt = f"{date_depart_obj.strftime('%d/%m/%Y')} à {hd_h:02d}:{hd_m:02d}"
            retour_txt = f"{date_retour_obj.strftime('%d/%m/%Y')} à {hr_h:02d}:{hr_m:02d}"

            lignes = [
                ("Référence", reference),
                ("Reçue le", date_reception),
                ("Nom", nom),
                ("Prénom", prenom),
                ("Téléphone", telephone),
                ("E-mail", email),
                ("Type de prestation", libelle_prestation),
                ("Aéroport", aeroport.name),
                ("Numéro de vol", numero_vol or "-"),
                ("Départ", depart_txt),
                ("Retour", retour_txt),
                ("Type de véhicule", libelle_vehicule),
                ("Passagers", nombre_passagers if nombre_passagers is not None else "-"),
                ("Bagages", nombre_bagages if nombre_bagages is not None else "-"),
                ("Trajet", trajet or "-"),
                ("Message du client", message_client or "-"),
            ]

            corps_texte = f"Nouvelle demande avec chauffeur ({reference})\n\n" + "\n".join(
                f"{libelle} : {valeur}" for libelle, valeur in lignes
            )

            lignes_html = "".join(
                f'<tr><td style="padding:8px 0;color:#888888;width:160px;vertical-align:top;">{html_escape(libelle)}</td>'
                f'<td style="padding:8px 0;font-weight:bold;word-break:break-word;">{html_escape(str(valeur)).replace(chr(10), "<br>")}</td></tr>'
                for libelle, valeur in lignes
            )

            html_admin = f"""
<div style="background-color:#f4f5f7;padding:30px 10px;font-family:Arial,Helvetica,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;background-color:#ffffff;border-radius:10px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.08);">
    <tr>
      <td style="background-color:#1f2a44;padding:22px 30px;">
        <div style="color:#ffffff;font-size:20px;font-weight:bold;letter-spacing:1px;">SAFAR EL AMIR</div>
        <div style="color:#f39c12;font-size:14px;margin-top:4px;">Nouvelle demande avec chauffeur</div>
      </td>
    </tr>
    <tr>
      <td style="padding:25px 30px 25px 30px;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:14px;color:#333333;">
          {lignes_html}
        </table>
      </td>
    </tr>
    <tr>
      <td style="background-color:#f4f5f7;padding:12px 30px;font-size:11px;color:#999999;text-align:center;">
        Demande envoyée depuis le formulaire « Avec chauffeur » du site safarelamir.com
      </td>
    </tr>
  </table>
</div>
"""

            send_mail(
                f"SAFAR EL AMIR - Nouvelle demande avec chauffeur : {reference}",
                corps_texte,
                settings.DEFAULT_FROM_EMAIL,
                ["contact@safarelamir.com"],
                html_message=html_admin,
                fail_silently=False,
            )
        except Exception as e_mail:
            print(f"[AVEC CHAUFFEUR MAIL ECHEC] {type(e_mail).__name__}: {e_mail}")

        return JsonResponse({"created": True, "message": "Demande enregistrée", "reference": reference, "id": demande.id}, status=201)

    except Exception as e:
        print(f"[AVEC CHAUFFEUR] erreur : {e}")
        return JsonResponse({"created": False, "message": str(e)}, status=400)


ASSISTANCE_PHOTOS_MAX = 10
ASSISTANCE_PHOTOS_TOTAL_MAX = 20 * 1024 * 1024  # 20 Mo pour toutes les photos d'une demande
ASSISTANCE_ODOO_TIMEOUT = 300  # 5 min max pour l'envoi des photos à Odoo


def _preparer_photos_assistance(fichiers):
    """Vérifie les photos reçues (nombre, type image, 20 Mo au total) et les lit en mémoire,
    car les fichiers temporaires de Django sont supprimés à la fin de la requête.
    Renvoie (liste de photos {name, mimetype, datas}, liste des erreurs)."""
    photos, erreurs = [], []
    total = 0
    for f in fichiers[:ASSISTANCE_PHOTOS_MAX]:
        nom = os.path.basename(getattr(f, 'name', '') or 'photo.jpg')
        try:
            if total + f.size > ASSISTANCE_PHOTOS_TOTAL_MAX:
                erreurs.append(f"{nom} : refusée, les photos dépassent 20 Mo au total")
                continue
            mimetype = getattr(f, 'content_type', None) or mimetypes.guess_type(nom)[0] or ''
            if not mimetype.startswith('image/'):
                erreurs.append(f"{nom} : ce n'est pas une image")
                continue
            photos.append({
                'name': nom,
                'mimetype': mimetype,
                'datas': base64.b64encode(f.read()).decode('ascii'),
            })
            total += f.size
        except Exception as e:
            erreurs.append(f"{nom} : {type(e).__name__}: {e}")
    if len(fichiers) > ASSISTANCE_PHOTOS_MAX:
        erreurs.append(f"Seules les {ASSISTANCE_PHOTOS_MAX} premières photos ont été gardées")
    return photos, erreurs


def _odoo_ajouter_photos_assistance(demande_id, photos):
    """Envoie les photos à Odoo par XML-RPC (utilisateur technique API Site) et les lie
    à la demande (champ photo_ids = table demande_assistance_photo_rel).
    Renvoie (liste des ids ir.attachment créés, liste des erreurs)."""
    import xmlrpc.client
    import time
    debut = time.monotonic()
    ajoutees, erreurs = [], []
    if not photos:
        return ajoutees, erreurs
    if not settings.ODOO_API_KEY:
        return ajoutees, ["ODOO_API_KEY absent de la configuration : photos non enregistrées"]
    try:
        url = settings.ODOO_URL.rstrip('/')

        # Transport avec timeout (sinon l'appel peut rester bloqué si Odoo ne répond pas)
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
            return ajoutees, ["Connexion à Odoo refusée (login ou clé API)"]
        objet = xmlrpc.client.ServerProxy(url + '/xmlrpc/2/object', allow_none=True, transport=TransportTimeout())
    except Exception as e:
        return ajoutees, [f"Odoo injoignable : {type(e).__name__}: {e}"]

    for photo in photos:
        nom = photo['name']
        if time.monotonic() - debut > ASSISTANCE_ODOO_TIMEOUT:
            erreurs.append(f"{nom} : non envoyée, délai de 5 min dépassé")
            continue
        try:
            att_id = objet.execute_kw(settings.ODOO_DB, uid, settings.ODOO_API_KEY, 'ir.attachment', 'create', [{
                'name': nom,
                'datas': photo['datas'],
                'res_model': 'demande.assistance',
                'res_id': demande_id,
                'mimetype': photo['mimetype'],
            }])
            ajoutees.append(att_id)
        except Exception as e:
            erreurs.append(f"{nom} : {type(e).__name__}: {e}")

    if ajoutees:
        try:
            objet.execute_kw(settings.ODOO_DB, uid, settings.ODOO_API_KEY, 'demande.assistance', 'write',
                             [[demande_id], {'photo_ids': [(4, a) for a in ajoutees]}])
        except Exception as e:
            erreurs.append(f"Photos créées mais non liées à la demande : {type(e).__name__}: {e}")
    return ajoutees, erreurs


def _odoo_ajouter_photos_assistance_thread(demande_id, reference, photos):
    """Lancé en arrière-plan : la route répond tout de suite, les photos partent ensuite (5 min max)."""
    try:
        ajoutees, erreurs = _odoo_ajouter_photos_assistance(demande_id, photos)
        print(f"[ASSISTANCE PHOTOS {reference}] {len(ajoutees)}/{len(photos)} photo(s) envoyée(s) à Odoo")
        for err in erreurs:
            print(f"[ASSISTANCE PHOTOS {reference}] {err}")
    except Exception as e:
        print(f"[ASSISTANCE PHOTOS {reference}] erreur : {type(e).__name__}: {e}")


@csrf_exempt
def demande_assistance_post(request):
    # POST demande-assistance-post/ : nouvelle demande d'assistance depuis le site / l'application
    # Photos : multipart/form-data, champ « photos » (plusieurs fichiers), envoyées à Odoo par XML-RPC en arrière-plan
    if request.method != 'POST':
        return JsonResponse({"created": False, "message": "Seules les requêtes POST sont autorisées."}, status=405)
    try:
        from django.db import IntegrityError, transaction as db_transaction
        from django.utils.html import escape as html_escape

        # JSON, ou multipart/form-data (prévu pour les photos)
        if request.content_type and request.content_type.startswith('multipart/'):
            data = request.POST
        else:
            data = json.loads(request.body.decode('utf-8'))

        def texte(cle):
            valeur = data.get(cle)
            if valeur is None:
                return None
            valeur = str(valeur).strip()
            return valeur if valeur else None

        type_assistance = texte('type_assistance')
        lien_gps = texte('lien_gps')
        symptome_id = texte('symptome_id')
        situation_id = texte('situation_id')
        description = texte('description')
        client_id = texte('client_id')
        reservation_id = texte('reservation_id')

        # Champ obligatoire
        if type_assistance is None:
            return JsonResponse({"created": False, "message": "Champs obligatoires manquants : type_assistance"}, status=400)

        # Valeurs autorisées (identiques à Odoo)
        if type_assistance not in dict(DemandeAssistance.TYPE_ASSISTANCE_CHOICES):
            return JsonResponse({"created": False, "message": f"type_assistance invalide : {type_assistance}"}, status=400)

        # Symptôme : seulement pour une panne
        symptome = None
        if type_assistance == 'panne':
            if symptome_id is not None:
                symptome = AssistanceSymptome.objects.filter(id=symptome_id, active=True).first() if symptome_id.isdigit() else None
                if symptome is None:
                    return JsonResponse({"created": False, "message": f"symptome_id invalide : {symptome_id}"}, status=400)

        # Situation : seulement pour une clé perdue
        situation = None
        if type_assistance == 'cle_perdue':
            if situation_id is not None:
                situation = AssistanceSituation.objects.filter(id=situation_id, active=True).first() if situation_id.isdigit() else None
                if situation is None:
                    return JsonResponse({"created": False, "message": f"situation_id invalide : {situation_id}"}, status=400)

        # Client (optionnel)
        client = None
        if client_id is not None:
            client = ListeClient.objects.filter(id=client_id).first() if client_id.isdigit() else None
            if client is None:
                return JsonResponse({"created": False, "message": f"client_id invalide : {client_id}"}, status=400)

        # Réservation (optionnelle)
        reservation = None
        if reservation_id is not None:
            reservation = Reservation.objects.filter(id=reservation_id).first() if reservation_id.isdigit() else None
            if reservation is None:
                return JsonResponse({"created": False, "message": f"reservation_id invalide : {reservation_id}"}, status=400)

        # Création : référence AST-NNNNN unique, statut 'recherche_agent', dates en UTC
        maintenant = timezone.now()
        demande = None
        for essai in range(200):
            reference = f"AST-{random.randint(10000, 99999)}"
            if DemandeAssistance.objects.filter(name=reference).exists():
                continue
            try:
                with db_transaction.atomic():
                    demande = DemandeAssistance.objects.create(
                        name=reference,
                        statut='recherche_agent',
                        type_assistance=type_assistance,
                        lien_gps=lien_gps,
                        symptome=symptome,
                        situation=situation,
                        description=description,
                        client=client,
                        reservation=reservation,
                        date_creation=maintenant,
                        create_date=maintenant,
                        write_date=maintenant,
                    )
                break
            except IntegrityError:
                if DemandeAssistance.objects.filter(name=reference).exists():
                    continue
                raise
        if demande is None:
            return JsonResponse({"created": False, "message": "Impossible de générer une référence, réessayez."}, status=500)

        # Photos (multipart, champ « photos », plusieurs fichiers possibles)
        # Vérification ici, envoi à Odoo par XML-RPC en arrière-plan (la route répond tout de suite)
        fichiers = request.FILES.getlist('photos') + request.FILES.getlist('photo')
        photos, photos_erreurs = _preparer_photos_assistance(fichiers)
        for err in photos_erreurs:
            print(f"[ASSISTANCE PHOTOS {reference}] {err}")
        if photos:
            import threading
            threading.Thread(
                target=_odoo_ajouter_photos_assistance_thread,
                args=(demande.id, reference, photos),
                daemon=True,
            ).start()

        # Mail à l'administration (non bloquant)
        try:
            libelle_type = dict(DemandeAssistance.TYPE_ASSISTANCE_CHOICES).get(type_assistance, type_assistance)
            date_reception = timezone.localtime(maintenant).strftime("%d/%m/%Y à %H:%M")

            lignes = [
                ("Référence", reference),
                ("Reçue le", date_reception),
                ("Type d'assistance", libelle_type),
            ]
            if symptome is not None:
                lignes.append(("Symptôme", symptome.name))
            if situation is not None:
                lignes.append(("Situation", situation.name))
            if client is not None:
                lignes.append(("Client", str(client)))
            if reservation is not None:
                lignes.append(("Réservation", reservation.name or reservation.id))
            lignes.append(("Position GPS", lien_gps or "-"))
            lignes.append(("Description", description or "-"))
            lignes.append(("Photos", f"{len(photos)} (envoi vers Odoo en cours)" if photos else "0"))

            corps_texte = f"Nouvelle demande d'assistance ({reference})\n\n" + "\n".join(
                f"{libelle} : {valeur}" for libelle, valeur in lignes
            )

            lignes_html = "".join(
                f'<tr><td style="padding:8px 0;color:#888888;width:160px;vertical-align:top;">{html_escape(libelle)}</td>'
                f'<td style="padding:8px 0;font-weight:bold;word-break:break-word;">{html_escape(str(valeur)).replace(chr(10), "<br>")}</td></tr>'
                for libelle, valeur in lignes
            )

            bouton_gps = ""
            if lien_gps and lien_gps.lower().startswith(("http://", "https://")):
                bouton_gps = f"""
    <tr>
      <td style="padding:0 30px 25px 30px;">
        <a href="{html_escape(lien_gps)}" style="display:inline-block;background-color:#f39c12;color:#ffffff;text-decoration:none;padding:10px 20px;border-radius:6px;font-size:14px;font-weight:bold;">Voir la position</a>
      </td>
    </tr>"""

            html_admin = f"""
<div style="background-color:#f4f5f7;padding:30px 10px;font-family:Arial,Helvetica,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;margin:0 auto;background-color:#ffffff;border-radius:10px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,0.08);">
    <tr>
      <td style="background-color:#1f2a44;padding:22px 30px;">
        <div style="color:#ffffff;font-size:20px;font-weight:bold;letter-spacing:1px;">SAFAR EL AMIR</div>
        <div style="color:#e74c3c;font-size:14px;margin-top:4px;">Nouvelle demande d'assistance</div>
      </td>
    </tr>
    <tr>
      <td style="padding:25px 30px 25px 30px;">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:14px;color:#333333;">
          {lignes_html}
        </table>
      </td>
    </tr>{bouton_gps}
    <tr>
      <td style="background-color:#f4f5f7;padding:12px 30px;font-size:11px;color:#999999;text-align:center;">
        Demande envoyée depuis le formulaire « Assistance » du site safarelamir.com
      </td>
    </tr>
  </table>
</div>
"""

            send_mail(
                f"SAFAR EL AMIR - Nouvelle demande d'assistance : {reference} ({libelle_type})",
                corps_texte,
                settings.DEFAULT_FROM_EMAIL,
                ["reservation@safarelamir.com", "contact@safarelamir.com"],
                html_message=html_admin,
                fail_silently=False,
            )
        except Exception as e_mail:
            print(f"[ASSISTANCE MAIL ECHEC] {type(e_mail).__name__}: {e_mail}")

        return JsonResponse({"created": True, "message": "Demande enregistrée", "reference": reference, "id": demande.id,
                             "photos_recues": len(photos), "photos_erreurs": photos_erreurs}, status=201)

    except Exception as e:
        print(f"[ASSISTANCE] erreur : {e}")
        return JsonResponse({"created": False, "message": str(e)}, status=400)


@csrf_exempt
def demande_assistance_get(request):
    # GET demande-assistance-get/?client_id= : écran « Assistance » du site / de l'application
    # - réservation en cours du client (maintenant entre date_heure_debut et date_heure_fin)
    # - types d'assistance, avec les symptômes sous « panne » et les situations sous « clé perdue »
    # Libellés en dictionnaire de langues : seulement « fr » pour l'instant (en / ar à ajouter plus tard)
    if request.method != 'GET':
        return JsonResponse({"success": False, "message": "Seules les requêtes GET sont autorisées."}, status=405)
    try:
        client_id = (request.GET.get('client_id') or '').strip()
        if client_id and not client_id.isdigit():
            return JsonResponse({"success": False, "message": f"client_id invalide : {client_id}"}, status=400)

        # Réservation en cours du client
        reservation_en_cours = None
        if client_id:
            maintenant = timezone.now()
            reservation = (
                Reservation.objects
                .select_related('modele', 'lieu_depart')
                .filter(
                    client_id=int(client_id),
                    date_heure_debut__lte=maintenant,
                    date_heure_fin__gte=maintenant,
                    status__in=['confirmee', 'confirme'],
                )
                .exclude(etat_reservation='annule')
                .order_by('-date_heure_debut')
                .first()
            )
            if reservation is not None:
                photo = None
                if reservation.modele is not None and reservation.modele.photo_link:
                    photo = reservation.modele.photo_link
                else:
                    photo = reservation.photo_link

                lieu_depart = None
                if reservation.lieu_depart is not None:
                    lieu_depart = {
                        "id": reservation.lieu_depart.id,
                        "name": {
                            "fr": reservation.lieu_depart.name,
                            "en": reservation.lieu_depart.name_en,
                            "ar": reservation.lieu_depart.name_ar,
                        },
                    }

                reservation_en_cours = {
                    "id": reservation.id,
                    "reference": reservation.name,
                    "model_name": reservation.modele.name if reservation.modele is not None else reservation.model_name,
                    "lieu_depart": lieu_depart,
                    "date_depart_char": reservation.date_depart_char,
                    "heure_depart_char": reservation.heure_depart_char,
                    "photo": photo,
                }

        # Symptômes actifs (pour une panne)
        symptomes = []
        for s in AssistanceSymptome.objects.filter(active=True).order_by('sequence', 'id'):
            symptomes.append({
                "id": s.id,
                "name": {
                    "fr": s.name,
                },
            })

        # Situations actives (pour une clé perdue)
        situations = []
        for s in AssistanceSituation.objects.filter(active=True).order_by('sequence', 'id'):
            situations.append({
                "id": s.id,
                "name": {
                    "fr": s.name,
                },
            })

        types_assistance = [
            {
                "code": "panne",
                "name": {
                    "fr": "Panne",
                },
                "symptomes": symptomes,
            },
            {
                "code": "accident",
                "name": {
                    "fr": "Accident",
                },
            },
            {
                "code": "crevaison",
                "name": {
                    "fr": "Crevaison",
                },
            },
            {
                "code": "cle_perdue",
                "name": {
                    "fr": "Clé perdue",
                },
                "situations": situations,
            },
        ]

        return JsonResponse({
            "success": True,
            "reservation_en_cours": reservation_en_cours,
            "types_assistance": types_assistance,
        }, status=200, json_dumps_params={"ensure_ascii": False})

    except Exception as e:
        print(f"[ASSISTANCE GET] erreur : {e}")
        return JsonResponse({"success": False, "message": str(e)}, status=400)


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


@csrf_exempt
def reservation_degradations_get(request):
    # GET reservation-degradations/?ref=<référence>&country_code=<DZ|...> (Authorization: Bearer <token>)
    # Écran « Ma réservation » après le retour : infos réservation + lignes de dégradation + pénalités + caution.
    # Montants en € (sauf montant_paye, converti en DA si country_code = DZ, comme ma_reservation_detail).
    if request.method != 'GET':
        return JsonResponse({"success": False, "message": "Seules les requêtes GET sont autorisées."}, status=405)
    client_id, erreur = _client_du_token(request)
    if erreur:
        return erreur
    try:
        from django.db import connection

        ref = (request.GET.get('ref') or '').strip()
        country_code = (request.GET.get('country_code') or '').strip().upper()
        if not ref:
            return JsonResponse({"success": False, "message": "Paramètre obligatoire manquant : ref"}, status=400)

        reservation = (
            Reservation.objects
            .select_related('lieu_retour', 'vehicule', 'zone', 'categorie_client')
            .filter(name=ref, client_id=client_id)
            .first()
        )
        if reservation is None:
            return JsonResponse({"success": False, "message": f"Réservation introuvable pour ce client : {ref}"}, status=404)

        def nombre(valeur):
            if valeur is None:
                return 0.0
            return round(float(valeur), 2)

        def maintenant_pour(dt):
            if dt is not None and timezone.is_aware(dt):
                return timezone.now()
            return datetime.now()

        # ---------- Statut (calculé) ----------
        debut = reservation.date_heure_debut
        fin = reservation.date_heure_fin
        maintenant = maintenant_pour(fin or debut)
        if reservation.status == 'annule' or reservation.etat_reservation == 'annule':
            statut = {"code": "annulee", "name": {"fr": "Annulée"}}
        elif fin is not None and fin < maintenant:
            statut = {"code": "terminee", "name": {"fr": "Terminée"}}
        elif debut is not None and debut <= maintenant:
            statut = {"code": "en_cours", "name": {"fr": "En cours"}}
        else:
            statut = {"code": "confirmee", "name": {"fr": "Confirmée"}}

        # ---------- Montant payé (DA si DZ) ----------
        if country_code == "DZ":
            taux = float(TauxChange.objects.filter(id=2).first().montant)
        else:
            taux = 1
        montant_paye = nombre(float(reservation.montant_paye) * taux) if reservation.montant_paye else 0.0

        lieu_retour = None
        if reservation.lieu_retour is not None:
            lieu_retour = {
                "id": reservation.lieu_retour.id,
                "name": {
                    "fr": reservation.lieu_retour.name,
                    "en": reservation.lieu_retour.name_en,
                    "ar": reservation.lieu_retour.name_ar,
                },
            }

        # ---------- Livraisons : départ et restitution (les plus récentes) ----------
        livraison_depart = Livraison.objects.filter(reservation_id=reservation.id, lv_type='livraison').order_by('-id').first()
        restitution = Livraison.objects.filter(reservation_id=reservation.id, lv_type='restitution').order_by('-id').first()

        # Colonnes Odoo pas encore dans le modèle Django Livraison : lues en SQL
        penalit_klm = None
        diff_klm = None
        penalit_carburant_euro = None
        if restitution is not None:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT penalit_klm, diff_klm, penalit_carburant_euro FROM livraison WHERE id = %s",
                        [restitution.id],
                    )
                    ligne = cursor.fetchone()
                if ligne:
                    penalit_klm, diff_klm, penalit_carburant_euro = ligne
            except Exception as e_cols:
                print(f"[RESERVATION DEGRADATIONS {ref}] colonnes livraison : {type(e_cols).__name__}: {e_cols}")

        date_constat = None
        if restitution is not None and restitution.action_date is not None:
            action_date = restitution.action_date
            if timezone.is_aware(action_date):
                action_date = timezone.localtime(action_date)
            date_constat = action_date.strftime("%d/%m/%Y %H:%M")

        # ---------- Lignes de dégradation (toutes les restitutions de la réservation) ----------
        lignes = list(
            Degradation.objects
            .select_related('bareme')
            .filter(livraison__reservation_id=reservation.id, livraison__lv_type='restitution')
            .order_by('id')
        )

        photos_par_degradation = {}  # degradation.id -> ir_attachment.id
        if lignes:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT res_id, MAX(id) FROM ir_attachment WHERE res_model = 'degradation' AND res_field = 'photo' AND res_id = ANY(%s) GROUP BY res_id",
                        [[d.id for d in lignes]],
                    )
                    photos_par_degradation = {r[0]: r[1] for r in cursor.fetchall()}
            except Exception as e_photo:
                print(f"[RESERVATION DEGRADATIONS {ref}] photos : {type(e_photo).__name__}: {e_photo}")

        degradations = []
        total_degats = 0.0
        for d in lignes:
            nom_bareme = d.bareme.name if d.bareme is not None and d.bareme.name else ""
            nom_ligne = (d.name or "").strip()
            if nom_bareme and nom_ligne:
                libelle = f"{nom_bareme} - {nom_ligne}"
            elif nom_bareme:
                libelle = nom_bareme
            else:
                libelle = nom_ligne
            montant = nombre(d.prix_eur)
            total_degats += montant
            degradations.append({
                "id": d.id,
                "libelle": libelle,
                "montant": montant,
                "couvert": montant == 0,
                "has_photo": d.id in photos_par_degradation,
                "photo_link": (
                    f"{settings.API_BASE_URL}/degradation/{d.id}/photo/{photos_par_degradation[d.id]}/"
                    if d.id in photos_par_degradation else None
                ),
            })
        total_degats = round(total_degats, 2)

        # ---------- Kilomètres (même calcul que klm_limit de ma_reservation_detail) ----------
        klm_option = None
        if reservation.vehicule is not None:
            klm_option = Options.objects.filter(
                option_code__icontains="KLM_ILLIMITED",
                categorie_id=reservation.vehicule.categorie,
                zone=reservation.zone,
            ).first()

        km_inclus = None
        if reservation.opt_klm_name:
            km_inclus = "illimitée"
        elif reservation.categorie_client is not None and reservation.categorie_client.name == "VIP":
            km_inclus = 275 * (reservation.nbr_jour_reservation or 0)
        elif klm_option is not None and klm_option.limit_Klm is not None:
            km_inclus = klm_option.limit_Klm * (reservation.nbr_jour_reservation or 0)

        prix_par_km = None
        if klm_option is not None and klm_option.penalite_Klm is not None:
            prix_par_km = nombre(klm_option.penalite_Klm)

        montant_km = nombre(penalit_klm)
        montant_retard = 0.0  # à 0 pour l'instant (demandé par Youcef)
        montant_carburant = nombre(penalit_carburant_euro)
        total_supplements = round(montant_km + montant_retard + montant_carburant, 2)

        # ---------- Protection / caution ----------
        franchise = nombre(reservation.opt_protection_caution)
        total_a_charge = nombre(restitution.degradation_limit_euro) if restitution is not None else 0.0
        caution_montant = nombre(restitution.opt_protection_caution) if restitution is not None else 0.0
        caution_retenue = total_a_charge
        caution_liberee = round(max(0.0, caution_montant - caution_retenue), 2)

        # ---------- Contestation ----------
        date_limite_contestation = None
        peut_contester = False
        if fin is not None:
            limite = fin + timedelta(days=14)
            limite_affichee = timezone.localtime(limite) if timezone.is_aware(limite) else limite
            date_limite_contestation = limite_affichee.strftime("%d/%m/%Y")
            peut_contester = (
                restitution is not None
                and len(lignes) > 0
                and maintenant_pour(limite) <= limite
            )

        return JsonResponse({
            "success": True,
            "reservation": {
                "id": reservation.id,
                "reference": reservation.name,
                "modele_name": reservation.model_name,
                "statut": statut,
                "montant_paye": montant_paye,
                "photo": reservation.photo_link,
                "date_depart_char": reservation.date_depart_char,
                "heure_depart_char": reservation.heure_depart_char,
                "date_retour_char": reservation.date_retour_char,
                "heure_retour_char": reservation.heure_retour_char,
                "lieu_retour": lieu_retour,
                "nombre_de_jours": reservation.nbr_jour_reservation,
            },
            "date_constat": date_constat,
            "degradations": degradations,
            "total_degats": total_degats,
            "protection": {
                "name": reservation.opt_protection_name,
                "franchise": franchise,
            },
            "supplements": {
                "kilometres": {
                    "montant": montant_km,
                    "km_depasses": diff_klm,
                    "km_inclus": km_inclus,
                    "prix_par_km": prix_par_km,
                },
                "retard": {
                    "montant": montant_retard,
                },
                "carburant": {
                    "montant": montant_carburant,
                    "niveau_depart": livraison_depart.etat_carburant if livraison_depart is not None else None,
                    "niveau_retour": restitution.etat_carburant if restitution is not None else None,
                },
                "total": total_supplements,
            },
            "total_a_charge": total_a_charge,
            "caution": {
                "montant": caution_montant,
                "type": reservation.type_caution,
                "retenue": caution_retenue,
                "retenue_degats": total_degats,
                "retenue_supplements": total_supplements,
                "liberee": caution_liberee,
                "date_liberation": None,
            },
            "contestation": {
                "peut_contester": peut_contester,
                "date_limite": date_limite_contestation,
            },
        }, status=200, json_dumps_params={"ensure_ascii": False}, encoder=DjangoJSONEncoder)

    except Exception as e:
        print(f"[RESERVATION DEGRADATIONS] erreur : {type(e).__name__}: {e}")
        return JsonResponse({"success": False, "message": str(e)}, status=400)


def degradation_photo_by_res(request, degradation_id, attachment_id):
    """Sert la photo d'une dégradation (champ Odoo degradation.photo = ir_attachment res_field 'photo'),
    lue dans le filestore, comme livraison_photo_by_res. Lien utilisable directement comme source d'image."""
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT store_fname, mimetype, name FROM ir_attachment "
            "WHERE id = %s AND res_model = 'degradation' AND res_field = 'photo' AND res_id = %s",
            [attachment_id, degradation_id],
        )
        ligne = cursor.fetchone()
    if not ligne or not ligne[0]:
        raise Http404("Photo introuvable pour cette dégradation")
    store_fname, mimetype, nom = ligne
    path = os.path.join(settings.ODOO_FILESTORE_DIR, *store_fname.split('/'))
    if not os.path.exists(path):
        logger.error(f"Fichier introuvable: {path}")
        raise Http404("Fichier introuvable")
    with open(path, 'rb') as f:
        raw = f.read()
    mimetype = mimetype or mimetypes.guess_type(nom or '')[0] or 'image/jpeg'
    return HttpResponse(raw, content_type=mimetype)
