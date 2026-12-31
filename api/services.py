from .models import *
from datetime import datetime
from django.db.models import Q
from django.core.exceptions import ObjectDoesNotExist
from django.utils.timezone import make_aware
from datetime import datetime, time, timedelta
from django.db import transaction
from django.core.mail import send_mail
from django.conf import settings
from django.shortcuts import get_object_or_404
from decimal import Decimal
import random
from django.db.models import F
from django.db.models import Min
from django.utils.html import strip_tags
from django.template.loader import render_to_string
import re
from django.utils.timezone import now
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from datetime import timezone as dt_timezone
from .utils import generate_account_token


def vip_reduction(country_code):
    try :
        moins_cher = []
        records = (
            Tarifs.objects.order_by("prix")
            .values("modele")
            .annotate(min_prix=Min("prix"))
            .order_by("min_prix")[:3]
        )
        vip = CategorieClient.objects.filter(name="VIP").first()
        taux = TauxChange.objects.filter(id=2).first()
        taux_change = taux.montant
        pourcentage = vip.reduction
        for record in records :
            model_id = record.get("modele")
            prix = record.get("min_prix") * taux_change if country_code == "DZ" else record.get("min_prix")
            final_prix = prix - (prix * pourcentage / 100 )
            modele = Modele.objects.filter(id=model_id).first()
            moins_cher.append({
                "currency": "DZ" if country_code == "DZ" else "EUR",
                "model_name":modele.name,
                "model_prix":final_prix,
                "marketing_text_fr":modele.marketing_text_fr,
                "nombre_de_place":modele.nombre_deplace,
                "nombre_de_bagages":modele.nombre_de_bagage,
                "boite_vitesse":modele.boite_vitesse,
                "type_carburant":modele.carburant,
                "photo_link":modele.photo_link,
                "sticker":modele.stickers
            })

        
        return moins_cher
    
    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}

def protections(ref, email, country_code):
    try:
        reservation = Reservation.objects.filter(name=ref, email=email).first()
        if not reservation:
            return {}

        nb_jour     = reservation.nbr_jour_reservation or 0
        category_id = getattr(reservation.categorie, "id", None)
        zone_id     = getattr(reservation.zone, "id", None)
        selected    = reservation.opt_protection_name or ""

        free_options = free_options_f(reservation.client.id)
        reduction = 1
        if free_options[0].get("option_eight") == True:
            reduction = 0
       
        country_upper = (country_code or "").upper()
        taux_change = 1
        if country_upper == "DZ":
            taux = TauxChange.objects.filter(id=2).first()
            taux_change = getattr(taux, "montant", 1)

        # Recherche des protections
        protections_qs = Options.objects.filter(
            (Q(option_code__icontains="BASE")   |
             Q(option_code__icontains="STANDAR")|
             Q(option_code__icontains="MAX"))
            &
            (Q(categorie__id=category_id) | Q(categorie=None))
            &
            Q(zone__id=zone_id)
        )

        # Prépare le résultat
        result = {
            "selected": selected,
            "basic":    None,
            "standard": None,
            "maximum":  None,
        }

        for prot in protections_qs:
            name_l = (prot.name or "").lower()
            prix   = (prot.prix or 0) * taux_change
            if "MAX" in prot.option_code:
                item = {
                    "protection_name":  prot.name,
                    "protection_prix":  prot.min_prix / nb_jour * reduction if prot.min_prix and prix * nb_jour < prot.min_prix else prix * reduction,
                    "protection_total": prot.min_prix * reduction if prot.min_prix and prix * nb_jour < prot.min_prix else prix * nb_jour * reduction,
                    "protection_caution": (prot.caution or 0) * taux_change,
                }
            else: 
                item = {
                    "protection_name":  prot.name,
                    "protection_prix":  prot.min_prix / nb_jour if prot.min_prix and prix * nb_jour < prot.min_prix else prix,
                    "protection_total": prot.min_prix if prot.min_prix and prix * nb_jour < prot.min_prix else prix * nb_jour,
                    "protection_caution": (prot.caution or 0) * taux_change,
                }

            if "bas" in name_l:
                result["basic"]    = item
            elif "standar" in name_l:  # couvre "standard" et éventuelle typo "standart"
                result["standard"] = item
            elif "max" in name_l:
                result["maximum"]  = item

        return result

    except Exception:
        raise

def modify_protection_request(ref, protection,country_code):
    try:   
        reservation = Reservation.objects.filter(name=ref).first()
        lieu_depart_obj = reservation.lieu_depart
        nb_jour = reservation.nbr_jour_reservation
        category = reservation.categorie.id

        taux_change = TauxChange.objects.filter(id=2).first()
        taux = taux_change.montant if country_code == "DZ" else 1
        
        if reservation :
            if protection == "BASE":
                opt_protection = Options.objects.filter(option_code__icontains="BASE", categorie_id=category, zone= lieu_depart_obj.zone).first()
                prix = opt_protection.prix
                total = prix * nb_jour

                if total >= reservation.opt_protection_total:
                    total_pay = total - reservation.opt_protection_total
                    if not reservation.opt_payment_name:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":prix * taux,
                            "new_protection_total":total * taux,
                            "to_pay":total_pay * taux
                            }
                    else:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":prix * taux,
                            "new_protection_total":total * taux,
                            }
                else : 
                    to_refund = reservation.opt_protection_total - total
                    if not reservation.opt_payment_name:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":prix * taux,
                            "new_protection_total":total * taux,
                            "to_refund":to_refund * taux
                            }
                    else:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":prix * taux,
                            "new_protection_total":total * taux,
                            }
                    
            elif protection == "STANDART":
                opt_protection = Options.objects.filter(option_code__icontains="STANDART", categorie_id=category, zone= lieu_depart_obj.zone).first()
                prix = opt_protection.prix
                total = prix * nb_jour

                if total >= reservation.opt_protection_total:
                    total_pay = total - reservation.opt_protection_total
                    if not reservation.opt_payment_name:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":prix * taux,
                            "new_protection_total":total * taux,
                            "to_pay":total_pay * taux
                            }
                    else:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":prix * taux,
                            "new_protection_total":total * taux,
                            }
                else : 
                    to_refund = reservation.opt_protection_total - total
                    if not reservation.opt_payment_name:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":prix * taux,
                            "new_protection_total":total * taux,
                            "to_refund":to_refund * taux
                            }
                    else:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":prix * taux,
                            "new_protection_total":total * taux,
                            }
                    
            elif protection == "MAX":
                opt_protection = Options.objects.filter(option_code__icontains="MAX", categorie_id=category, zone= lieu_depart_obj.zone).first()
                prix = opt_protection.prix
                total = prix * nb_jour if prix * nb_jour >= opt_protection.min_prix else opt_protection.min_prix

                free_options = free_options_f(reservation.client.id)
                reduction = 1
                if free_options[0].get("option_eight") == True:
                    reduction = 0
                if total >= reservation.opt_protection_total:
                    total_pay = total - reservation.opt_protection_total
                    if not reservation.opt_payment_name:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":float(prix) * float(taux) * float(reduction),
                            "new_protection_total":float(total) * float(taux) * float(reduction),
                            "to_pay":float(total_pay) * float(taux) * float(reduction)
                            }
                    else:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":float(prix) * float(taux) * float(reduction),
                            "new_protection_total":float(total) * float(taux) * float(reduction),
                            }
                else : 
                    to_refund = reservation.opt_protection_total - total
                    if not reservation.opt_payment_name:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":float(prix) * float(taux) * float(reduction),
                            "new_protection_total":float(total) * float(taux) * float(reduction),
                            "to_refund":float(to_refund) * float(taux) * float(reduction)
                            }
                    else:
                        return {
                            "currency":"DA" if country_code == "DZ" else "EUR",
                            "protection": opt_protection.id,
                            "new_protection_price":float(prix) * float(taux) * float(reduction),
                            "new_protection_total":float(total) * float(taux) * float(reduction),
                            }
                    
            else : 
                return {"message": "pas possible de modifier"}
        
        else : 
                return {"message": "pas possible de modifier"}

    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}

def verify_client(email, nom, prenom, birthday, permis, phone):
    try:
        def to_date(value):
            if not value:
                return None
            if hasattr(value, "year"):
                return value
            try:
                return datetime.strptime(value, "%Y-%m-%d" if '-' in value else "%d/%m/%Y").date()
            except ValueError:
                return None

        birthday_date = to_date(birthday)
        permis_date = to_date(permis)
        nom = re.sub(r'\s+', ' ', nom.strip()).upper()
        prenom = re.sub(r'\s+', ' ', prenom.strip()).upper()
        client_id=ListeClient.objects.filter(nom=nom, prenom=prenom).first()
        if client_id :
            if client_id.risque == "eleve":
                return {"message":"negatif"}
            else :
                if phone and client_id.mobile and client_id.mobile != phone:
                    client_id.mobile = phone
                    client_id.save()
                if email and client_id.email != email:
                    client_id.email = email
                    client_id.save()
                if birthday_date and client_id.date_de_naissance != birthday_date:
                    client_id.date_de_naissance = birthday_date
                    client_id.save()
                if permis_date and client_id.date_de_permis != permis_date:
                    client_id.date_de_permis = permis_date
                    client_id.save()
                
                return {"message":"positif", "client_id": client_id.id}

        else :
            client_verify=ListeClient.objects.filter(nom=prenom, prenom=nom).first()
            if client_verify:
                if client_verify.risque == "eleve":
                    return {"message":"negatif"}
                else :
                    if phone and client_verify and client_verify.mobile != phone:
                        client_verify.mobile = phone
                        client_verify.save()
                    if email and client_verify and client_verify.email != email:
                        client_verify.email = email
                        client_verify.save()
                    if birthday_date and client_verify.date_de_naissance != birthday_date:
                        client_verify.date_de_naissance = birthday_date
                        client_verify.save()
                    if permis_date and client_verify.date_de_permis != permis_date:
                        client_verify.date_de_permis = permis_date
                        client_verify.save()
                    return {"message":"positif", "client_id": client_verify.id}
            else: 
                client = create_account(email=email,
                                        nom=nom, 
                                        prenom=prenom, 
                                        birthday=birthday, 
                                        permis_date=permis, 
                                        phone=phone)
                return {"message":"positif", "client_id": client.get("client_id") if client.get("client_id") else None}

    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}

def new_models():
    try:
        result = []
        modeles = Modele.objects.filter(stickers="new")
        if not modeles :
            modeles = Modele.objects.all().order_by('-create_date')[:3]
        for modele in modeles :
            result.append({
                "model_name": modele.name,
                "marketing_text_fr": modele.marketing_text_fr,
                "nbr_places": modele.nombre_deplace,
                "nbr_bagages": modele.nombre_de_bagage,
                "boite_vitesse": modele.boite_vitesse,
                "carburant": modele.carburant,
                "photo_link": modele.photo_link,
                "sticker": modele.stickers
            })

        return result

    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}


def add_options_request(ref, klm, nd_driver, carburant, sb_a, sb_b, sb_c, country_code):
    try:
        result = {}
        reservations = Reservation.objects.filter(name=ref).first()
        if not reservations:
            return {"message" : "pas de reservation avce cet id "}

        if reservations.client :
            free_options = free_options_f(reservations.client.id)

        to_pay_total = 0
        lieu_depart_obj = reservations.lieu_depart

        taux = TauxChange.objects.filter(id=2).first()
        taux_change = taux.montant

        result["currency"]="DA" if country_code == "DZ" else "EUR"

        if klm == "yes" and not reservations.opt_klm_name:
            klM_a = Options.objects.filter(option_code="KLM_ILLIMITED", zone= lieu_depart_obj.zone).first()
            klM_b = Options.objects.filter(option_code="KLM_ILLIMITED_B", zone= lieu_depart_obj.zone).first()
            klM_c = Options.objects.filter(option_code="KLM_ILLIMITED_C", zone= lieu_depart_obj.zone).first()   
            if klM_a.categorie == reservations.categorie :
                if free_options and free_options[0].get("option_seven") == True: 
                    klM_a_price = 0
                    klm_a_last_price = 0
                    klM_a_name = klM_a.name
                    klM_a_total = 0
                    klm_a_last_total = 0
                    klm_result = {
                        "klm_name":klM_a_name,
                        "klM_price": klM_a_price,
                        "klM_last_price": klm_a_last_price,
                        "klM_total": klM_a_total,
                        "klM_last_total": klm_a_last_total,
                    }
                    result["klm"] = klm_result

                else : 
                    klM_a_price = klM_a.prix * taux_change if country_code =="DZ" else klM_a.prix
                    klM_a_name = klM_a.name
                    klM_a_total = klM_a_price * reservations.nbr_jour_reservation
                    to_pay_total += klM_a_total
                    klm_result = {
                        "klM_name":klM_a_name,
                        "klM_price": klM_a_price,
                        "klM_total": klM_a_total,
                    }
                    result["klm"] = klm_result

            elif klM_b.categorie == reservations.categorie :
                if free_options and free_options[0].get("option_seven") == True:
                    klM_b_price = 0
                    klm_b_last_price = 0
                    klM_b_name = klM_b.name
                    klM_b_total = 0
                    klm_b_last_total = 0
                    klm_result = {
                        "klM_name":klM_b_name,
                        "klM_price": klM_b_price,
                        "klM_last_price": klm_b_last_price,
                        "klM_total": klM_b_total,
                        "klM_last_total": klm_b_last_total,
                    }
                    result["klm"] = klm_result
                else :
                    klM_b_price = klM_b.prix * taux_change if country_code=="DZ" else klM_b.prix
                    klM_b_name = klM_b.name
                    klM_b_total = klM_b_price * reservations.nbr_jour_reservation
                    to_pay_total += klM_b_total
                    klm_result = {
                        "klM_name":klM_b_name,
                        "klM_price": klM_b_price,
                        "klM_total": klM_b_total,
                    }
                    result["klm"] = klm_result
            elif klM_c.categorie == reservations.categorie :
                if free_options and free_options[0].get("option_seven") == True:
                    klM_c_price = 0
                    klm_c_last_price = 0
                    klM_c_name = klM_c.name
                    klM_c_total = 0
                    klm_c_last_total = 0
                    klm_result = {
                        "klM_name":klM_c_name,
                        "klM_price": klM_c_price,
                        "klM_last_price": klm_c_last_price,
                        "klM_total": klM_c_total,
                        "klM_last_total": klm_c_last_total,
                    }
                    result["klm"] = klm_result
                else : 
                    klM_c_price = klM_c.prix * taux_change if country_code=="DZ" else klM_c.prix
                    klM_c_name = klM_c.name
                    klM_c_total = klM_c_price * reservations.nbr_jour_reservation
                    to_pay_total += klM_c_total
                    klm_result = {
                        "klM_name":klM_c_name,
                        "klM_price": klM_c_price,
                        "klM_total": klM_c_total,
                    }
                    result["klm"] = klm_result
            else :
                pass

        if nd_driver == "yes" and not reservations.opt_nd_driver_name:
            tarif_nd = Options.objects.filter(option_code="ND_DRIVER", zone= lieu_depart_obj.zone).first()
            if free_options and free_options[0].get("option_one") == True:
                nd_driver_price = 0
                nd_driver_last_price = 0
                nd_driver_name = tarif_nd.name
                nd_driver_total = 0
                nd_driver_last_total = 0
                nd_driver_result = {
                    "nd_driver_name":nd_driver_name,
                    "nd_driver_price": nd_driver_price,
                    "nd_driver_last_price": nd_driver_last_price,
                    "nd_driver_total": nd_driver_total,
                    "nd_driver_last_total": nd_driver_last_total,
                }
                result["nd_driver"] = nd_driver_result
            else :
                nd_driver_price = tarif_nd.prix * taux_change if country_code=="DZ" else tarif_nd.prix
                nd_driver_name = tarif_nd.name
                nd_driver_total = nd_driver_price * reservations.nbr_jour_reservation
                to_pay_total += nd_driver_total
                nd_driver_result = {
                    "nd_driver_name":nd_driver_name,
                    "nd_driver_price": nd_driver_price,
                    "nd_driver_total": nd_driver_total,
                }
                result["nd_driver"] = nd_driver_result

        if carburant == "yes" and not reservations.opt_plein_carburant_name:
            tarif_carburant = Options.objects.filter(option_code="P_CARBURANT", zone= lieu_depart_obj.zone).first()
            if free_options and free_options[0].get("option_two") == True:
                carburant = tarif_carburant.name
                carburant_price = 0
                carburant_last_price = 0
                carburant_total = 0 
                carburant_last_total = 0
                carburant_result = {
                    "carburant_name": carburant,
                    "carburant_price": carburant_price,
                    "carburant_last_price": carburant_last_price,
                    "carburant_total": carburant_total,
                    "carburant_last_total": carburant_last_total,
                }
                result["carburant"] = carburant_result
            else :
                carburant = tarif_carburant.name
                carburant_price = tarif_carburant.prix * taux_change if country_code=="DZ" else tarif_carburant.prix
                carburant_total = carburant_price 
                to_pay_total += carburant_total
                carburant_result = {
                    "carburant_name": carburant,
                    "carburant_price": carburant_price ,
                    "carburant_total": carburant_total,
                }
                result["carburant"] = carburant_result

        if sb_a == "yes" and not reservations.opt_siege_a_name:
            tarif_sb_a = Options.objects.filter(option_code="S_BEBE_5", zone= lieu_depart_obj.zone).first()
            if free_options and free_options[0].get("option_three") == True:
                sb_a_name = tarif_sb_a.name
                sb_a_price = 0
                sb_a_last_price = 0
                sb_a_total = 0
                sb_a_last_total = 0
                sb_a_result = {
                    "sb_a_name": sb_a_name,
                    "sb_a_price": sb_a_price,
                    "sb_a_last_price": sb_a_last_price,
                    "sb_a_total": sb_a_total,
                    "sb_a_last_total": sb_a_last_total,
                }
                result["sb_a"] = sb_a_result
            else :
                sb_a_name = tarif_sb_a.name
                sb_a_price = tarif_sb_a.prix * taux_change if country_code=="DZ" else tarif_sb_a.prix
                sb_a_total = sb_a_price * reservations.nbr_jour_reservation
                to_pay_total += sb_a_total
                sb_a_result = {
                    "sb_a_name": sb_a_name,
                    "sb_a_price": sb_a_price ,
                    "sb_a_total": sb_a_total,
                }
                result["sb_a"] = sb_a_result

        if sb_b == "yes" and not reservations.opt_siege_b_name:
            tarif_sb_b = Options.objects.filter(option_code="S_BEBE_13", zone= lieu_depart_obj.zone).first()
            if free_options and free_options[0].get("option_four") == True:
                sb_b_name = tarif_sb_b.name
                sb_b_price = 0
                sb_b_last_price = 0
                sb_b_total = 0
                sb_b_last_total = 0
                sb_b_result = {
                    "sb_b_name": sb_b_name,
                    "sb_b_price": sb_b_price ,
                    "sb_b_last_price": sb_b_last_price ,
                    "sb_b_total": sb_b_total,
                    "sb_b_last_total": sb_b_last_total ,
                }
                result["sb_b"] = sb_b_result
            else : 
                sb_b_name = tarif_sb_b.name
                sb_b_price = tarif_sb_b.prix * taux_change if country_code=="DZ" else tarif_sb_b.prix
                sb_b_total = sb_b_price * reservations.nbr_jour_reservation
                to_pay_total += sb_b_total
                sb_b_result = {
                    "sb_b_name": sb_b_name,
                    "sb_b_price": sb_b_price ,
                    "sb_b_total": sb_b_total,
                }
                result["sb_b"] = sb_b_result

        if sb_c == "yes" and not reservations.opt_siege_c_name:
            tarif_sb_c = Options.objects.filter(option_code="S_BEBE_18", zone= lieu_depart_obj.zone).first()
            if free_options and free_options[0].get("option_five") == True:
                sb_c_name = tarif_sb_c.name
                sb_c_price = 0
                sb_c_last_price = 0
                sb_c_total = 0
                sb_c_last_total = 0
                sb_c_result = {
                    "sb_c_name": sb_c_name,
                    "sb_c_price": sb_c_price ,
                    "sb_c_last_price": sb_c_last_price ,
                    "sb_c_total": sb_c_total,
                    "sb_c_last_total": sb_c_last_total,
                }
                result["sb_c"] = sb_c_result
            else : 
                sb_c_name = tarif_sb_c.name
                sb_c_price = tarif_sb_c.prix * taux_change if country_code=="DZ" else tarif_sb_c.prix
                sb_c_total = sb_c_price * reservations.nbr_jour_reservation
                to_pay_total += sb_c_total
                sb_c_result = {
                    "sb_c_name": sb_c_name,
                    "sb_c_price": sb_c_price ,
                    "sb_c_total": sb_c_total,
                }
                result["sb_c"] = sb_c_result
            
        if to_pay_total > 0 :
            result["total_price"] = to_pay_total
        else:
            result["total_price"] = 0
                
        return result
    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}

def mes_reservations(client_id,country_code):
    try:
        reservations = Reservation.objects.filter(client__id=client_id)
        if not reservations.exists():
            return {"message": "Aucune réservation trouvée pour ce client."}
        taux = TauxChange.objects.filter(id=2).first()
        taux_change = taux.montant
        result = []
        for reservation in reservations:
            can_be_modified = "yes"
            if reservation.status != "confirmee" :
                can_be_modified = "no"
            result.append({
                "currency":"DA" if country_code =="DZ" else "EUR",
                "id":reservation.id,
                "reference": reservation.name,
                "lieu_depart": reservation.lieu_depart.name,
                "lieu_depart_en": reservation.lieu_depart.name_en,
                "lieu_depart_ar": reservation.lieu_depart.name_ar,
                "lieu_retour": reservation.lieu_retour.name,
                "lieu_retour_en": reservation.lieu_retour.name_en,
                "lieu_retour_ar": reservation.lieu_retour.name_ar,
                "date_dapart": reservation.date_heure_debut,
                "date_retour": reservation.date_heure_fin,
                "duree": reservation.nbr_jour_reservation,
                "caution": int(reservation.opt_protection_caution) * int(taux_change) if country_code =="DZ" else int(reservation.opt_protection_caution),
                "total": float(reservation.total_reduit_euro) * float(taux_change) if country_code =="DZ" else float(reservation.total_reduit_euro),
                "create_date": reservation.create_date,
                "status": reservation.status,
                "model_name": reservation.model_name,
                "photo_link": reservation.photo_link,
                "marketing_text_fr": reservation.marketing_text_fr,
                "can_be_modified": "yes",
                "type_caution":reservation.type_caution,
                "date_depart_char": reservation.date_depart_char,
                "date_retour_char": reservation.date_retour_char,
                "heure_depart_char": reservation.heure_depart_char,
                "heure_retour_char": reservation.heure_retour_char,
                "reste_payer": float(reservation.reste_payer or 0) * float(taux_change) if country_code =="DZ" else reservation.reste_payer,
                "montant_payer": float(reservation.montant_paye or 0) * float(taux_change) if country_code =="DZ" else reservation.montant_paye,
            })

        result.sort(key=lambda x: x["date_dapart"], reverse=True)
        return {"reservations": result}

    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}


def cencel_request(ref,country_code):
    try:
        today = date.today()
        ma_reservation = Reservation.objects.filter(name=ref)
        if not ma_reservation.exists():
            return {"message": "Réservation non trouvée."}
                
        for record in ma_reservation:
            if record.status != 'confirmee' and record.etat_reservation != "reserve" and country_code != "ABC":
                return ValueError("Cette opération n'est possible que pour les réservations confirmées.")
            total = record.montant_paye
            date_reservation = record.date_heure_debut.date()
            periode_existe = Periode.objects.filter(
                    date_debut__lte=date_reservation,
                    date_fin__gte=date_reservation
                ).first()
            if periode_existe :
                annulation = ConditionAnnulation.objects.filter(id=1).first()
                jours_restants = (date_reservation - today).days
                if (periode_existe.saison == annulation.haute_saison and jours_restants < annulation.haute_montant) or (periode_existe.saison == annulation.basse_saison and jours_restants < annulation.basse_montant):
                    un_jour = record.prix_jour + 15
                elif (periode_existe.saison == annulation.haute_saison and jours_restants >= annulation.haute_montant) or (periode_existe.saison == annulation.basse_saison and jours_restants >= annulation.basse_montant):
                    un_jour = 15
            else:
                un_jour = record.prix_jour + 15
                
            if total and float(total) > float(un_jour) :
                rembourssement = True
                montant_rembourse = float(total) - float(un_jour) 
            else:
                rembourssement = False
                montant_rembourse = 00.0

            reference = record.name
            raisons_annulation = AnnulerRaison.objects.filter(visible='oui')
            cancellation_reasons = [
                {
                    "id": raison.id,
                    "text": {
                        "fr": raison.name,
                        "en": raison.name_en,
                        "ar": raison.name_ar
                    }
                }
                for raison in raisons_annulation
            ]
        
        taux = TauxChange.objects.filter(id=2).first()
        taux_change = taux.montant
        ma_reservation = ma_reservation.first()
        caution = ma_reservation.opt_protection_caution if ma_reservation.type_caution == "depose" else 0
        refund_amount = float(montant_rembourse) * float(taux_change) if country_code == "DZ" else float(montant_rembourse)
        refund_total = float(refund_amount) + float(caution)


        cancellation_data = {
            "reference": reference,
            "currency": "DZD" if country_code == "DZ" else "EUR",
            "cancellation_fee": float(un_jour) * float(taux_change) if country_code == "DZ" else float(un_jour),
            "refund_amount": refund_amount,
            "refund_total": refund_total,
            "is_refundable": rembourssement,
            "amount_paid": total,
            "caution": caution,

        }

        return {
            "success": True,
            "data": {
                "cancellation": cancellation_data,
                "cancellation_reasons": cancellation_reasons
            }
        }
    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}

def verify_and_calculate(ref, lieu_depart, lieu_retour, date_depart, heure_depart, date_retour, heure_retour, country_code, backoffice=None):
    try:
        print("\n" + "#" * 80)
        print(f"### DEBUT verify_and_calculate ref={ref}")
        print(f"### lieu_depart={lieu_depart} lieu_retour={lieu_retour}")
        print(f"### date_depart={date_depart} heure_depart={heure_depart}")
        print(f"### date_retour={date_retour} heure_retour={heure_retour}")
        print(f"### country_code={country_code}")
        print("#" * 80)

        result = []
        date_depart_heure = datetime.strptime(f"{date_depart} {heure_depart}", '%Y-%m-%d %H:%M')
        date_retour_heure = datetime.strptime(f"{date_retour} {heure_retour}", '%Y-%m-%d %H:%M')

        date_depart_heure += timedelta(hours=1)
        date_retour_heure += timedelta(hours=1)
        print(f"*** date_depart_heure (+1h) = {date_depart_heure}")
        print(f"*** date_retour_heure (+1h) = {date_retour_heure}")

        lieu_depart_obj = Lieux.objects.filter(id=lieu_depart).first()
        print(f"*** lieu_depart_obj = {lieu_depart_obj} | zone = {getattr(lieu_depart_obj, 'zone', None)}")

        ma_reservation = Reservation.objects.filter(name=ref)
        print(f"*** ma_reservation count = {ma_reservation.count() if ma_reservation else 0}")
        if not ma_reservation:
            print("### ERREUR: pas de reservation trouvee -> return")
            return {"message": "pas de reservation"}

        for record in ma_reservation:
            print("\n" + "-" * 80)
            print(f"--- Traitement record id={getattr(record, 'id', None)} zone={record.zone}")

            if lieu_depart_obj.zone != record.zone:
                print(f"### ERREUR: zone differente (lieu_depart_obj.zone={lieu_depart_obj.zone} != record.zone={record.zone}) -> return")
                return {"message": "pas possible de changer la zone de depart"}

            print(f"*** record.create_date = {record.create_date}")
            if record.create_date < datetime(2025, 11, 2, 0, 0):
                print("### create_date < 2025-11-02 -> is_available=no, can_be_midified=no -> return")
                result.append({'is_available': "no", 'can_be_midified': "no"})
                return result

            if not record.vehicule:
                print("### ERREUR: record.vehicule est null -> return 400")
                return {"error": "Aucun véhicule n'est associé à cette réservation."}

            if record.client and record.client.risque == "eleve":
                print("### ERREUR: client a risque eleve -> return 400")
                return {"error": "Modification impossible : le client présente un risque élevé."}

            get_vehicule_id = record.vehicule.numero
            print(f"*** get_vehicule_id = {get_vehicule_id}")
            vehicule = Vehicule.objects.filter(numero=get_vehicule_id, active_test=True).first()
            print(f"*** vehicule trouve = {vehicule}")
            if not vehicule:
                print("### ERREUR: pas de vehicule actif -> return")
                return {"message": "pas de vehicule"}

            client_id = record.client.id
            print(f"*** client_id = {client_id}")
            lieu_retour_obj = Lieux.objects.get(id=int(lieu_retour))

            # Dates saisies = heure locale (Africa/Algiers) ; la base stocke en UTC sans fuseau
            def as_utc(dt):
                return timezone.make_aware(dt, dt_timezone.utc) if timezone.is_naive(dt) else dt.astimezone(dt_timezone.utc)

            nouveau_debut_utc = timezone.make_aware(
                datetime.strptime(f"{date_depart} {heure_depart}", '%Y-%m-%d %H:%M')).astimezone(dt_timezone.utc)
            nouvelle_fin_utc = timezone.make_aware(
                datetime.strptime(f"{date_retour} {heure_retour}", '%Y-%m-%d %H:%M')).astimezone(dt_timezone.utc)
            location_commencee = as_utc(record.date_heure_debut) <= timezone.now()
            print(f"*** nouveau_debut_utc = {nouveau_debut_utc} | nouvelle_fin_utc = {nouvelle_fin_utc} | location_commencee = {location_commencee}")

            # ── Disponibilité : réservations + buffers + BlockCar ─────────────
            # Buffer après le retour (même règle que la recherche de véhicules)
            zone_depart = lieu_depart_obj.zone
            zone_retour = lieu_retour_obj.zone
            if zone_depart and zone_retour and zone_depart.id != zone_retour.id:
                buffer_retour_hours = 24
            elif zone_depart and zone_depart.id in [1, 2, 16]:
                buffer_retour_hours = 1
            elif lieu_depart_obj.id == 4 and lieu_retour_obj.id == 4:
                buffer_retour_hours = 1
            else:
                buffer_retour_hours = 5

            # Si la location a commencé, le départ ne change pas : pas de buffer avant le départ
            buffer_depart_defaut = timedelta(hours=0) if location_commencee else timedelta(hours=1)
            debut_avec_buffer = nouveau_debut_utc - buffer_depart_defaut
            fin_avec_buffer = nouvelle_fin_utc + timedelta(hours=buffer_retour_hours)
            print(f"*** buffer_retour_hours = {buffer_retour_hours} | debut_avec_buffer = {debut_avec_buffer} | fin_avec_buffer = {fin_avec_buffer}")

            is_available = True

            conflits = Reservation.objects.filter(
                vehicule=vehicule,
                status="confirmee",
                date_heure_debut__lt=fin_avec_buffer,
                date_heure_fin__gt=debut_avec_buffer,
            ).exclude(name=ref)
            if conflits.exists():
                print(f"### CONFLIT detecte avec reservation(s) {list(conflits.values_list('name', flat=True))}")
                for c in conflits:
                    print(f"###   conflit name={c.name} id={c.id} status={c.status} debut={c.date_heure_debut} fin={c.date_heure_fin}")
                is_available = False

            # Buffer après la réservation précédente du véhicule (seulement si le départ peut changer)
            if is_available and not location_commencee:
                derniere_res = Reservation.objects.filter(
                    vehicule=vehicule,
                    status="confirmee",
                    date_heure_fin__lt=nouveau_debut_utc,
                ).exclude(name=ref).order_by('-date_heure_fin').first()

                if derniere_res:
                    try:
                        ld_res = derniere_res.lieu_depart
                        lr_res = derniere_res.lieu_retour
                        zone_depart_res = ld_res.zone if ld_res else None
                        zone_retour_res = lr_res.zone if lr_res else None
                        meme_lieu = lr_res is not None and lr_res.id == lieu_depart_obj.id

                        if zone_depart_res and zone_retour_res and zone_depart_res.id != zone_retour_res.id:
                            buffer_depart_hours = 24
                        elif zone_depart_res and zone_depart_res.id in [1, 2, 16]:
                            buffer_depart_hours = 1
                        elif (ld_res and ld_res.id == 4) or (lr_res and lr_res.id == 4):
                            if zone_depart and zone_depart.id == 3 and not meme_lieu:
                                buffer_depart_hours = 5
                            else:
                                buffer_depart_hours = 1
                        else:
                            buffer_depart_hours = 5
                    except Exception:
                        buffer_depart_hours = 5

                    if as_utc(derniere_res.date_heure_fin) + timedelta(hours=buffer_depart_hours) > nouveau_debut_utc:
                        print(f"### BUFFER non respecte apres reservation {derniere_res.name} "
                              f"(fin={derniere_res.date_heure_fin} buffer={buffer_depart_hours}h)")
                        is_available = False

            if is_available:
                blockage = BlockCar.objects.filter(
                    vehicule=vehicule,
                    date_from__lte=datetime.strptime(date_retour, "%Y-%m-%d").date(),
                    date_to__gte=datetime.strptime(date_depart, "%Y-%m-%d").date(),
                )
                if blockage.exists():
                    print("### VEHICULE BLOQUE (BlockCar) sur les nouvelles dates")
                    for bl in blockage:
                        print(f"###   BlockCar id={bl.id} date_from={bl.date_from} date_to={bl.date_to}")
                    is_available = False

            # Vendredi : pas de depart entre 12:00 et 14:00, pas de retour entre 13:00 et 14:00
            # (non applique si la modification vient du backoffice)
            print(f"*** backoffice = {backoffice}")
            if is_available and backoffice != "yes":
                depart_local = datetime.strptime(f"{date_depart} {heure_depart}", '%Y-%m-%d %H:%M')
                retour_local = datetime.strptime(f"{date_retour} {heure_retour}", '%Y-%m-%d %H:%M')
                if not location_commencee and depart_local.weekday() == 4 and time(12, 0) <= depart_local.time() < time(14, 0):
                    print("### DEPART un vendredi entre 12:00 et 14:00 -> non disponible")
                    is_available = False
                if retour_local.weekday() == 4 and time(13, 0) <= retour_local.time() < time(14, 0):
                    print("### RETOUR un vendredi entre 13:00 et 14:00 -> non disponible")
                    is_available = False

            print(f"*** is_available (apres check conflits) = {is_available}")
            if not is_available:
                print("### Vehicule non disponible -> return")
                result.append({'is_available': "no", 'can_be_midified': "no"})
                return result

            get_total = record.total_reduit_euro
            get_status = record.status
            print(f"*** get_total = {get_total} | get_status = {get_status}")

            if get_status != "confirmee":
                print(f"### ERREUR: status != confirmee (status={get_status}) -> return")
                result.append({'is_available': "no", 'can_be_midified': "no"})
                return result

            date_depart_obj = datetime.strptime(date_depart, "%Y-%m-%d").date()
            date_retour_obj = datetime.strptime(date_retour, "%Y-%m-%d").date()
            total_days = (date_retour_obj - date_depart_obj).days
            print(f"*** date_depart_obj={date_depart_obj} date_retour_obj={date_retour_obj}")
            print(f"*** total_days = {total_days}")

            # ── Tarif de la réservation initiale (pas de recalcul des tarifs/promotions) ──
            prix_jour = float(record.prix_jour or 0)
            valeur_reduction = record.valeur_reduction or 0
            feuil_red = float(record.feuil_red or 0)
            print(f"*** prix_jour (reservation) = {prix_jour} | valeur_reduction = {valeur_reduction} | feuil_red = {feuil_red}")

            # ── Frais fixes ──────────────────────────────────────────────────
            # Frais de dossier : repris de la réservation
            total_fixe = Decimal(record.frais_de_dossier or 0)
            print(f"*** total_fixe (frais_de_dossier reservation) = {total_fixe}")

            lieu_depart_int = int(lieu_depart)
            lieu_retour_int = int(lieu_retour)
            print(f"*** lieu_depart_int={lieu_depart_int} lieu_retour_int={lieu_retour_int}")

            livraison_new = 0
            frais_livraison = FraisLivraison.objects.filter(depart_id=lieu_depart_obj, retour_id=lieu_retour_obj)
            print(f"*** frais_livraison list = {frais_livraison}")
            print(f"*** frais_livraison direct count = {frais_livraison.count() if frais_livraison else 0}")
            if frais_livraison:
                for frais in frais_livraison:
                    total_fixe += Decimal(frais.montant)
                    livraison_new += float(frais.montant or 0)
                    print(f"*** total_fixe (apres frais_livraison direct montant={frais.montant}) = {total_fixe}")
            else:
                print("*** Pas de frais_livraison direct -> recherche de chemin via escales")
                # cas indirect : on cherche un chemin via escales
                trajets = list(FraisLivraison.objects.all().values('depart_id', 'retour_id', 'montant'))
                chemins_possibles = [(lieu_depart_int, 0, set())]  # (position, total, lieux_visités)

                meilleur_cout = None

                while chemins_possibles:
                    pos, cout, visites = chemins_possibles.pop()
                    visites = visites | {pos}

                    for t in trajets:
                        if t['depart_id'] == pos and t['retour_id'] not in visites:
                            nouveau_cout = cout + (t['montant'] or 0)
                            if t['retour_id'] == lieu_retour_int:
                                if meilleur_cout is None or nouveau_cout < meilleur_cout:
                                    meilleur_cout = nouveau_cout
                                    print(f"*** meilleur_cout mis a jour = {meilleur_cout}")
                            else:
                                chemins_possibles.append((t['retour_id'], nouveau_cout, visites))

                print(f"*** meilleur_cout FINAL (chemin indirect) = {meilleur_cout}")
                meilleur_cout = meilleur_cout or 0
                total_fixe += Decimal(meilleur_cout)
                livraison_new += float(meilleur_cout)
                print(f"*** total_fixe (apres frais_livraison indirect meilleur_cout={meilleur_cout}) = {total_fixe}")

            supplements_one = Supplement.objects.filter(
                Q(heure_debut__lte=heure_depart, heure_fin__gte=heure_depart)
            ).first()
            print(f"*** supplements_one = {supplements_one}")

            total_fixe += Decimal(supplements_one.montant) if supplements_one else 0
            print(f"*** total_fixe (apres supplements_one) = {total_fixe}")

            supplements_two = Supplement.objects.filter(
                Q(heure_debut__lte=heure_retour, heure_fin__gte=heure_retour)
            ).first()
            print(f"*** supplements_two = {supplements_two}")
            total_fixe += Decimal(supplements_two.montant) if supplements_two else 0
            print(f"*** total_fixe (apres supplements_two) = {total_fixe}")

            supp_new = float(supplements_one.montant if supplements_one else 0) + float(supplements_two.montant if supplements_two else 0)
            print(f"*** supp_new (supp_one + supp_two) = {supp_new} | livraison_new = {livraison_new}")

            # Retour tardif : prix_jour de la réservation × valeur %
            supplements_valeur = Supplement.objects.filter(valeur__gt=0)
            print(f"*** supplements_valeur count = {supplements_valeur.count()}")
            total_primary = float(total_fixe)
            print(f"*** total_primary (init) = {total_primary}")
            for supplement in supplements_valeur:
                start_hour = float(heure_depart[:2]) + float(heure_depart[3:]) / 60
                end_hour = float(heure_retour[:2]) + float(heure_retour[3:]) / 60
                duration = end_hour - start_hour
                print(f"*** supplement id={getattr(supplement,'id',None)} start_hour={start_hour} end_hour={end_hour} duration={duration} reatrd={supplement.reatrd}")
                if duration > supplement.reatrd:
                    total_primary += (prix_jour * supplement.valeur) / 100
                    print(f"*** total_primary mis a jour (duration > reatrd) = {total_primary}")

            # ── Options de la réservation (recalculées, gratuites = 0) ─────────
            free_options = free_options_f(client_id)
            if free_options:
                free_options = free_options[0]
            else:
                free_options = {}
            print(f"*** free_options = {free_options}")

            def prix_option(option):
                prix = float(option.prix or 0)
                return prix * total_days if option.type_tarif == "jour" else prix

            options_total = 0

            # Paiement anticipé : montant fixe
            if record.opt_payment_id:
                if not free_options.get("option_six"):
                    options_total += float(record.opt_payment.prix or 0)
                print(f"*** options_total (apres opt_payment) = {options_total}")

            if record.opt_klm:
                if not (free_options.get("option_seven") and "KLM" in record.opt_klm.option_code):
                    options_total += prix_option(record.opt_klm)
                print(f"*** options_total (apres opt_klm) = {options_total}")

            # Protection : même règle que la création
            if record.opt_protection:
                code_protection = record.opt_protection.option_code or ""
                if "MAX" in code_protection:
                    est_vip = bool(record.client.categorie_client and "VIP" in (record.client.categorie_client.name or ""))
                    if free_options.get("option_eight") or est_vip:
                        protection_price = 0
                    else:
                        protection = record.opt_protection
                        protection_price = prix_option(protection)
                        if code_protection == "MAX_P_1" and protection.min_prix is not None and protection.min_prix >= float(protection.prix or 0) * total_days:
                            protection_price = float(protection.min_prix)
                        if protection_price < 30:
                            protection_price = 30
                else:
                    protection_price = prix_option(record.opt_protection)
                options_total += protection_price
                print(f"*** options_total (apres opt_protection {code_protection}={protection_price}) = {options_total}")

            if record.opt_nd_driver:
                if not (free_options.get("option_one") and "DRIVER" in record.opt_nd_driver.option_code):
                    options_total += prix_option(record.opt_nd_driver)
                print(f"*** options_total (apres opt_nd_driver) = {options_total}")
            if record.opt_plein_carburant:
                if not (free_options.get("option_two") and "CARBURANT" in record.opt_plein_carburant.option_code):
                    options_total += prix_option(record.opt_plein_carburant)
                print(f"*** options_total (apres opt_plein_carburant) = {options_total}")
            if record.opt_siege_a:
                if not (free_options.get("option_three") and "S_BEBE_5" in record.opt_siege_a.option_code):
                    options_total += prix_option(record.opt_siege_a)
                print(f"*** options_total (apres opt_siege_a) = {options_total}")
            if record.opt_siege_b:
                if not (free_options.get("option_four") and "S_BEBE_13" in record.opt_siege_b.option_code):
                    options_total += prix_option(record.opt_siege_b)
                print(f"*** options_total (apres opt_siege_b) = {options_total}")
            if record.opt_siege_c:
                if not (free_options.get("option_five") and "S_BEBE_18" in record.opt_siege_c.option_code):
                    options_total += prix_option(record.opt_siege_c)
                print(f"*** options_total (apres opt_siege_c) = {options_total}")

            print(f"*** options_total FINAL = {options_total}")

            # ── Location : prix_jour × nouveaux jours − réduction % + parrainage ──
            cout_location = prix_jour * total_days
            if valeur_reduction > 0:
                cout_location = cout_location * (100 - valeur_reduction) / 100
            cout_location += feuil_red  # feuil_red est stocké en négatif
            solde_utilise = float(record.solde_utilise or 0)
            if solde_utilise > 0:
                cout_location -= solde_utilise
            print(f"*** solde_utilise = {solde_utilise} | cout_location = {cout_location}")

            total_new = float(total_primary) + float(cout_location) + float(options_total)
            print(f"*** total_new = {total_new}")

            # ── Taux de change ────────────────────────────────────────────────
            taux = TauxChange.objects.filter(id=2).first()
            taux_change = float(taux.montant)
            print(f"*** taux_change = {taux_change}")

            old_total = float(get_total) * taux_change if country_code == "DZ" else float(get_total)
            new_total = float(total_new) * taux_change if country_code == "DZ" else float(total_new)
            print(f"*** old_total = {old_total} | new_total = {new_total}")

            # ── KLM limits ───────────────────────────────────────────────────
            if record.opt_klm_name:
                current_klm_limit = 0
                new_klm_limit = 0
                print("*** [KLM] opt_klm_name present -> limits = 0")
            elif record.categorie_client and record.categorie_client.name == "VIP":
                current_klm_limit = record.nbr_jour_reservation * 275
                new_klm_limit = total_days * 275
                print(f"*** [KLM] client VIP -> current={current_klm_limit} new={new_klm_limit}")
            else:
                current_klm_limit = record.nbr_jour_reservation * 250
                new_klm_limit = total_days * 250
                print(f"*** [KLM] client standard -> current={current_klm_limit} new={new_klm_limit}")

            # ── Credit ───────────────────────────────────────────────────────

            remaining_date = (record.date_heure_debut.date() - date.today()).days
            remaining_date_retour = (record.date_heure_fin.date() - date_retour_heure.date()).days
            print(f"*** remaining_date = {remaining_date}")
            refund = "no"
            refund_amount = 0.0

            credit = "no"
            credit_amount = 0.0

            if remaining_date <= 0 and record.zone != lieu_retour_obj.zone and record.lieu_retour != lieu_retour_obj:
                return {"message": "pas possible de changer la zone de retour"}

            if float(get_total) > float(total_new) and remaining_date_retour >= 4 and remaining_date <= 0:
                credit = "yes"
                credit_amount = (float(get_total) - float(total_new)) / 2.0
                print(f"*** [credit] credit=yes credit_amount={credit_amount}")

            montant_paye = float(record.montant_paye or 0)
            if remaining_date > 0 or (float(new_total) - montant_paye) < 1:
                payment_required = "no"
                
            else:
                payment_required = "yes"
            print(f"*** payment_required = {payment_required}")

            # ── Retour anticipé : nouveau retour avant le retour actuel ──────
            retour_anticipe = nouvelle_fin_utc < as_utc(record.date_heure_fin)
            print(f"*** [RETOUR AVANCE] retour_anticipe = {retour_anticipe}")

            if retour_anticipe:
                # Pas de recalcul du prix : seulement suppléments d'heure + livraison non payés
                diff_supp = supp_new - float(record.supplements or 0)
                supp_two_montant = float(supplements_two.montant) if supplements_two else 0
                print(f"*** [RETOUR AVANCE] supp_two_montant = {supp_two_montant}")
                # Supplément compté seulement si la diff est positive ET le retour tombe dans une tranche supplément (supp_two > 0)
                if diff_supp < 0 or supp_two_montant <= 0:
                    diff_supp = 0
                diff_livraison = livraison_new - float(record.frais_de_livraison or 0)
                if diff_livraison < 0:
                    diff_livraison = 0
                diff_retour = diff_supp + diff_livraison
                print(f"*** [RETOUR AVANCE] supp_new={supp_new} record.supplements={record.supplements} diff_supp={diff_supp}")
                print(f"*** [RETOUR AVANCE] livraison_new={livraison_new} record.frais_de_livraison={record.frais_de_livraison} diff_livraison={diff_livraison}")
                print(f"*** [RETOUR AVANCE] diff_retour (euro) = {diff_retour}")

                refund = "no"
                refund_amount = 0.0

                if credit == "yes":
                    # La diff est soustraite du crédit, pas affichée à payer
                    credit_amount = credit_amount - diff_retour
                    print(f"*** [RETOUR AVANCE] credit_amount apres soustraction = {credit_amount}")
                    if credit_amount <= 0:
                        # Le crédit ne couvre pas tout : le reste est à payer
                        diff_retour = -credit_amount
                        credit_amount = 0.0
                        credit = "no"
                        print(f"*** [RETOUR AVANCE] credit epuise -> reste a payer (euro) = {diff_retour}")
                    else:
                        diff_retour = 0

                diff_retour_aff = diff_retour * taux_change if country_code == "DZ" else diff_retour
                new_total = old_total + diff_retour_aff
                print(f"*** [RETOUR AVANCE] new_total = {new_total}")

                if remaining_date > 0 or (float(new_total) - montant_paye) < 1:
                    payment_required = "no"
                else:
                    payment_required = "yes"
                print(f"*** [RETOUR AVANCE] payment_required = {payment_required}")

            if not retour_anticipe and new_total < old_total:
                print(f"*** new_total ({new_total}) < old_total ({old_total})")
                if not record.opt_payment_name and new_total < montant_paye and remaining_date > 14 and record.nbr_jour_reservation > 3:
                    
                    refund_amount = (montant_paye - float(new_total))
                    therty_percent = montant_paye * 0.3
                    refund_amount = therty_percent if refund_amount > therty_percent else refund_amount
                    new_total = old_total - refund_amount
                    refund = "yes"
                    print(f"*** [refund] refund=yes refund_amount={refund_amount} new_total={new_total}")                    

                elif remaining_date < 14:
                    new_total = old_total
                    print(f"*** [pas de refund] new_total force a old_total = {new_total}")

            if credit == "no":
                frais = float(new_total) - float(old_total)
            else:
                frais = credit_amount * (-2) 
            print(f"*** frais = {frais}")

            print("*** RESULTAT ligne construite pour ce record:")
            print(f"    is_available=yes, payment_required={payment_required}, refund={refund}, "
                  f"refund_amount={refund_amount}, old_total={old_total}, new_total={new_total}, "
                  f"frais={frais}, credit={credit}, credit_amount={credit_amount}")

            remaining_to_pay = round(new_total - montant_paye, 2) if country_code != "DZ" else round(Decimal(new_total) - (Decimal(montant_paye) * Decimal(taux_change)), 2)

            result.append({
                'is_available': "yes",
                "payment_required": payment_required,
                "refund": refund,
                "refund_amount": refund_amount,
                "current_total_days": record.nbr_jour_reservation,
                "current_klm_limit": current_klm_limit,
                'new_total_days': total_days,
                "new_klm_limit": new_klm_limit,
                'diff_days': total_days - record.nbr_jour_reservation,
                "diff_klm_limit": new_klm_limit - current_klm_limit,
                'old_total': old_total,
                'new_total': new_total,
                'frais': frais,
                'amount_paid': round(montant_paye, 2) if country_code != "DZ" else Decimal(round(montant_paye, 2)) * Decimal(taux_change),
                'remaining_to_pay': remaining_to_pay,
                "credit": credit,
                "credit_amount": credit_amount
            })

        print("\n" + "#" * 80)
        print(f"### FIN verify_and_calculate -> result = {result}")
        print("#" * 80 + "\n")
        return result

    except Exception as e:
        import traceback
        print("\n" + "!" * 80)
        print(f"!!! EXCEPTION dans verify_and_calculate: {str(e)}")
        print(traceback.format_exc())
        print("!" * 80 + "\n")
        return {"message": f"Erreur: {str(e)}", "trace": traceback.format_exc()}

def option_ma_reservation(ref, email, country_code):

    try:
        reservation = Reservation.objects.filter(name=ref, email=email).first()
        if not reservation:
            return {}

        nb_jour     = reservation.nbr_jour_reservation or 0
        category_id = getattr(reservation.categorie, "id", None)
        zone_id     = getattr(reservation.zone, "id", None)

        options_qs = Options.objects.filter(
            (Q(option_code__icontains="KLM_ILLIMITED") |
             Q(option_code__icontains="P_ANTICIPE")    |
             Q(option_code__icontains="P_CARBURANT")  |
             Q(option_code__icontains="S_BEBE_5")     |
             Q(option_code__icontains="S_BEBE_13")    |
             Q(option_code__icontains="S_BEBE_18")    |
             Q(option_code__icontains="ND_DRIVER"))
            &
            (Q(categorie__id=category_id) | Q(categorie=None))
            &
            Q(zone__id=zone_id)
        )

        # Normalise le country code
        country_upper = (country_code or "").upper()
        taux_change = 1
        if country_upper == "DZ":
            taux = TauxChange.objects.filter(id=2).first()
            taux_change = getattr(taux, "montant", 1)

        slug_map = {
            "PAIEMENT":       "paiement_prise",
            "P_CARBURANT":    "opt_plein_carburant",
            "ND_DRIVER":      "second_driver",
            "S_BEBE_5":       "opt_siege_a",
            "S_BEBE_13":      "opt_siege_b",
            "S_BEBE_18":      "opt_siege_c",
            "KLM_ILLIMITED":  "opt_klm",
        }

        free_options = free_options_f(reservation.client.id)
        result = {}
        for opt in options_qs:
            code      = (opt.option_code or "").upper()
            tarif     = (opt.type_tarif   or "").lower()
            prix_base = opt.prix or 0

            # Trouve le slug correspondant
            slug = next((s for key, s in slug_map.items() if key in code), None)
            if not slug:
                continue

            prix_unitaire = prix_base * taux_change
            total = prix_unitaire * nb_jour if tarif == "jour" else prix_unitaire

            reduction = 1
            if "KLM_ILLIMITED" in code and free_options[0].get("option_seven") == True:
                reduction = 0
            elif "ND_DRIVER" in code and free_options[0].get("option_one") == True:
                reduction = 0
            elif "P_CARBURANT" in code and free_options[0].get("option_two") == True:
                reduction = 0
            elif "S_BEBE_5" in code and free_options[0].get("option_three") == True:
                reduction = 0
            elif "S_BEBE_13" in code and free_options[0].get("option_four") == True:
                reduction = 0
            elif "S_BEBE_18" in code and free_options[0].get("option_five") == True:
                reduction = 0

            entry = {
                "option_name":  opt.name or "",
                "option_prix":  prix_unitaire * reduction,
                "option_total": total * reduction,
            }

            if "KLM_ILLIMITED" in code:
                limit_base    = getattr(opt, "limit_Klm", 0)
                penalite_base = getattr(opt, "penalite_Klm", 0)
                entry.update({
                    "klm_limit":    limit_base * (nb_jour if tarif == "jour" else 1),
                    "penalite_klm": penalite_base * (float(taux_change) if country_upper == "DZ" else 1),
                })

            result[slug] = entry

        return result

    except Exception as e:
        raise
    
def ma_reservation_detail(ref, email, country_code):
    try:
        ma_reservation =Reservation.objects.filter(name=ref).first()

        if not ma_reservation :
            return {"error": "reservation non trouvé"}
        result =[]

        klm_limit = None

        if ma_reservation and not ma_reservation.opt_klm_name:
            klm_option = Options.objects.filter(option_code__icontains="KLM_ILLIMITED", categorie_id=ma_reservation.vehicule.categorie, zone= ma_reservation.zone).first()

            klm_limit = klm_option.limit_Klm * ma_reservation.nbr_jour_reservation if ma_reservation.categorie_client.name != "VIP" else 275 * ma_reservation.nbr_jour_reservation
        else:
            klm_limit = "illimitée"
        date = ma_reservation.date_heure_debut.date()
        today = datetime.today().date()
        
        can_cancel = "yes" 
        can_midify = "yes" if (date - today).days > 2 else "no"
        retour = ma_reservation.date_heure_fin.date()
        can_modify_return = "yes" if (retour - today).days >= 1 else "no"
        address = ma_reservation.lieu_depart.address
        frais_livraison = ma_reservation.frais_de_dossier
        lieu_rdv = ma_reservation.lieu_depart.rendez_vous 

        if ma_reservation.create_date < datetime(2025, 11, 2, 0, 0): 
            can_cancel = "no"
            can_midify = "no"
            can_modify_return = "no"
        elif ma_reservation.date_heure_debut.date() < date.today():
            can_cancel = "no"
            can_modify_return = "no"
        
        modify_status = []
        
        add_options = False
        add_protection = False
        pickup_place = False
        pickup_date = False
        return_place = False
        return_date = False
        count_button = False
        cancel_button = False
        hors_zone = False

        now = datetime.now()
        if ma_reservation.date_heure_debut > now + timedelta(hours=49):
            add_options = True
            add_protection = True
            pickup_date = True
            return_place = True
            return_date = True
            count_button = True
            cancel_button = True
            hors_zone = True
        elif ma_reservation.date_heure_debut <= now + timedelta(hours=49) and  ma_reservation.date_heure_fin > now + timedelta(hours=13):
            return_place = True
            return_date = True
            count_button = True
        else:
            add_options = False
            add_protection = False
            pickup_place = False
            pickup_date = False
            return_place = False
            return_date = False
            count_button = False
            cancel_button = False
            hors_zone = False
        
        modify_status.append({
            "add_options": add_options,
            "add_protection": add_protection,
            "pickup_place": pickup_place,
            "pickup_date": pickup_date,
            "return_place": return_place,
            "return_date": return_date,
            "count_button": count_button,
            "cancel_button": cancel_button,
            "hors_zone": hors_zone
        })

        # Couleur + matricule : communiqués seulement si le départ est dans moins de 12h (ou déjà passé)
        if timezone.is_aware(ma_reservation.date_heure_debut):
            maintenant_vehicule = timezone.now()
        else:
            maintenant_vehicule = datetime.now()
        couleur = False
        matricule = False
        if ma_reservation.date_heure_debut < maintenant_vehicule + timedelta(hours=12):
            if ma_reservation.vehicule is not None:
                couleur = ma_reservation.vehicule.couleur or False
                matricule = ma_reservation.vehicule.matricule or False
            else:
                matricule = ma_reservation.matricule or False

        # Dégradation : existe-t-il une ligne « degradation » sur une restitution de cette réservation ?
        # (pas de modèle Django pour degradation : requête SQL, colonne livraison = FK livraison.id)
        has_degradation = False
        try:
            from django.db import connection
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT EXISTS (SELECT 1 FROM degradation d JOIN livraison l ON l.id = d.livraison "
                    "WHERE l.reservation = %s AND l.lv_type = 'restitution')",
                    [ma_reservation.id],
                )
                has_degradation = bool(cursor.fetchone()[0])
        except Exception as e_degradation:
            print(f"[MA RESERVATION DEGRADATION] {type(e_degradation).__name__}: {e_degradation}")

        free_options = free_options_f(ma_reservation.client.id if ma_reservation.client else None)

        # ══════════════ RECAP (mêmes attributs que search_result_vehicule) ══════════════
        if country_code == "DZ":
            taux_recap = float(TauxChange.objects.filter(id=2).first().montant)
        else:
            taux_recap = 1

        # Catégorie actuelle du client (champ client de la réservation)
        if ma_reservation.client and ma_reservation.client.categorie_client:
            recap_categorie_client = {
                "id": ma_reservation.client.categorie_client.id,
                "name": ma_reservation.client.categorie_client.name,
            }
        else:
            recap_categorie_client = None

        # Bail de location : champ total_afficher de la réservation
        recap_bail_de_location = round(float(ma_reservation.total_afficher or 0) * taux_recap, 2)

        # Type de paiement : si opt_payment_name est vide -> Paiement anticipé / Inclus
        option_payment = Options.objects.filter(id=ma_reservation.opt_payment_id).first() if ma_reservation.opt_payment_id else None

        if not ma_reservation.opt_payment_name:
            recap_type_de_paiement = {
                "name": {
                    "fr": "Paiement anticipé",
                    "en": "Advance payment",
                    "ar": "الدفع المسبق",
                },
                "total": {
                    "fr": "Inclus",
                    "en": "Included",
                    "ar": "مشمول",
                },
                "color": "green",
                "badge": None,
            }
        elif option_payment:
            if ma_reservation.opt_payment_price:
                recap_type_de_paiement_total = round(float(ma_reservation.opt_payment_total or 0) * taux_recap, 2)
                recap_type_de_paiement_color = "black"
                recap_type_de_paiement_badge = None
            else:
                recap_type_de_paiement_total = {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                }
                recap_type_de_paiement_color = "green"
                recap_type_de_paiement_badge = {
                    "icon": "🎁",
                    "text": {
                        "fr": "OFFERT",
                        "en": "COMPLIMENTARY",
                        "ar": "هدية",
                    },
                }

            recap_type_de_paiement = {
                "name": {
                    "fr": option_payment.name,
                    "en": option_payment.name_en,
                    "ar": option_payment.name_ar,
                },
                "total": recap_type_de_paiement_total,
                "color": recap_type_de_paiement_color,
                "badge": recap_type_de_paiement_badge,
            }
        else:
            if ma_reservation.opt_payment_price:
                recap_type_de_paiement_total = round(float(ma_reservation.opt_payment_total or 0) * taux_recap, 2)
                recap_type_de_paiement_color = "black"
                recap_type_de_paiement_badge = None
            else:
                recap_type_de_paiement_total = {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                }
                recap_type_de_paiement_color = "green"
                recap_type_de_paiement_badge = {
                    "icon": "🎁",
                    "text": {
                        "fr": "OFFERT",
                        "en": "COMPLIMENTARY",
                        "ar": "هدية",
                    },
                }

            recap_type_de_paiement = {
                "name": {
                    "fr": ma_reservation.opt_payment_name,
                    "en": ma_reservation.opt_payment_name,
                    "ar": ma_reservation.opt_payment_name,
                },
                "total": recap_type_de_paiement_total,
                "color": recap_type_de_paiement_color,
                "badge": recap_type_de_paiement_badge,
            }

        # Plein carburant : si opt_plein_carburant_name est vide -> False
        option_plein_carburant = Options.objects.filter(id=ma_reservation.opt_plein_carburant_id).first() if ma_reservation.opt_plein_carburant_id else None

        if not ma_reservation.opt_plein_carburant_name:
            recap_plein_carburant = False
        else:
            if ma_reservation.opt_plein_carburant_prix:
                recap_plein_carburant_total = round(float(ma_reservation.opt_plein_carburant_total or 0) * taux_recap, 2)
                recap_plein_carburant_color = "black"
                recap_plein_carburant_badge = None
            else:
                recap_plein_carburant_total = {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                }
                recap_plein_carburant_color = "green"
                recap_plein_carburant_badge = {
                    "icon": "🎁",
                    "text": {
                        "fr": "OFFERT",
                        "en": "COMPLIMENTARY",
                        "ar": "هدية",
                    },
                }

            if option_plein_carburant:
                recap_plein_carburant = {
                    "name": {
                        "fr": option_plein_carburant.name,
                        "en": option_plein_carburant.name_en,
                        "ar": option_plein_carburant.name_ar,
                    },
                    "total": recap_plein_carburant_total,
                    "color": recap_plein_carburant_color,
                    "badge": recap_plein_carburant_badge,
                }
            else:
                recap_plein_carburant = {
                    "name": {
                        "fr": ma_reservation.opt_plein_carburant_name,
                        "en": ma_reservation.opt_plein_carburant_name,
                        "ar": ma_reservation.opt_plein_carburant_name,
                    },
                    "total": recap_plein_carburant_total,
                    "color": recap_plein_carburant_color,
                    "badge": recap_plein_carburant_badge,
                }

        # Kilométrage illimité : si opt_klm_name est vide -> False
        option_klm = Options.objects.filter(id=ma_reservation.opt_klm_id).first() if ma_reservation.opt_klm_id else None

        if not ma_reservation.opt_klm_name:
            recap_klm_illimite = False
        else:
            if ma_reservation.opt_klm_price:
                recap_klm_illimite_total = round(float(ma_reservation.opt_klm_total or 0) * taux_recap, 2)
                recap_klm_illimite_color = "black"
                recap_klm_illimite_badge = None
            else:
                recap_klm_illimite_total = {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                }
                recap_klm_illimite_color = "green"
                recap_klm_illimite_badge = {
                    "icon": "🎁",
                    "text": {
                        "fr": "OFFERT",
                        "en": "COMPLIMENTARY",
                        "ar": "هدية",
                    },
                }

            if option_klm:
                recap_klm_illimite = {
                    "name": {
                        "fr": option_klm.name,
                        "en": option_klm.name_en,
                        "ar": option_klm.name_ar,
                    },
                    "total": recap_klm_illimite_total,
                    "color": recap_klm_illimite_color,
                    "badge": recap_klm_illimite_badge,
                }
            else:
                recap_klm_illimite = {
                    "name": {
                        "fr": ma_reservation.opt_klm_name,
                        "en": ma_reservation.opt_klm_name,
                        "ar": ma_reservation.opt_klm_name,
                    },
                    "total": recap_klm_illimite_total,
                    "color": recap_klm_illimite_color,
                    "badge": recap_klm_illimite_badge,
                }

        # 2ème conducteur : si opt_nd_driver_name est vide -> False
        option_nd_driver = Options.objects.filter(id=ma_reservation.opt_nd_driver_id).first() if ma_reservation.opt_nd_driver_id else None

        if not ma_reservation.opt_nd_driver_name:
            recap_deuxieme_conducteur = False
        else:
            if ma_reservation.opt_nd_driver_price:
                recap_deuxieme_conducteur_total = round(float(ma_reservation.opt_nd_driver_total or 0) * taux_recap, 2)
                recap_deuxieme_conducteur_color = "black"
                recap_deuxieme_conducteur_badge = None
            else:
                recap_deuxieme_conducteur_total = {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                }
                recap_deuxieme_conducteur_color = "green"
                recap_deuxieme_conducteur_badge = {
                    "icon": "🎁",
                    "text": {
                        "fr": "OFFERT",
                        "en": "COMPLIMENTARY",
                        "ar": "هدية",
                    },
                }

            if option_nd_driver:
                recap_deuxieme_conducteur = {
                    "name": {
                        "fr": option_nd_driver.name,
                        "en": option_nd_driver.name_en,
                        "ar": option_nd_driver.name_ar,
                    },
                    "total": recap_deuxieme_conducteur_total,
                    "color": recap_deuxieme_conducteur_color,
                    "badge": recap_deuxieme_conducteur_badge,
                }
            else:
                recap_deuxieme_conducteur = {
                    "name": {
                        "fr": ma_reservation.opt_nd_driver_name,
                        "en": ma_reservation.opt_nd_driver_name,
                        "ar": ma_reservation.opt_nd_driver_name,
                    },
                    "total": recap_deuxieme_conducteur_total,
                    "color": recap_deuxieme_conducteur_color,
                    "badge": recap_deuxieme_conducteur_badge,
                }

        # Siège bébé 5 : si opt_siege_a_name est vide -> False
        option_siege_a = Options.objects.filter(id=ma_reservation.opt_siege_a_id).first() if ma_reservation.opt_siege_a_id else None

        if not ma_reservation.opt_siege_a_name:
            recap_siege_bebe_5 = False
        else:
            if ma_reservation.opt_siege_a_prix:
                recap_siege_bebe_5_total = round(float(ma_reservation.opt_siege_a_total or 0) * taux_recap, 2)
                recap_siege_bebe_5_color = "black"
                recap_siege_bebe_5_badge = None
            else:
                recap_siege_bebe_5_total = {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                }
                recap_siege_bebe_5_color = "green"
                recap_siege_bebe_5_badge = {
                    "icon": "🎁",
                    "text": {
                        "fr": "OFFERT",
                        "en": "COMPLIMENTARY",
                        "ar": "هدية",
                    },
                }

            if option_siege_a:
                recap_siege_bebe_5 = {
                    "name": {
                        "fr": option_siege_a.name,
                        "en": option_siege_a.name_en,
                        "ar": option_siege_a.name_ar,
                    },
                    "total": recap_siege_bebe_5_total,
                    "color": recap_siege_bebe_5_color,
                    "badge": recap_siege_bebe_5_badge,
                }
            else:
                recap_siege_bebe_5 = {
                    "name": {
                        "fr": ma_reservation.opt_siege_a_name,
                        "en": ma_reservation.opt_siege_a_name,
                        "ar": ma_reservation.opt_siege_a_name,
                    },
                    "total": recap_siege_bebe_5_total,
                    "color": recap_siege_bebe_5_color,
                    "badge": recap_siege_bebe_5_badge,
                }

        # Siège bébé 13 : si opt_siege_b_name est vide -> False
        option_siege_b = Options.objects.filter(id=ma_reservation.opt_siege_b_id).first() if ma_reservation.opt_siege_b_id else None

        if not ma_reservation.opt_siege_b_name:
            recap_siege_bebe_13 = False
        else:
            if ma_reservation.opt_siege_b_prix:
                recap_siege_bebe_13_total = round(float(ma_reservation.opt_siege_b_total or 0) * taux_recap, 2)
                recap_siege_bebe_13_color = "black"
                recap_siege_bebe_13_badge = None
            else:
                recap_siege_bebe_13_total = {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                }
                recap_siege_bebe_13_color = "green"
                recap_siege_bebe_13_badge = {
                    "icon": "🎁",
                    "text": {
                        "fr": "OFFERT",
                        "en": "COMPLIMENTARY",
                        "ar": "هدية",
                    },
                }

            if option_siege_b:
                recap_siege_bebe_13 = {
                    "name": {
                        "fr": option_siege_b.name,
                        "en": option_siege_b.name_en,
                        "ar": option_siege_b.name_ar,
                    },
                    "total": recap_siege_bebe_13_total,
                    "color": recap_siege_bebe_13_color,
                    "badge": recap_siege_bebe_13_badge,
                }
            else:
                recap_siege_bebe_13 = {
                    "name": {
                        "fr": ma_reservation.opt_siege_b_name,
                        "en": ma_reservation.opt_siege_b_name,
                        "ar": ma_reservation.opt_siege_b_name,
                    },
                    "total": recap_siege_bebe_13_total,
                    "color": recap_siege_bebe_13_color,
                    "badge": recap_siege_bebe_13_badge,
                }

        # Siège bébé 18 : si opt_siege_c_name est vide -> False
        option_siege_c = Options.objects.filter(id=ma_reservation.opt_siege_c_id).first() if ma_reservation.opt_siege_c_id else None

        if not ma_reservation.opt_siege_c_name:
            recap_siege_bebe_18 = False
        else:
            if ma_reservation.opt_siege_c_prix:
                recap_siege_bebe_18_total = round(float(ma_reservation.opt_siege_c_total or 0) * taux_recap, 2)
                recap_siege_bebe_18_color = "black"
                recap_siege_bebe_18_badge = None
            else:
                recap_siege_bebe_18_total = {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                }
                recap_siege_bebe_18_color = "green"
                recap_siege_bebe_18_badge = {
                    "icon": "🎁",
                    "text": {
                        "fr": "OFFERT",
                        "en": "COMPLIMENTARY",
                        "ar": "هدية",
                    },
                }

            if option_siege_c:
                recap_siege_bebe_18 = {
                    "name": {
                        "fr": option_siege_c.name,
                        "en": option_siege_c.name_en,
                        "ar": option_siege_c.name_ar,
                    },
                    "total": recap_siege_bebe_18_total,
                    "color": recap_siege_bebe_18_color,
                    "badge": recap_siege_bebe_18_badge,
                }
            else:
                recap_siege_bebe_18 = {
                    "name": {
                        "fr": ma_reservation.opt_siege_c_name,
                        "en": ma_reservation.opt_siege_c_name,
                        "ar": ma_reservation.opt_siege_c_name,
                    },
                    "total": recap_siege_bebe_18_total,
                    "color": recap_siege_bebe_18_color,
                    "badge": recap_siege_bebe_18_badge,
                }

        # Protection : une seule protection choisie dans la réservation (BASE / STANDART / MAX), les autres = False
        recap_protection_basique = False
        recap_protection_standard = False
        recap_protection_maximale = False

        option_protection = Options.objects.filter(id=ma_reservation.opt_protection_id).first() if ma_reservation.opt_protection_id else None

        if option_protection:
            recap_protection_name = {
                "fr": f"Protection {option_protection.name}",
                "en": f"Protection {option_protection.name_en}",
                "ar": f"حماية {option_protection.name_ar}",
            }
            protection_code = option_protection.option_code or ""

            if "BASE" in protection_code:
                # Protection basique : toujours son total, sans catégorie client
                recap_protection_basique_total = round(float(ma_reservation.opt_protection_total or 0) * taux_recap, 2)

                if ma_reservation.opt_protection_price:
                    recap_protection_basique_color = "black"
                else:
                    recap_protection_basique_color = "green"

                recap_protection_basique = {
                    "name": recap_protection_name,
                    "total": recap_protection_basique_total,
                    "color": recap_protection_basique_color,
                    "badge": None,
                }
            elif "STANDART" in protection_code:
                if ma_reservation.opt_protection_price:
                    recap_protection_standard_total = round(float(ma_reservation.opt_protection_total or 0) * taux_recap, 2)
                    recap_protection_standard_color = "black"
                else:
                    recap_protection_standard_color = "green"
                    recap_protection_standard_total = {
                        "categorie_client": recap_categorie_client,
                    }

                recap_protection_standard = {
                    "name": recap_protection_name,
                    "total": recap_protection_standard_total,
                    "color": recap_protection_standard_color,
                    "badge": None,
                }
            elif "MAX" in protection_code:
                if ma_reservation.opt_protection_price:
                    recap_protection_maximale_total = round(float(ma_reservation.opt_protection_total or 0) * taux_recap, 2)
                    recap_protection_maximale_color = "black"
                else:
                    recap_protection_maximale_color = "green"
                    recap_protection_maximale_total = {
                        "categorie_client": recap_categorie_client,
                    }

                recap_protection_maximale = {
                    "name": recap_protection_name,
                    "total": recap_protection_maximale_total,
                    "color": recap_protection_maximale_color,
                    "badge": None,
                }

        # Solde antérieur utilisé
        if ma_reservation.solde_utilise and float(ma_reservation.solde_utilise) > 0:
            recap_solde_anterieur = {
                "is_solde": True,
                "valeur": round(float(ma_reservation.solde_utilise) * taux_recap, 2),
                "name": {
                    "fr": "Solde antérieur",
                    "en": "Previous balance",
                    "ar": "الرصيد السابق",
                },
                "color": "black",
                "badge": None,
            }
        else:
            recap_solde_anterieur = {
                "is_solde": False,
            }

        # Réductions : le type vient de "type_reduction" et le pourcentage de "valeur_reduction"
        pourcentage_reduction = float(ma_reservation.valeur_reduction or 0)
        tarif_location = float(ma_reservation.prix_jour or 0) * float(ma_reservation.nbr_jour_one or ma_reservation.nbr_jour_reservation or 0) * taux_recap

        # Répartition du pourcentage entre les lignes du recap
        # Offre dynamique : "valeur_reduction" = % total, "reduction" = % de base (fidélité, ou promo si la FK promotion est remplie)
        # -> la base va sur sa ligne (Code fidélité / Promotion), le reste va sur Offre Dynamique
        if ma_reservation.type_reduction == "promotion_dynamique":
            pourcentage_base = min(float(ma_reservation.reduction or 0), pourcentage_reduction)
            pourcentage_dynamique = pourcentage_reduction - pourcentage_base
            if ma_reservation.promotion:
                type_base = "promotion"
            else:
                type_base = "prime_reduction"
        else:
            pourcentage_base = pourcentage_reduction
            pourcentage_dynamique = 0
            type_base = ma_reservation.type_reduction


        # Nom de la promotion : depuis la promotion liée à la réservation (nom français pour les 3 langues)
        if ma_reservation.promotion:
            recap_promotion_name = {
                "fr": ma_reservation.promotion.name,
                "en": ma_reservation.promotion.name,
                "ar": ma_reservation.promotion.name,
            }
        else:
            recap_promotion_name = {
                "fr": "Promotion",
                "en": "Promotion",
                "ar": "تخفيض",
            }

        # Promo marquée "code fidélité" dans Odoo : affichée comme Code fidélité (pas le nom de la promo)
        if type_base == "promotion" and ma_reservation.promotion and ma_reservation.promotion.code_fidelite:
            promo_code_fidelite = True
        else:
            promo_code_fidelite = False

        # Promotion classique : seulement si type_reduction == "promotion"
        if type_base == "promotion" and pourcentage_base > 0 and not promo_code_fidelite:
            recap_promotion = {
                "is_promotion": True,
                "pourcentage": round(pourcentage_base, 2),
                "valeur": round(tarif_location * pourcentage_base / 100, 2),
                "name": recap_promotion_name,
                "color": "green",
                "badge": None,
            }
        else:
            recap_promotion = {
                "is_promotion": False,
            }

        # Code fidélité : seulement si type_reduction == "prime_reduction"
        if type_base == "prime_reduction" and pourcentage_base > 0:
            recap_code_fidelite_valeur = round(tarif_location * pourcentage_base / 100, 2)

            if recap_code_fidelite_valeur > 0:
                recap_code_fidelite_color = "green"
            else:
                recap_code_fidelite_color = "red"

            recap_code_fidelite = {
                "is_code_fidelite": True,
                "pourcentage": round(pourcentage_base, 2),
                "valeur": recap_code_fidelite_valeur,
                "categorie_client": recap_categorie_client,
                "name": {
                    "fr": "Code fidélité",
                    "en": "Loyalty code",
                    "ar": "رمز الوفاء",
                },
                "color": recap_code_fidelite_color,
                "badge": None,
            }
        elif promo_code_fidelite and pourcentage_base > 0:
            recap_code_fidelite = {
                "is_code_fidelite": True,
                "pourcentage": round(pourcentage_base, 2),
                "valeur": round(tarif_location * pourcentage_base / 100, 2),
                "categorie_client": recap_categorie_client,
                "name": {
                    "fr": "Code fidélité",
                    "en": "Loyalty code",
                    "ar": "رمز الوفاء",
                },
                "color": "green",
                "badge": None,
            }
        else:
            recap_code_fidelite = {
                "is_code_fidelite": False,
            }

        # Offre dynamique : seulement si type_reduction == "promotion_dynamique"
        if ma_reservation.type_reduction == "promotion_dynamique" and pourcentage_dynamique > 0:
            recap_offre_dynamique = {
                "is_offre_dynamique": True,
                "pourcentage": round(pourcentage_dynamique, 2),
                "valeur": round(tarif_location * pourcentage_dynamique / 100, 2),
                "name": {
                    "fr": "Offre Dynamique",
                    "en": "Dynamic Offer",
                    "ar": "عرض ديناميكي",
                },
                "color": "green",
                "badge": {
                    "icon": "⚡",
                    "text": {
                        "fr": "FLASH",
                        "en": "FLASH",
                        "ar": "FLASH",
                    },
                },
            }
        else:
            recap_offre_dynamique = {
                "is_offre_dynamique": False,
            }

        # Modification de la réservation : total prolongations + total retours à l'avance
        total_modification = float(ma_reservation.total_prolongations or 0) + float(ma_reservation.total_retours_avance or 0)

        if total_modification != 0:
            recap_modification_reservation = {
                "name": {
                    "fr": "Prolongation",
                    "en": "Extension",
                    "ar": "تمديد",
                },
                "total": round(total_modification * taux_recap, 2),
                "color": "black",
                "badge": None,
            }
        else:
            recap_modification_reservation = False

        # Non-conformité contractuelle : total pénalités (KM + carburant)
        if ma_reservation.total_penalites_livraison and float(ma_reservation.total_penalites_livraison) != 0:
            recap_non_conformite_contractuelle = {
                "name": {
                    "fr": "Non-conformité contractuelle",
                    "en": "Contractual non-compliance",
                    "ar": "عدم المطابقة التعاقدية",
                },
                "total": round(float(ma_reservation.total_penalites_livraison) * taux_recap, 2),
                "color": "black",
                "badge": None,
            }
        else:
            recap_non_conformite_contractuelle = False

        # Franchise dommage : total dégradation limite
        if ma_reservation.total_degradation_limit and float(ma_reservation.total_degradation_limit) != 0:
            recap_franchise_dommage = {
                "name": {
                    "fr": "Franchise dommage",
                    "en": "Damage excess",
                    "ar": "مبلغ التحمل عن الأضرار",
                },
                "total": round(float(ma_reservation.total_degradation_limit) * taux_recap, 2),
                "color": "black",
                "badge": None,
            }
        else:
            recap_franchise_dommage = False

        # Montant payé : toujours affiché (0 si rien n'est payé)
        recap_montant_paye = {
            "name": {
                "fr": "Montant payé",
                "en": "Amount paid",
                "ar": "المبلغ المدفوع",
            },
            "total": round(float(ma_reservation.montant_paye or 0) * taux_recap, 2),
            "color": "black",
            "badge": None,
        }

        # Reste à payer : toujours affiché (0 si tout est payé)
        recap_reste_payer = {
            "name": {
                "fr": "Reste à payer",
                "en": "Remaining balance",
                "ar": "المبلغ المتبقي",
            },
            "total": round(float(ma_reservation.reste_payer or 0) * taux_recap, 2),
            "color": "black",
            "badge": None,
        }

        # Solde créditeur restant : valeur ajoutée au solde du client (retour anticipé)
        if ma_reservation.credit_solde_retour and float(ma_reservation.credit_solde_retour) != 0:
            recap_solde_crediteur_restant = {
                "name": {
                    "fr": "Solde créditeur restant",
                    "en": "Remaining credit balance",
                    "ar": "الرصيد الدائن المتبقي",
                },
                "total": round(float(ma_reservation.credit_solde_retour) * taux_recap, 2),
                "color": "black",
                "badge": None,
            }
        else:
            recap_solde_crediteur_restant = False

        # Prix total : total_reduit_euro
        # Prix total = total réduit + Non-conformité contractuelle + Franchise dommage (si > 0)
        # (Odoo ne les ajoute pas à total_reduit_euro, seulement au reste à payer)
        prix_total_base = float(ma_reservation.total_reduit_euro or 0)
        if ma_reservation.total_penalites_livraison and float(ma_reservation.total_penalites_livraison) > 0:
            prix_total_base += float(ma_reservation.total_penalites_livraison)
        if ma_reservation.total_degradation_limit and float(ma_reservation.total_degradation_limit) > 0:
            prix_total_base += float(ma_reservation.total_degradation_limit)
        recap_prix_total = round(prix_total_base * taux_recap, 2)

        # Caution : opt_protection_caution
        recap_caution = round(float(ma_reservation.opt_protection_caution or 0) * taux_recap, 2)

        # Kilométrage inclus : kilometrage_autorise si pas d'option kilométrage illimité, sinon infini
        if not ma_reservation.opt_klm_name:
            recap_kilometrage_inclus = ma_reservation.kilometrage_autorise
        else:
            recap_kilometrage_inclus = "∞"

        # Récompense parrainage (feuil_red est enregistré en négatif)
        if ma_reservation.feuil_red and abs(float(ma_reservation.feuil_red)) > 0:
            recap_recompense_parrainage = {
                "is_recompense_parrainage": True,
                "valeur": round(abs(float(ma_reservation.feuil_red)) * taux_recap, 2),
                "name": {
                    "fr": "Récompense Parrainage",
                    "en": "Referral Reward",
                    "ar": "مكافأة الإحالة",
                },
                "color": "black",
                "badge": None,
            }
        else:
            recap_recompense_parrainage = {
                "is_recompense_parrainage": False,
            }

        if country_code =="DZ":
            taux = TauxChange.objects.filter(id=2).first()
            taux_change = taux.montant
            if ma_reservation :
                result.append({
                    "currency":"DA",
                    "modify_status":modify_status,
                    'can_cancel': can_cancel,
                    "can_midify":can_midify,
                    "can_modify_return":can_modify_return,
                    'id':ma_reservation.id,
                    'reference': ma_reservation.name,
                    'client_nom': ma_reservation.nom,
                    'client_perenom': ma_reservation.prenom,
                    'lieu_depart': ma_reservation.lieu_depart.id,
                    "address_fr":ma_reservation.lieu_depart.address,
                    "address_en":ma_reservation.lieu_depart.address_en,
                    "address_ar":ma_reservation.lieu_depart.address_ar,
                    'lieu_retour': ma_reservation.lieu_retour.id,
                    'address_lieu': address,
                    'lieu_rdv': lieu_rdv,
                    'frais_livraison':frais_livraison,
                    'date_depart': ma_reservation.date_heure_debut,
                    'date_retour': ma_reservation.date_heure_fin,
                    'date_depart_char' : ma_reservation.date_depart_char,
                    'date_retour_char' : ma_reservation.date_retour_char,
                    'heure_depart_char' : ma_reservation.heure_depart_char,
                    'heure_retour_char' : ma_reservation.heure_retour_char,
                    'mobile': ma_reservation.lieu_depart.mobile,
                    'status': ma_reservation.status,
                    'opt_payment': ma_reservation.opt_payment_name,
                    'opt_payment_price': ma_reservation.opt_payment_price * taux_change if ma_reservation.opt_payment_price else 0,
                    'opt_payment_total': ma_reservation.opt_payment_total * taux_change if ma_reservation.opt_payment_total else 0,
                    'opt_klm': ma_reservation.opt_klm_name ,
                    'opt_kilometrage': klm_limit,
                    'opt_klm_price': ma_reservation.opt_klm_price * taux_change if ma_reservation.opt_klm_price else 0,
                    'opt_klm_total': ma_reservation.opt_klm_total * taux_change if ma_reservation.opt_klm_total else 0,
                    'opt_protection': ma_reservation.opt_protection_name,
                    'opt_protection_caution': ma_reservation.opt_protection_caution * taux_change if ma_reservation.opt_protection_caution else 0,
                    'opt_protection_price': ma_reservation.opt_protection_price * taux_change if ma_reservation.opt_protection_price else 0,
                    'opt_protection_total': ma_reservation.opt_protection_total * taux_change if ma_reservation.opt_protection_total else 0,
                    'opt_nd_driver': ma_reservation.opt_nd_driver_name,
                    'opt_nd_driver_price': ma_reservation.opt_nd_driver_price * taux_change if ma_reservation.opt_nd_driver_price else 0,
                    'opt_nd_driver_total': ma_reservation.opt_nd_driver_total * taux_change if ma_reservation.opt_nd_driver_total else 0,
                    'opt_plein_carburant': ma_reservation.opt_plein_carburant_name,
                    'opt_plein_carburant_price': ma_reservation.opt_plein_carburant_prix * taux_change if ma_reservation.opt_plein_carburant_prix else 0,
                    'opt_plein_carburant_total': ma_reservation.opt_plein_carburant_total * taux_change if ma_reservation.opt_plein_carburant_total else 0,
                    'opt_siege_a': ma_reservation.opt_siege_a_name,
                    'opt_siege_a_price': ma_reservation.opt_siege_a_prix * taux_change if ma_reservation.opt_siege_a_prix else 0,
                    'opt_siege_a_total': ma_reservation.opt_siege_a_total * taux_change if ma_reservation.opt_siege_a_total else 0,
                    'opt_siege_b': ma_reservation.opt_siege_b_name,
                    'opt_siege_b_price': ma_reservation.opt_siege_b_prix * taux_change if ma_reservation.opt_siege_b_prix else 0,
                    'opt_siege_b_total': ma_reservation.opt_siege_b_total * taux_change if ma_reservation.opt_siege_b_total else 0,
                    'opt_siege_c': ma_reservation.opt_siege_c_name,
                    'opt_siege_c_price': ma_reservation.opt_siege_c_prix * taux_change if ma_reservation.opt_siege_c_prix else 0,
                    'opt_siege_c_total': ma_reservation.opt_siege_c_total * taux_change if ma_reservation.opt_siege_c_total else 0,
                    'vehicule_id': ma_reservation.vehicule.id,
                    'couleur': couleur,
                    'matricule': matricule,
                    'has_degradation': has_degradation,
                    "car_description_fr":ma_reservation.modele.description_fr,
                    "car_description_en":ma_reservation.modele.description_en,
                    "car_description_ar":ma_reservation.modele.description_ar,
                    'modele_name': ma_reservation.model_name,
                    'marketing_text_fr': ma_reservation.marketing_text_fr,
                    'photo_link': ma_reservation.photo_link,
                    'photo_link_nd': ma_reservation.photo_link_nd,
                    'nombre_deplace': ma_reservation.nombre_deplace,
                    'nombre_de_porte': ma_reservation.nombre_de_porte,
                    'nombre_de_bagage': ma_reservation.nombre_de_bagage,
                    'boite_vitesse': ma_reservation.boite_vitesse,
                    'carburant': ma_reservation.carburant,
                    'age_min': ma_reservation.age_min,
                    'nbr_jour_reservation': ma_reservation.nbr_jour_reservation,
                    'total_reduit_euro': ma_reservation.total_reduit_euro * taux_change if ma_reservation.total_reduit_euro else 0,
                    "montant_paye":ma_reservation.montant_paye  * taux_change if ma_reservation.montant_paye else 0,
                    "email":ma_reservation.email,
                    "reste_payer":ma_reservation.reste_payer * taux_change if ma_reservation.reste_payer else 0,
                    "montant_payer":ma_reservation.montant_paye * taux_change if ma_reservation.montant_paye else 0,
                    "client_category":ma_reservation.categorie_client.name,
                    "total_afficher": ma_reservation.total_afficher * taux_change if ma_reservation.total_afficher else 0,
                    "is_promotion": "yes" if ma_reservation.reduction and ma_reservation.reduction > 7 else "no",
                    "promotion_name": "Promotion" if ma_reservation.reduction and ma_reservation.reduction > 7 else None,
                    "promotion_name_ar": "تخفيض" if ma_reservation.reduction and ma_reservation.reduction > 7 else None,
                    "promotion_name_en": "Promotion" if ma_reservation.reduction and ma_reservation.reduction > 7 else None,
                    "promotion_value": ma_reservation.reduction if ma_reservation.reduction and ma_reservation.reduction > 7 else 0,
                    "is_fidelite": "yes" if ma_reservation.reduction and ma_reservation.reduction > 0 and  ma_reservation.reduction < 8 else "no",
                    "fidelite_value": (ma_reservation.total - ma_reservation.total_reduit) * taux_change if ma_reservation.total_reduit and ma_reservation.total else 0,
                    "parrainage_value": ma_reservation.feuil_red * taux_change if ma_reservation.feuil_red else 0.00,
                    "free_options": free_options,
                    "recap": {
                        "bail_de_location": recap_bail_de_location,
                        "nombre_de_jours": ma_reservation.nbr_jour_reservation,
                        "kilometrage_inclus": recap_kilometrage_inclus,
                        "type_de_paiement": recap_type_de_paiement,
                        "categorie_client": recap_categorie_client,
                        "plein_carburant": recap_plein_carburant,
                        "kilometrage_illimite": recap_klm_illimite,
                        "deuxieme_conducteur": recap_deuxieme_conducteur,
                        "siege_bebe_5": recap_siege_bebe_5,
                        "siege_bebe_13": recap_siege_bebe_13,
                        "siege_bebe_18": recap_siege_bebe_18,
                        "solde_anterieur": recap_solde_anterieur,
                        "promotion": recap_promotion,
                        "code_fidelite": recap_code_fidelite,
                        "offre_dynamique": recap_offre_dynamique,
                        "recompense_parrainage": recap_recompense_parrainage,
                        "protection_basique": recap_protection_basique,
                        "protection_standard": recap_protection_standard,
                        "protection_maximale": recap_protection_maximale,
                        "modification_reservation": recap_modification_reservation,
                        "non_conformite_contractuelle": recap_non_conformite_contractuelle,
                        "franchise_dommage": recap_franchise_dommage,
                        "montant_paye": recap_montant_paye,
                        "reste_payer": recap_reste_payer,
                        "solde_crediteur_restant": recap_solde_crediteur_restant,
                        "prix_total": recap_prix_total,
                        "caution": recap_caution,
                    },
                })
        else :  
            if ma_reservation :
                result.append({
                    "currency":"EUR",
                    "modify_status":modify_status,
                    'can_cancel': can_cancel,
                    "can_midify":can_midify,
                    "can_modify_return":can_modify_return,
                    'id':ma_reservation.id,
                    'reference': ma_reservation.name,
                    'client_nom': ma_reservation.nom,
                    'client_perenom': ma_reservation.prenom,
                    'lieu_depart': ma_reservation.lieu_depart.id,
                    "address_fr":ma_reservation.lieu_depart.address,
                    "address_en":ma_reservation.lieu_depart.address_en,
                    "address_ar":ma_reservation.lieu_depart.address_ar,
                    'lieu_retour': ma_reservation.lieu_retour.id,
                    'address_lieu': address,
                    'lieu_rdv': lieu_rdv,
                    'frais_livraison':frais_livraison,
                    'date_depart': ma_reservation.date_heure_debut,
                    'date_retour': ma_reservation.date_heure_fin,
                    'date_depart_char' : ma_reservation.date_depart_char,
                    'date_retour_char' : ma_reservation.date_retour_char,
                    'heure_depart_char' : ma_reservation.heure_depart_char,
                    'heure_retour_char' : ma_reservation.heure_retour_char,
                    'mobile': ma_reservation.lieu_depart.mobile,
                    'status': ma_reservation.status,
                    'opt_payment': ma_reservation.opt_payment_name,
                    'opt_payment_price': ma_reservation.opt_payment_price,
                    'opt_payment_total': ma_reservation.opt_payment_total,
                    'opt_klm': ma_reservation.opt_klm_name ,
                    'opt_kilometrage': klm_limit,
                    'opt_klm_price': ma_reservation.opt_klm_price,
                    'opt_klm_total': ma_reservation.opt_klm_total,
                    'opt_protection': ma_reservation.opt_protection_name,
                    'opt_protection_caution': ma_reservation.opt_protection_caution,
                    'opt_protection_price': ma_reservation.opt_protection_price,
                    'opt_protection_total': ma_reservation.opt_protection_total,
                    'opt_nd_driver': ma_reservation.opt_nd_driver_name,
                    'opt_nd_driver_price': ma_reservation.opt_nd_driver_price,
                    'opt_nd_driver_total': ma_reservation.opt_nd_driver_total,
                    'opt_plein_carburant': ma_reservation.opt_plein_carburant_name,
                    'opt_plein_carburant_price': ma_reservation.opt_plein_carburant_prix,
                    'opt_plein_carburant_total': ma_reservation.opt_plein_carburant_total,
                    'opt_siege_a': ma_reservation.opt_siege_a_name,
                    'opt_siege_a_price': ma_reservation.opt_siege_a_prix,
                    'opt_siege_a_total': ma_reservation.opt_siege_a_total,
                    'opt_siege_b': ma_reservation.opt_siege_b_name,
                    'opt_siege_b_price': ma_reservation.opt_siege_b_prix,
                    'opt_siege_b_total': ma_reservation.opt_siege_b_total,
                    'opt_siege_c': ma_reservation.opt_siege_c_name,
                    'opt_siege_c_price': ma_reservation.opt_siege_c_prix,
                    'opt_siege_c_total': ma_reservation.opt_siege_c_total,
                    'vehicule_id': ma_reservation.vehicule.id,
                    'couleur': couleur,
                    'matricule': matricule,
                    'has_degradation': has_degradation,
                    "car_description_fr":ma_reservation.modele.description_fr,
                    "car_description_en":ma_reservation.modele.description_en,
                    "car_description_ar":ma_reservation.modele.description_ar,
                    'modele_name': ma_reservation.model_name,
                    'marketing_text_fr': ma_reservation.marketing_text_fr,
                    'photo_link': ma_reservation.photo_link,
                    'photo_link_nd': ma_reservation.photo_link_nd,
                    'nombre_deplace': ma_reservation.nombre_deplace,
                    'nombre_de_porte': ma_reservation.nombre_de_porte,
                    'nombre_de_bagage': ma_reservation.nombre_de_bagage,
                    'boite_vitesse': ma_reservation.boite_vitesse,
                    'carburant': ma_reservation.carburant,
                    'age_min': ma_reservation.age_min,
                    'nbr_jour_reservation': ma_reservation.nbr_jour_reservation,
                    'total_reduit_euro': ma_reservation.total_reduit_euro,
                    "montant_paye":ma_reservation.montant_paye,
                    "email":ma_reservation.email,
                    "reste_payer":ma_reservation.reste_payer,
                    "montant_payer":ma_reservation.montant_paye,
                    "client_category":ma_reservation.categorie_client.name,
                    "total_afficher": ma_reservation.total_afficher,
                    "is_promotion": "yes" if ma_reservation.reduction and ma_reservation.reduction > 7 else "no",
                    "promotion_name": "Promotion" if ma_reservation.reduction and ma_reservation.reduction > 7 else None,
                    "promotion_name_ar": "تخفيض" if ma_reservation.reduction and ma_reservation.reduction > 7 else None,
                    "promotion_name_en": "Promotion" if ma_reservation.reduction and ma_reservation.reduction > 7 else None,
                    "promotion_value": ma_reservation.reduction if ma_reservation.reduction and ma_reservation.reduction > 7 else 0,
                    "is_fidelite": "yes" if ma_reservation.reduction and ma_reservation.reduction > 0 and  ma_reservation.reduction < 8 else "no",
                    "fidelite_value": (ma_reservation.total - ma_reservation.total_reduit) if ma_reservation.total_reduit and ma_reservation.total else 0,
                    "parrainage_value": ma_reservation.feuil_red if ma_reservation.feuil_red else 0.00,
                    "free_options": free_options,
                    "recap": {
                        "bail_de_location": recap_bail_de_location,
                        "nombre_de_jours": ma_reservation.nbr_jour_reservation,
                        "kilometrage_inclus": recap_kilometrage_inclus,
                        "type_de_paiement": recap_type_de_paiement,
                        "categorie_client": recap_categorie_client,
                        "plein_carburant": recap_plein_carburant,
                        "kilometrage_illimite": recap_klm_illimite,
                        "deuxieme_conducteur": recap_deuxieme_conducteur,
                        "siege_bebe_5": recap_siege_bebe_5,
                        "siege_bebe_13": recap_siege_bebe_13,
                        "siege_bebe_18": recap_siege_bebe_18,
                        "solde_anterieur": recap_solde_anterieur,
                        "promotion": recap_promotion,
                        "code_fidelite": recap_code_fidelite,
                        "offre_dynamique": recap_offre_dynamique,
                        "recompense_parrainage": recap_recompense_parrainage,
                        "protection_basique": recap_protection_basique,
                        "protection_standard": recap_protection_standard,
                        "protection_maximale": recap_protection_maximale,
                        "modification_reservation": recap_modification_reservation,
                        "non_conformite_contractuelle": recap_non_conformite_contractuelle,
                        "franchise_dommage": recap_franchise_dommage,
                        "montant_paye": recap_montant_paye,
                        "reste_payer": recap_reste_payer,
                        "solde_crediteur_restant": recap_solde_crediteur_restant,
                        "prix_total": recap_prix_total,
                        "caution": recap_caution,
                    },
                })  

        return result

    except Exception as e:
        return {"message": f"Erreur: {str(e)}", "reservation_id": None}

def create_account(email, nom, prenom, phone , birthday, permis_date):
    try:
        nom = re.sub(r'\s+', ' ', nom.strip()).upper()
        prenom = re.sub(r'\s+', ' ', prenom.strip()).upper()

        client = ListeClient.objects.filter(nom__iexact=nom, prenom__iexact=prenom).first()
        if client:
            return {"created": False, "message": "Le client existe déjà avec ce nom et prénom."}
        
        client = ListeClient.objects.filter(nom__iexact=prenom, prenom__iexact=nom).first()
        if client:
            return {"created": False, "message": "Le client existe déjà avec prénom et nom inversés."}
        category = CategorieClient.objects.filter(name="DRIVER").first()
        year_suffix = str(datetime.now().year)[-2:]  
        random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4)) 
        code_prime = f"01{year_suffix}{random_part}"
        
        client_create = ListeClient.objects.create(
            email=email,
            nom=nom,
            prenom=prenom,
            telephone=phone,
            mobile = phone,
            date_de_naissance=birthday,
            date_de_permis=permis_date,
            categorie_client=category,
            category_client_name=category.name,
            total_points_char="0 pts",
            total_points=0,
            create_date=datetime.now(),
            code_prime = code_prime,
            notif_reservation_paiement = True,
            notif_rappels = True,
            notif_offres = False,
            langue_app = 'fr'
        )
        client_create.save()
        max_retries = 3
        for attempt in range(max_retries):
            try:
                sujet = f"enregistrement de compte & activation"
                expediteur = settings.DEFAULT_FROM_EMAIL
                html_message = render_to_string('email/create_account.html', {
                    "nom": nom,
                    "prenom": prenom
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
 
                   
        return {"created": True, "client_id": client_create.id}
            
    except Exception as e:
        return {"message": f"Erreur inattendue : {str(e)}", "client_id": None}



def otp_send(email):
    try:
        client = ListeClient.objects.filter(email=email).first()
        if client is None:
            return {"account":False,"message": "Aucun client trouvé avec cet email.", "client_id": None}

        otp_code = f"{random.randint(100000, 999999)}"
        client.otp = otp_code
        client.otp_created_at = timezone.now()
        client.save(update_fields=['otp', 'otp_created_at'])

        sujet = f"Votre code OTP {otp_code}"
        expediteur = settings.DEFAULT_FROM_EMAIL

        html_message = render_to_string('email/otp_email.html', {
            'client': client.nom,
            'client_prenom':client.prenom,
            'otp_code': otp_code,
        })
        try:
            send_mail(
                sujet,
                strip_tags(html_message),  
                expediteur,
                [email],
                html_message=html_message,
                fail_silently=False,
            )
            return {"sent": True,"client_id": client.id, "account": True}
        except Exception as e:
            return {"sent": False,"message": f"Erreur lors de l'envoi de l'email : {str(e)}", "client_id": client.id}
    except Exception as e:
        return {"sent": False,"message": f"Erreur inattendue : {str(e)}", "client_id": None}

def format_duration(td):
    total_seconds = int(td.total_seconds())
    minutes, seconds = divmod(total_seconds, 60)
    return f"{minutes:02d}:{seconds:02d}"

def otp_verify(email, otp, client_id):
    try:
        client = ListeClient.objects.filter(id=client_id).first()
        if not client:
            return {"success": False, "message": "Aucun client trouvé avec cet email."}
        
        otp_time = client.otp_created_at

        if timezone.is_naive(otp_time):
            otp_time = timezone.make_aware(otp_time)

        otp_time += timedelta(hours=1)

        if str(client.otp) == str(otp) and timezone.now() - otp_time < timedelta(minutes=5):
            client.otp = None
            client.otp_created_at = None
            client.otp_attempts = 0
            client.save()
            return {"success": True}

        elif client.otp_attempts >= 3:
            client.otp = None
            client.otp_created_at = None
            client.otp_attempts = 0
            client.save()
            return {"success": False, "expired": True, "extra_attempts": True}

        elif (str(client.otp) == str(otp) and timezone.now() - otp_time > timedelta(minutes=65)):
            elapsed = timezone.now() - otp_time
            client.otp = None
            client.otp_created_at = None
            client.otp_attempts = 0
            client.save()

            print("now UTC:", timezone.now())
            print("now local:", timezone.localtime(timezone.now()))
            print("otp_time UTC:", otp_time)
            print("otp_time local:", timezone.localtime(otp_time))

            return {
                "success": False,
                "expired": True,
                "time": format_duration(elapsed),
                "otp_time": timezone.localtime(otp_time).strftime("%d/%m/%Y %H:%M")
            }

        elif str(client.otp) != str(otp) and client.otp:
            client.otp_attempts = client.otp_attempts + 1 if client.otp_attempts or client.otp_attempts > 0 else 1
            client.otp_created_at = otp_time + timedelta(minutes=60)
            client.save()
            return {"success": False, "incorrect": True, "otp_attempts": client.otp_attempts}

        else:
            return {"success": False}
    except Exception as e:
        return {"success": False, "message": f"Erreur inattendue : {str(e)}"}
def rechercher_vehicules_disponibles(lieu_depart_id, lieu_retour_id, date_depart, heure_depart, date_retour, heure_retour):

    try:
        lieu_depart = Lieux.objects.get(pk=lieu_depart_id)
        lieu_retour = Lieux.objects.get(pk=lieu_retour_id)

        date_heure_debut = datetime.strptime(f"{date_depart} {heure_depart}", '%Y-%m-%d %H:%M')
        date_heure_fin = datetime.strptime(f"{date_retour} {heure_retour}", '%Y-%m-%d %H:%M')

        vehicules_disponibles = Vehicule.objects.filter(
            zone=lieu_depart.zone,
            active_test=True,
            date_debut_service__lt=date_heure_debut
        ).exclude(
            Q(reservation__date_heure_debut__lt=date_heure_fin) &
            Q(reservation__date_heure_fin__gt=date_heure_debut) &
            Q(reservation__status='confirmee')
        ).distinct()

        return vehicules_disponibles

    except ObjectDoesNotExist as e:
        print(f"Erreur: {e}")
        return []
def rechercher_tarifs(lieu_depart_id, lieu_retour_id, date_depart, heure_depart, date_retour, heure_retour):

    date_depart = datetime.strptime(date_depart, "%Y-%m-%d").date()
    date_retour = datetime.strptime(date_retour, "%Y-%m-%d").date()

    total_days = (date_retour - date_depart).days

    # 🔴 CHANGEMENT IMPORTANT ICI : on accepte tout tarif dont AU MOINS UN intervalle chevauche la période
    tarifs = Tarifs.objects.filter(
        Q(nbr_de__lte=total_days) & Q(nbr_au__gte=total_days) & (
            Q(date_depart_one__lte=date_retour, date_fin_one__gte=date_depart) |
            Q(date_depart_two__lte=date_retour, date_fin_two__gte=date_depart) |
            Q(date_depart_three__lte=date_retour, date_fin_three__gte=date_depart) |
            Q(date_depart_four__lte=date_retour, date_fin_four__gte=date_depart)
        )
    )

    resultats = []

    for record in tarifs:
        total = 0
        prix_unitaire = 0

        # Tous les intervalles possibles
        intervalles = [
            (record.date_depart_one, record.date_fin_one),
            (record.date_depart_two, record.date_fin_two),
            (record.date_depart_three, record.date_fin_three),
            (record.date_depart_four, record.date_fin_four),
        ]

        # 🔁 Calcul du total en fonction des jours dans chaque intervalle
        for start, end in intervalles:
            if start and end:
                # Chevauchement ?
                if date_depart <= end and date_retour >= start:
                    overlap_start = max(date_depart, start)
                    overlap_end = min(date_retour, end)
                    overlap_days = (overlap_end - overlap_start).days

                    if overlap_days > 0:
                        total += overlap_days * record.prix
                        prix_unitaire = record.prix  # dernier prix appliqué (utile pour les suppléments)

        # Frais de livraison
        frais_livraison = FraisLivraison.objects.filter(depart_id=lieu_depart_id, retour_id=lieu_retour_id)
        for frais in frais_livraison:
            total += frais.montant if frais else 0

        # Supplements
        supplements = Supplement.objects.filter(
            Q(heure_debut__lte=heure_depart, heure_fin__gte=heure_depart) |
            Q(heure_debut__lte=heure_retour, heure_fin__gte=heure_retour)
        )
        for supplement in supplements:
            total += supplement.montant if supplement else 0

            start_hour = float(heure_depart[:2]) + float(heure_depart[3:]) / 60
            end_hour = float(heure_retour[:2]) + float(heure_retour[3:]) / 60
            duration = end_hour - start_hour

            if duration > supplement.reatrd:
                total += (prix_unitaire * supplement.valeur) / 100

        if total > 0 and total_days > 0:
            prix_par_jour = total / total_days
            resultats.append({
                "modele_id": record.modele.id,
                "total": total,
                "prix": prix_par_jour
            })
    
    return resultats

def check_client(id):
    try:
        client_id=ListeClient.objects.filter(id=id).first()
        if client_id :
            if client_id.risque == "eleve":
                return {"message":"negatif"}
            else :
                return {"message":"positif"}

    except Exception as e:
        return {"message": f"Erreur: {str(e)}"}

def get_available_vehicles(date_depart, heure_depart, date_retour, heure_retour, zone, lieu_depart_id=None, lieu_retour_id=None):
    date_heure_debut = datetime.strptime(f"{date_depart} {heure_depart}", "%Y-%m-%d %H:%M")
    date_heure_fin = datetime.strptime(f"{date_retour} {heure_retour}", "%Y-%m-%d %H:%M")

    buffer_retour_hours = 1  

    if lieu_depart_id and lieu_retour_id:
        try:
            ld = Lieux.objects.filter(id=lieu_depart_id).first()
            lr = Lieux.objects.filter(id=lieu_retour_id).first()

            if ld and lr:
                zone_depart = ld.zone
                zone_retour = lr.zone

                if zone_depart and zone_retour and zone_depart.id != zone_retour.id:
                    buffer_retour_hours = 24

                elif zone_depart and zone_depart.id in [1, 2, 16]:
                    buffer_retour_hours = 1

                elif ld.id == 4 and lr.id == 4:
                    buffer_retour_hours = 1

                else:
                    buffer_retour_hours = 5

        except Exception:
            buffer_retour_hours = 5

    buffer_retour = timedelta(hours=buffer_retour_hours)

    buffer_depart_defaut = timedelta(hours=1)

    date_heure_debut_avec_buffer = date_heure_debut - buffer_depart_defaut
    date_heure_fin_avec_buffer = date_heure_fin + buffer_retour

    reserved_vehicles = Reservation.objects.filter(
        Q(date_heure_debut__lt=date_heure_fin_avec_buffer,
          date_heure_fin__gt=date_heure_debut_avec_buffer),
        etat_reservation__in=["reserve", "loue"],
        status="confirmee"
    ).values_list("vehicule_id", flat=True)

    blocked_vehicles = BlockCar.objects.filter(
        Q(date_from__lte=date_heure_fin.date(), date_to__gte=date_heure_debut.date())
    ).values_list("vehicule_id", flat=True)

    candidates = Vehicule.objects.filter(
        active_test=True,
        date_debut_service__lte=date_heure_debut.date(),
        zone_id=int(zone)
    ).exclude(
        id__in=list(reserved_vehicles) + list(blocked_vehicles)
    ).select_related('modele', 'categorie')

    candidates = list(candidates)

    # PERF : dernière réservation de chaque véhicule en UNE seule requête (avant : 1 requête par véhicule)
    dernieres_res = {}
    if candidates:
        dernieres_qs = Reservation.objects.filter(
            vehicule_id__in=[v.id for v in candidates],
            etat_reservation__in=["reserve", "loue"],
            status="confirmee",
            date_heure_fin__lt=date_heure_debut
        ).select_related(
            'lieu_depart__zone', 'lieu_retour__zone'
        ).order_by('vehicule_id', '-date_heure_fin').distinct('vehicule_id')
        for r in dernieres_qs:
            dernieres_res[r.vehicule_id] = r

    available_vehicles = []

    for vehicle in candidates:
        derniere_res = dernieres_res.get(vehicle.id)

        if not derniere_res:
            available_vehicles.append(vehicle)
            continue

        try:
            ld_res = derniere_res.lieu_depart
            lr_res = derniere_res.lieu_retour

            zone_depart_res = ld_res.zone if ld_res else None
            zone_retour_res = lr_res.zone if lr_res else None

            # La voiture est-elle rendue au MÊME lieu que le nouveau départ ?
            meme_lieu = (
                lr_res is not None
                and lieu_depart_id is not None
                and lr_res.id == int(lieu_depart_id)
            )

            if zone_depart_res and zone_retour_res and zone_depart_res.id != zone_retour_res.id:
                buffer_depart_hours = 24

            elif zone_depart_res and zone_depart_res.id in [1, 2, 16]:
                buffer_depart_hours = 1

            elif (ld_res and ld_res.id == 4) or (lr_res and lr_res.id == 4):
                if int(zone) == 3 and not meme_lieu:
                    buffer_depart_hours = 5
                else:
                    buffer_depart_hours = 1

            else:
                buffer_depart_hours = 5

        except Exception:
            buffer_depart_hours = 5

        buffer_depart = timedelta(hours=buffer_depart_hours)

        if derniere_res.date_heure_fin + buffer_depart <= date_heure_debut:
            available_vehicles.append(vehicle)

    return available_vehicles

def search_option(code, total_days, lieu_depart):
    try:
        option = Options.objects.filter(option_code=code,zone=lieu_depart.zone).first()
        return {
            'name': option.name,
            'name_en': option.name_en,
            'name_ar': option.name_ar,
            'type_tarif': option.type_tarif,
            'prix': option.prix,
            'total': option.prix * total_days if option.type_tarif == 'jour' else option.prix,
            'categorie': option.categorie.id if option.categorie else None,
            'limit': (option.limit_Klm or 0) * total_days,
            'penalite': option.penalite_Klm or 0,
            'caution': option.caution or 0,
            'min_prix' : float(option.min_prix) if option.min_prix is not None else 0
        }
    except Options.DoesNotExist:
        return {'name': None,'name_en':None,'name_ar':None,'type_tarif': None, 'min_prix' :0, 'prix': 0, 'total': 0, 'limit': 0, 'penalite': 0, 'caution': 0, 'categorie': 0}
 
def search_option_DA(code, total_days, lieu_depart):
    try:
        option = Options.objects.filter(option_code=code,zone=lieu_depart.zone).first()
        taux = TauxChange.objects.filter(id=2).first()
        
        if not option or not taux:
            return {'name': None, 'prix': 0, 'total': 0, 'limit': 0, 'penalite': 0, 'caution': 0, 'categorie': 0}
        
        prix = float(option.prix) if option.prix is not None else 0
        montant_taux = float(taux.montant) if taux.montant is not None else 0
        limit_Klm = float(option.limit_Klm) if option.limit_Klm is not None else 0
        penalite_Klm = float(option.penalite_Klm) if option.penalite_Klm is not None else 0
        caution = float(option.caution) if option.caution is not None else 0
        min_prix = float(option.min_prix) if option.min_prix is not None else 0

        return {
            'name': option.name,
            'name_en': option.name_en,
            'name_ar': option.name_ar,
            'type_tarif': option.type_tarif,
            'prix': prix * montant_taux,
            'total': prix * float(total_days) * montant_taux if option.type_tarif == 'jour' else prix * montant_taux,
            'categorie': option.categorie.id if option.categorie else None,
            'limit': limit_Klm * total_days,
            'penalite': penalite_Klm * montant_taux,
            'caution': caution * montant_taux,
            'min_prix': min_prix * montant_taux
        }
    
    except Options.DoesNotExist:
        return {'name': None,'name_en':None,'name_ar':None,'type_tarif': None, 'prix': 0, 'total': 0, 'limit': 0, 'penalite': 0, 'caution': 0, 'categorie': 0,'min_prix':0} 
    
def free_options_f(client_id):
    free_options = []
    if client_id:
        client_status = check_client(client_id)
        client = ListeClient.objects.filter(id=client_id).first()

        if not client:
            return {"message": "Client introuvable"}

        if client_status.get("message") == "negatif":
            return {"message": "Client has a high risk, cannot proceed"}
        elif client_status.get("message") == "positif":
            client_categori_id = client.categorie_client.id
            category_client = CategorieClient.objects.filter(id=client_categori_id).first()
            
            options = [
                category_client.option_one,
                category_client.option_two,
                category_client.option_three,
                category_client.option_four,
                category_client.option_five,
                category_client.option_six,
                category_client.option_seven,
                category_client.option_eight,
                category_client.option_nine,
                category_client.option_ten,
            ]

            option_un = any(opt and "KLM_ILLIMITED" in opt.option_code for opt in options)
            option_deux = any(opt and "ANTICIPE" in opt.option_code for opt in options)
            option_trois= any(opt and "MAX" in opt.option_code for opt in options)
            option_quatre= any(opt and "DRIVER" in opt.option_code for opt in options)
            option_cinq= any(opt and "CARBURANT" in opt.option_code for opt in options)
            option_sixe= any(opt and "S_BEBE_5" in opt.option_code for opt in options)
            option_sept= any(opt and "S_BEBE_13" in opt.option_code for opt in options)
            option_huite= any(opt and "S_BEBE_18" in opt.option_code for opt in options)

            free_options.append({
                "option_one": option_quatre,
                "option_two": option_cinq,
                "option_three": option_sixe,
                "option_four": option_sept,
                "option_five": option_huite,
                "option_six": option_deux,
                "option_seven": option_un,
                "option_eight": option_trois,
                })
        else:
            return client_status

    return free_options


def periode_entierement_couverte(periodes_prix, date_depart, date_retour):
    # Chaque jour de location [date_depart, date_retour[ doit être couvert par au moins une période tarifaire
    jour = date_depart
    while jour < date_retour:
        if not any(debut <= jour <= fin for debut, fin, _ in periodes_prix):
            return False
        jour += timedelta(days=1)
    return True

def _as_utc(dt):
    # Les datetimes lues en base (Odoo) sont en UTC sans fuseau
    return timezone.make_aware(dt, dt_timezone.utc) if timezone.is_naive(dt) else dt.astimezone(dt_timezone.utc)


def promo_dynamique_pourcentage(tarif_dyn, vehicle, debut_utc, fin_utc):
    """Promotion dynamique (remplissage du planning) : la location doit commencer au plus
    borne_sup heures après la fin de la réservation confirmée précédente du véhicule ET finir
    au plus borne_inf heures avant le début de la suivante. Retourne le pourcentage à ajouter (0 sinon)."""
    if not tarif_dyn or not tarif_dyn.active or not tarif_dyn.pourcentage:
        return 0
    precedente = Reservation.objects.filter(
        vehicule=vehicle, status="confirmee", date_heure_fin__lte=debut_utc
    ).order_by('-date_heure_fin').first()
    if not precedente:
        return 0
    suivante = Reservation.objects.filter(
        vehicule=vehicle, status="confirmee", date_heure_debut__gte=fin_utc
    ).order_by('date_heure_debut').first()
    if not suivante:
        return 0
    ecart_avant = (debut_utc - _as_utc(precedente.date_heure_fin)).total_seconds() / 3600
    ecart_apres = (_as_utc(suivante.date_heure_debut) - fin_utc).total_seconds() / 3600
    if ecart_avant <= (tarif_dyn.borne_sup or 0) and ecart_apres <= (tarif_dyn.borne_inf or 0):
        return float(tarif_dyn.pourcentage)
    return 0


def vehicules_promo_dynamique(tarif_dyn, vehicules, debut_utc, fin_utc):
    """Ids des véhicules qui remplissent un trou du planning (même règle que promo_dynamique_pourcentage) :
    une réservation confirmée finit au plus borne_sup heures avant le début ET une autre commence
    au plus borne_inf heures après la fin. 2 requêtes pour tous les véhicules."""
    if not tarif_dyn or not tarif_dyn.active or not tarif_dyn.pourcentage or not vehicules:
        return set()
    ids = [v.id for v in vehicules]
    avant = set(Reservation.objects.filter(
        vehicule_id__in=ids, status="confirmee",
        date_heure_fin__lte=debut_utc,
        date_heure_fin__gte=debut_utc - timedelta(hours=tarif_dyn.borne_sup or 0),
    ).values_list("vehicule_id", flat=True))
    if not avant:
        return set()
    apres = set(Reservation.objects.filter(
        vehicule_id__in=list(avant), status="confirmee",
        date_heure_debut__gte=fin_utc,
        date_heure_debut__lte=fin_utc + timedelta(hours=tarif_dyn.borne_inf or 0),
    ).values_list("vehicule_id", flat=True))
    return avant & apres


def appliquer_promo_dynamique(pourcentage_actuel, pourcentage_dyn, limite):
    """Ajoute la promo dynamique sans dépasser la limite ; ne baisse jamais une réduction existante."""
    pourcentage_actuel = float(pourcentage_actuel or 0)
    if pourcentage_dyn <= 0 or limite is None or pourcentage_actuel >= limite:
        return pourcentage_actuel
    return min(pourcentage_actuel + pourcentage_dyn, float(limite))


def search_result_vehicule(lieu_depart_id, lieu_retour_id, date_depart, heure_depart, date_retour, heure_retour, client_id, prime_code, country_code, vehicule_id_force=None, ignorer_solde=False):
    # PERF : cache des options pour CETTE recherche (même code + mêmes jours + même zone = même résultat)
    # Local à l'appel -> aucun partage entre utilisateurs simultanés.
    _cache_options = {}
    def search_option_DA_cache(code, total_days, lieu_depart):
        cle = ('DA', code, total_days, lieu_depart.zone_id if lieu_depart is not None else None)
        if cle not in _cache_options:
            _cache_options[cle] = search_option_DA(code, total_days, lieu_depart)
        return dict(_cache_options[cle])
    def search_option_cache(code, total_days, lieu_depart):
        cle = ('EUR', code, total_days, lieu_depart.zone_id if lieu_depart is not None else None)
        if cle not in _cache_options:
            _cache_options[cle] = search_option(code, total_days, lieu_depart)
        return dict(_cache_options[cle])

    try:
        date_depart = datetime.strptime(date_depart, "%Y-%m-%d").date()
        date_retour = datetime.strptime(date_retour, "%Y-%m-%d").date()
        today = datetime.today().date()
    except ValueError:
        return {"message": "Invalid date format"}
    taux = TauxChange.objects.filter(id=2).first()
    taux_change = taux.montant
    if taux_change and taux_change is not None :
       taux_change = float(taux_change)
    else : 
        return{"message": "taux de change introuvable"} 
    
    if date_retour < date_depart:
        return {"message": "Return date cannot be before departure date"}

    total_days = (date_retour - date_depart).days
    if not total_days or total_days < 3:
        return {"message": "Lieu de départ introuvable"}

    lieu_depart = Lieux.objects.filter(id=lieu_depart_id).first()
    if not lieu_depart:
        return {"message": "Lieu de départ introuvable"}

    zone_id = lieu_depart.zone.id if lieu_depart.zone else None
    if not zone_id:
        return {"message": "Zone introuvable pour ce lieu de départ"}

    return_place = Lieux.objects.filter(id=lieu_retour_id).first()

    hors_zone = False
    hors_ville = False

    if return_place.zone != lieu_depart.zone:
        hors_zone = True
    elif return_place.zone == lieu_depart.zone and  lieu_depart.zone.id == 3 and  (lieu_depart.id != 4 or return_place.id != 4):
        hors_ville = True
    else:
        hors_zone = False
        hors_ville = False



    result = []
    client_pr = 0 
    client_sold = 0
    total = 0
    total_red = 0
    prix_unitaire = 0
    prix_unitaire_red = 0
    prix_jour = 0
    total_primary = 0
    montant_promotion = 0
    montant_code_prime = 0
    is_promo = False
    is_solde =False
    is_prime = False
    is_parrainage = False

    promotions = Promotion.objects.filter(
        debut_visibilite__lte=today,
        fin_visibilite__gte=today,
        date_debut__lte=date_retour, 
        date_fin__gte=date_depart,    
        active_passive=True
    ).first()
    if promotions and promotions.zone_one != lieu_depart.zone and promotions.zone_three != lieu_depart.zone and promotions.zone_two != lieu_depart.zone:
        promotions_records = Promotion.objects.filter(
                debut_visibilite__lte=today,
                fin_visibilite__gte=today,
                date_debut__lte=date_retour, 
                date_fin__gte=date_depart,    
                active_passive=True
            )
        for promo in promotions_records :
            if promotions.zone_one != lieu_depart.zone and promotions.zone_three != lieu_depart.zone and promotions.zone_two != lieu_depart.zone:
                promotions = promo

    promotion_name = promotions.name if promotions is not None else None

    # Promotion dynamique : paramètres + dates de recherche (heure locale -> UTC)
    tarif_dyn = TarifsDynamique.objects.filter(active=True).order_by('id').first()
    recherche_debut_utc = timezone.make_aware(
        datetime.strptime(f"{date_depart} {heure_depart}", "%Y-%m-%d %H:%M")).astimezone(dt_timezone.utc)
    recherche_fin_utc = timezone.make_aware(
        datetime.strptime(f"{date_retour} {heure_retour}", "%Y-%m-%d %H:%M")).astimezone(dt_timezone.utc)
    promotion_value = 0
    model_one = None
    model_two = None
    model_three = None
    model_four = None
    model_five = None

    if promotions:
        debut_chevauchement = max(promotions.date_debut, date_depart)
        fin_chevauchement = min(promotions.date_fin, date_retour)
        
        jours_promo = (fin_chevauchement - debut_chevauchement).days
        
        promotion_base = promotions.reduction
        
        if jours_promo >= total_days:
            promotion_proportionnelle = promotion_base
        elif total_days > 0:
            promotion_proportionnelle = (promotion_base * jours_promo) / total_days
        else:
            promotion_proportionnelle = 0
        
        if promotions.tout_modele == "oui" and promotions.tout_zone == "oui":
            promotion_value = promotion_proportionnelle
        elif promotions.tout_modele == "oui" and promotions.tout_zone == "non":
            if lieu_depart.zone == promotions.zone_one or lieu_depart.zone == promotions.zone_two or lieu_depart.zone == promotions.zone_three :
                promotion_value = promotion_proportionnelle
            else :
                promotion_value = 0
        elif (promotions.tout_modele == "non" or promotions.tout_modele == "aleatoire") and promotions.tout_zone == "oui":
            promotion_value = promotion_proportionnelle
            if promotions.model_one :
                model_one = promotions.model_one
            else :
                model_one = None
            if promotions.model_two :
                model_two = promotions.model_two
            else :
                model_two = None
            if promotions.model_three :
                model_three = promotions.model_three
            else :
                model_three = None
            if promotions.model_four :
                model_four = promotions.model_four
            else :
                model_four = None
            if promotions.model_five :
                model_five = promotions.model_five
            else :
                model_five = None
        elif (promotions.tout_modele == "non" or promotions.tout_modele == "aleatoire") and promotions.tout_zone == "non":
            if lieu_depart.zone == promotions.zone_one :
                promotion_value = promotion_proportionnelle
                if promotions.model_one :
                    model_one = promotions.model_one
                else :
                    model_one = None
                if promotions.model_two :
                    model_two = promotions.model_two
                else :
                    model_two = None
                if promotions.model_three :
                    model_three = promotions.model_three
                else :
                    model_three = None
                if promotions.model_four :
                    model_four = promotions.model_four
                else :
                    model_four = None
                if promotions.model_five :
                    model_five = promotions.model_five
                else :
                    model_five = None
            elif lieu_depart.zone == promotions.zone_two :
                promotion_value = promotion_proportionnelle
                if promotions.model_one :
                    model_one = promotions.model_one
                else :
                    model_one = None
                if promotions.model_two :
                    model_two = promotions.model_two
                else :
                    model_two = None
                if promotions.model_three :
                    model_three = promotions.model_three
                else :
                    model_three = None
                if promotions.model_four :
                    model_four = promotions.model_four
                else :
                    model_four = None
                if promotions.model_five :
                    model_five = promotions.model_five
                else :
                    model_five = None
            elif lieu_depart.zone == promotions.zone_three :
                promotion_value = promotion_proportionnelle
                if promotions.model_one :
                    model_one = promotions.model_one
                else :
                    model_one = None
                if promotions.model_two :
                    model_two = promotions.model_two
                else :
                    model_two = None
                if promotions.model_three :
                    model_three = promotions.model_three
                else :
                    model_three = None
                if promotions.model_four :
                    model_four = promotions.model_four
                else :
                    model_four = None
                if promotions.model_five :
                    model_five = promotions.model_five
                else :
                    model_five = None
            else :
                promotion_value = 0

    # Promotion par catégorie client : si la promo ne s'applique pas à toutes les catégories,
    # le client (client_id envoyé par le front) doit avoir une catégorie parmi categorie_one..four.
    # Sans client_id, la promo ne s'applique pas.
    if promotions and promotions.tout_categorie == "non":
        client_categorie_promo = None
        if client_id :
            client_promo = ListeClient.objects.filter(id=client_id).first()
            if client_promo and client_promo.categorie_client :
                client_categorie_promo = client_promo.categorie_client
            else :
                client_categorie_promo = None
        else :
            client_categorie_promo = None

        if client_categorie_promo is not None and (client_categorie_promo == promotions.categorie_one or client_categorie_promo == promotions.categorie_two or client_categorie_promo == promotions.categorie_three or client_categorie_promo == promotions.categorie_four):
            promotion_value = promotion_value
        else :
            promotion_value = 0

    # ── Meilleure promo par véhicule ──
    # On garde toutes les promos actives qui s'appliquent à la zone et à la catégorie du client,
    # puis dans la boucle véhicules on prend la plus haute qui concerne le modèle du véhicule.
    client_categorie_best = None
    if client_id :
        client_best = ListeClient.objects.filter(id=client_id).first()
        if client_best and client_best.categorie_client :
            client_categorie_best = client_best.categorie_client
        else :
            client_categorie_best = None
    else :
        client_categorie_best = None

    promos_candidates = []
    promos_actives = Promotion.objects.filter(
        debut_visibilite__lte=today,
        fin_visibilite__gte=today,
        date_debut__lte=date_retour,
        date_fin__gte=date_depart,
        active_passive=True
    ).select_related(
        'zone_one', 'zone_two', 'zone_three',
        'categorie_one', 'categorie_two', 'categorie_three', 'categorie_four',
        'model_one', 'model_two', 'model_three', 'model_four', 'model_five',
    )  # PERF : évite 1 requête par champ et par promo
    for promo_c in promos_actives :
        # Zone
        if promo_c.tout_zone == "oui":
            zone_ok = True
        elif lieu_depart.zone == promo_c.zone_one or lieu_depart.zone == promo_c.zone_two or lieu_depart.zone == promo_c.zone_three :
            zone_ok = True
        else :
            zone_ok = False

        # Catégorie client (sans client_id : pas de promo réservée à des catégories)
        if promo_c.tout_categorie == "oui":
            categorie_ok = True
        elif client_categorie_best is not None and (client_categorie_best == promo_c.categorie_one or client_categorie_best == promo_c.categorie_two or client_categorie_best == promo_c.categorie_three or client_categorie_best == promo_c.categorie_four):
            categorie_ok = True
        else :
            categorie_ok = False

        if not zone_ok or not categorie_ok :
            continue

        # Réduction de la promo (la moyenne jour par jour est calculée par véhicule)
        value_c = promo_c.reduction if promo_c.reduction else 0

        if value_c <= 0 :
            continue

        # Modèles : None = tous les modèles
        if promo_c.tout_modele == "oui":
            models_c = None
        else :
            models_c = [m.id for m in (promo_c.model_one, promo_c.model_two, promo_c.model_three, promo_c.model_four, promo_c.model_five) if m is not None]

        promos_candidates.append({
            "promo": promo_c,
            "value": value_c,
            "models": models_c,
            "date_debut": promo_c.date_debut,
            "date_fin": promo_c.date_fin,
        })

    date_annulation = None
    annulation = ConditionAnnulation.objects.filter(id=1).first()
    if annulation:
        periode = Periode.objects.filter(
            saison=annulation.haute_saison, 
            date_debut__lt=date_depart, 
            date_fin__gt=date_retour  
        ).first() 
        if periode:
            jr_avant = annulation.haute_montant
            if isinstance(jr_avant, int) and jr_avant > 0:
                date_annulation = date_depart - timedelta(days=jr_avant) 
            else:
                date_annulation = None
        else:
            jr_avant = None
            date_annulation = None
        if not periode:
            periode = Periode.objects.filter(
                saison=annulation.basse_saison, 
                date_debut__lt=date_depart, 
                date_fin__gt=date_retour  
            ).first()  
            if periode:
                jr_avant = annulation.basse_montant
                if isinstance(jr_avant, int) and jr_avant > 0:
                    date_annulation = date_depart - timedelta(days=jr_avant) 
                else:
                    date_annulation = None
            else:
                jr_avant = None
                date_annulation = None
        
    else:
        jr_avant = None
        date_annulation = None
    
    # Options gratuites selon la catégorie du client (free_options_f) -> affichées OFFERT dans le recap
    free_options_recap = free_options_f(client_id) if client_id else []
    if free_options_recap and isinstance(free_options_recap, list):
        free_options_recap = free_options_recap[0]
    else:
        free_options_recap = {}

    option_gratuite_deuxieme_conducteur = free_options_recap.get("option_one") == True
    option_gratuite_plein_carburant = free_options_recap.get("option_two") == True
    option_gratuite_siege_bebe_5 = free_options_recap.get("option_three") == True
    option_gratuite_siege_bebe_13 = free_options_recap.get("option_four") == True
    option_gratuite_siege_bebe_18 = free_options_recap.get("option_five") == True
    option_gratuite_paiement = free_options_recap.get("option_six") == True
    option_gratuite_klm_illimite = free_options_recap.get("option_seven") == True
    option_gratuite_protection_maximale = free_options_recap.get("option_eight") == True

    client = None

    if country_code == "DZ":
        if client_id :
            client_status = check_client(client_id)  
            client = ListeClient.objects.filter(id=client_id).first()          
            if not client:
                return {"message": "Client introuvable"}
            
            if client_status.get("message") == "negatif":
                return {"message": "Client has a high risk, cannot proceed"}
            elif client_status.get("message") == "positif":
                client_pr = client.reduction if client.reduction is not None else 0
                client_sold = float(client.solde) * taux_change if client.solde is not None else 0

            else:
                return client_status 
        prime_red = 0
        if prime_code and not client_id:
            parent_client = ListeClient.objects.filter(code_prime=prime_code).first() 
            if parent_client :
                resa_client = Reservation.objects.filter(client=parent_client).first()
                if resa_client:
                    parent_sold = SoldeParrainage.objects.filter(name="Solde Parrainage").first()
                    prime_red = float(parent_sold.parrain_solde) * taux_change if parent_sold.parrain_solde is not None else 0
                else : 
                    prime_red = 0

        # Changement de véhicule (back-office) : pas de solde client, prix calculé pour un seul véhicule
        if ignorer_solde:
            client_sold = 0
        available_vehicles = get_available_vehicles(date_depart, heure_depart, date_retour, heure_retour, zone_id, lieu_depart_id, lieu_retour_id)
        if vehicule_id_force:
            available_vehicles = list(Vehicule.objects.filter(id=vehicule_id_force).select_related('modele', 'categorie'))
        # Promotion dynamique : pour chaque modèle, proposer en priorité un véhicule qui remplit un trou du planning
        vehicules_trou = vehicules_promo_dynamique(tarif_dyn, available_vehicles, recherche_debut_utc, recherche_fin_utc)
        available_vehicles = sorted(available_vehicles, key=lambda v: v.id not in vehicules_trou)
        lieu_depart_obj = Lieux.objects.filter(id=lieu_depart_id).first()

        frais_livraison = FraisLivraison.objects.filter(depart_id=lieu_depart_id, retour_id=lieu_retour_id) 
        if frais_livraison :
            for frais in frais_livraison:
                total += float(frais.montant) * taux_change if frais else 0
        else :
             # cas indirect : on cherche un chemin via escales
            trajets = list(FraisLivraison.objects.all().values('depart_id', 'retour_id', 'montant'))
            chemins_possibles = [(lieu_depart_id, 0, set())]  # (position, total, lieux_visités)

            meilleur_cout = None

            while chemins_possibles:
                pos, cout, visites = chemins_possibles.pop()
                visites = visites | {pos}

                for t in trajets:
                    if t['depart_id'] == pos and t['retour_id'] not in visites:
                        nouveau_cout = cout + (t['montant'] or 0)
                        if t['retour_id'] == lieu_retour_id:
                            if meilleur_cout is None or nouveau_cout < meilleur_cout:
                                meilleur_cout = nouveau_cout
                        else:
                            chemins_possibles.append((t['retour_id'], nouveau_cout, visites))

            total += (meilleur_cout or 0) * taux_change

        supplements_one = Supplement.objects.filter(
            Q(heure_debut__lte=heure_depart, heure_fin__gte=heure_depart) 
        ).first()

        total += float(supplements_one.montant) * taux_change if supplements_one else 0

        supplements_two = Supplement.objects.filter(
            Q(heure_debut__lte=heure_retour, heure_fin__gte=heure_retour)
        ).first()
        total += float(supplements_two.montant) * taux_change if supplements_two else 0

        frais_dossier = search_option_DA_cache("FRAIS_DOSSIER", total_days, lieu_depart)
        total += frais_dossier["total"] 

        paiement_anticipe = search_option_DA_cache("P_ANTICIPE", total_days, lieu_depart)
        opt_payment_name = paiement_anticipe["name"]
        opt_payment_name_en = paiement_anticipe["name_en"]
        opt_payment_name_ar = paiement_anticipe["name_ar"]
        opt_payment_type_tarif = paiement_anticipe["type_tarif"]
        opt_payment_unit = paiement_anticipe["prix"]
        opt_payment_total = paiement_anticipe["total"]

        if client and client.categorie_client:
            recap_categorie_client = {
                "id": client.categorie_client.id,
                "name": client.categorie_client.name,
            }
        else:
            recap_categorie_client = None

        if opt_payment_total and not option_gratuite_paiement:
            type_de_paiement_total = opt_payment_total
            type_de_paiement_color = "black"
            type_de_paiement_badge = None
        else:
            type_de_paiement_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            type_de_paiement_color = "green"
            type_de_paiement_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        type_de_paiement = {
            "name": {
                "fr": opt_payment_name,
                "en": opt_payment_name_en,
                "ar": opt_payment_name_ar,
            },
            "total": type_de_paiement_total,
            "color": type_de_paiement_color,
            "badge": type_de_paiement_badge,
        }

        vip_limit = search_option_DA_cache("KLM_ILLIMITED", total_days, lieu_depart)
        vip_limit_value = vip_limit["limit"]

        klm_illimite = search_option_DA_cache("KLM_ILLIMITED", total_days, lieu_depart)
        opt_klm_name = klm_illimite["name"]
        opt_klm_name_en = klm_illimite["name_en"]
        opt_klm_name_ar = klm_illimite["name_ar"]
        opt_klm_type_tarif = klm_illimite["type_tarif"]
        opt_klm_unit = klm_illimite["prix"]
        opt_klm_total = klm_illimite["total"]
        opt_klm_limit = vip_limit_value if client is not None and client.categorie_client.name == "VIP" and client.categorie_client is not None else klm_illimite["limit"]
        opt_klm_penalite = klm_illimite["penalite"]
        
        klm_illimite_b = search_option_DA_cache("KLM_ILLIMITED_B", total_days, lieu_depart)
        opt_klm_b_name = klm_illimite_b["name"]
        opt_klm_b_name_en = klm_illimite_b["name_en"]
        opt_klm_b_name_ar = klm_illimite_b["name_ar"]
        opt_klm_b_type_tarif = klm_illimite_b["type_tarif"]
        opt_klm_b_unit = klm_illimite_b["prix"]
        opt_klm_b_total = klm_illimite_b["total"]
        opt_klm_b_limit = vip_limit_value if client is not None and client.categorie_client.name == "VIP" and client.categorie_client is not None else klm_illimite_b["limit"]
        opt_klm_b_penalite = klm_illimite_b["penalite"]

        klm_illimite_c = search_option_DA_cache("KLM_ILLIMITED_C", total_days, lieu_depart)
        opt_klm_c_name = klm_illimite_c["name"]
        opt_klm_c_name_en = klm_illimite_c["name_en"]
        opt_klm_c_name_ar = klm_illimite_c["name_ar"]
        opt_klm_c_type_tarif = klm_illimite_c["type_tarif"]
        opt_klm_c_unit = klm_illimite_c["prix"]
        opt_klm_c_total = klm_illimite_c["total"]
        opt_klm_c_limit =  vip_limit_value if client is not None and client.categorie_client.name == "VIP" and client.categorie_client is not None else klm_illimite_c["limit"] 
        opt_klm_c_penalite = klm_illimite_c["penalite"]

        nd_driver = search_option_DA_cache("ND_DRIVER", total_days, lieu_depart)
        opt_nd_driver_name = nd_driver["name"]
        opt_nd_driver_name_en = nd_driver["name_en"]
        opt_nd_driver_name_ar = nd_driver["name_ar"]
        opt_nd_driver_type_tarif = nd_driver["type_tarif"]
        opt_nd_driver_unit = nd_driver["prix"]
        opt_nd_driver_total = nd_driver["total"]

        plein_carburant = search_option_DA_cache("P_CARBURANT", total_days, lieu_depart)
        opt_carburant_name = plein_carburant["name"]
        opt_carburant_name_en = plein_carburant["name_en"]
        opt_carburant_name_ar = plein_carburant["name_ar"]
        opt_carburant_type_tarif = plein_carburant["type_tarif"]
        opt_carburant_unit = plein_carburant["prix"]
        opt_carburant_total = plein_carburant["total"]

        siege_a = search_option_DA_cache("S_BEBE_5", total_days, lieu_depart)
        opt_siege_a_name = siege_a["name"]
        opt_siege_a_name_en = siege_a["name_en"]
        opt_siege_a_name_ar = siege_a["name_ar"]
        opt_siege_a_type_tarif = siege_a["type_tarif"]
        opt_siege_a_unit = siege_a["prix"]
        opt_siege_a_total = siege_a["total"]

        siege_b = search_option_DA_cache("S_BEBE_13", total_days, lieu_depart)
        opt_siege_b_name = siege_b["name"]
        opt_siege_b_name_en = siege_b["name_en"]
        opt_siege_b_name_ar = siege_b["name_ar"]
        opt_siege_b_type_tarif = siege_b["type_tarif"]
        opt_siege_b_unit = siege_b["prix"]
        opt_siege_b_total = siege_b["total"]

        siege_c = search_option_DA_cache("S_BEBE_18", total_days, lieu_depart)
        opt_siege_c_name = siege_c["name"]
        opt_siege_c_name_en = siege_c["name_en"]
        opt_siege_c_name_ar = siege_c["name_ar"]
        opt_siege_c_type_tarif = siege_c["type_tarif"]
        opt_siege_c_unit = siege_c["prix"]
        opt_siege_c_total = siege_c["total"]

        if opt_carburant_total and not option_gratuite_plein_carburant:
            recap_plein_carburant_total = opt_carburant_total
            recap_plein_carburant_color = "black"
            recap_plein_carburant_badge = None
        else:
            recap_plein_carburant_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_plein_carburant_color = "green"
            recap_plein_carburant_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_plein_carburant = {
            "name": {
                "fr": opt_carburant_name,
                "en": opt_carburant_name_en,
                "ar": opt_carburant_name_ar,
            },
            "total": recap_plein_carburant_total,
            "color": recap_plein_carburant_color,
            "badge": recap_plein_carburant_badge,
        }

        if opt_klm_total and not option_gratuite_klm_illimite:
            recap_klm_illimite_total = opt_klm_total
            recap_klm_illimite_color = "black"
            recap_klm_illimite_badge = None
        else:
            recap_klm_illimite_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_klm_illimite_color = "green"
            recap_klm_illimite_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_klm_illimite = {
            "name": {
                "fr": opt_klm_name,
                "en": opt_klm_name_en,
                "ar": opt_klm_name_ar,
            },
            "total": recap_klm_illimite_total,
            "color": recap_klm_illimite_color,
            "badge": recap_klm_illimite_badge,
        }

        if opt_klm_b_total and not option_gratuite_klm_illimite:
            recap_klm_illimite_b_total = opt_klm_b_total
            recap_klm_illimite_b_color = "black"
            recap_klm_illimite_b_badge = None
        else:
            recap_klm_illimite_b_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_klm_illimite_b_color = "green"
            recap_klm_illimite_b_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_klm_illimite_b = {
            "name": {
                "fr": opt_klm_b_name,
                "en": opt_klm_b_name_en,
                "ar": opt_klm_b_name_ar,
            },
            "total": recap_klm_illimite_b_total,
            "color": recap_klm_illimite_b_color,
            "badge": recap_klm_illimite_b_badge,
        }

        if opt_klm_c_total and not option_gratuite_klm_illimite:
            recap_klm_illimite_c_total = opt_klm_c_total
            recap_klm_illimite_c_color = "black"
            recap_klm_illimite_c_badge = None
        else:
            recap_klm_illimite_c_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_klm_illimite_c_color = "green"
            recap_klm_illimite_c_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_klm_illimite_c = {
            "name": {
                "fr": opt_klm_c_name,
                "en": opt_klm_c_name_en,
                "ar": opt_klm_c_name_ar,
            },
            "total": recap_klm_illimite_c_total,
            "color": recap_klm_illimite_c_color,
            "badge": recap_klm_illimite_c_badge,
        }

        if opt_nd_driver_total and not option_gratuite_deuxieme_conducteur:
            recap_deuxieme_conducteur_total = opt_nd_driver_total
            recap_deuxieme_conducteur_color = "black"
            recap_deuxieme_conducteur_badge = None
        else:
            recap_deuxieme_conducteur_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_deuxieme_conducteur_color = "green"
            recap_deuxieme_conducteur_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_deuxieme_conducteur = {
            "name": {
                "fr": opt_nd_driver_name,
                "en": opt_nd_driver_name_en,
                "ar": opt_nd_driver_name_ar,
            },
            "total": recap_deuxieme_conducteur_total,
            "color": recap_deuxieme_conducteur_color,
            "badge": recap_deuxieme_conducteur_badge,
        }

        if opt_siege_a_total and not option_gratuite_siege_bebe_5:
            recap_siege_bebe_5_total = opt_siege_a_total
            recap_siege_bebe_5_color = "black"
            recap_siege_bebe_5_badge = None
        else:
            recap_siege_bebe_5_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_siege_bebe_5_color = "green"
            recap_siege_bebe_5_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_siege_bebe_5 = {
            "name": {
                "fr": opt_siege_a_name,
                "en": opt_siege_a_name_en,
                "ar": opt_siege_a_name_ar,
            },
            "total": recap_siege_bebe_5_total,
            "color": recap_siege_bebe_5_color,
            "badge": recap_siege_bebe_5_badge,
        }

        if opt_siege_b_total and not option_gratuite_siege_bebe_13:
            recap_siege_bebe_13_total = opt_siege_b_total
            recap_siege_bebe_13_color = "black"
            recap_siege_bebe_13_badge = None
        else:
            recap_siege_bebe_13_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_siege_bebe_13_color = "green"
            recap_siege_bebe_13_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_siege_bebe_13 = {
            "name": {
                "fr": opt_siege_b_name,
                "en": opt_siege_b_name_en,
                "ar": opt_siege_b_name_ar,
            },
            "total": recap_siege_bebe_13_total,
            "color": recap_siege_bebe_13_color,
            "badge": recap_siege_bebe_13_badge,
        }

        if opt_siege_c_total and not option_gratuite_siege_bebe_18:
            recap_siege_bebe_18_total = opt_siege_c_total
            recap_siege_bebe_18_color = "black"
            recap_siege_bebe_18_badge = None
        else:
            recap_siege_bebe_18_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_siege_bebe_18_color = "green"
            recap_siege_bebe_18_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_siege_bebe_18 = {
            "name": {
                "fr": opt_siege_c_name,
                "en": opt_siege_c_name_en,
                "ar": opt_siege_c_name_ar,
            },
            "total": recap_siege_bebe_18_total,
            "color": recap_siege_bebe_18_color,
            "badge": recap_siege_bebe_18_badge,
        }
    
        base_a = search_option_DA_cache("BASE_P_1", total_days, lieu_depart)
        base_a_name = base_a["name"]
        base_a_name_en = base_a["name_en"]
        base_a_name_ar = base_a["name_ar"]
        base_a_type_tarif = base_a["type_tarif"]
        base_a_unit = base_a["prix"]
        base_a_total = base_a["total"]
        base_a_category = base_a["categorie"]
        base_a_caution = base_a["caution"]

        base_b = search_option_DA_cache("BASE_P_2", total_days, lieu_depart)
        base_b_name = base_b["name"]
        base_b_name_en = base_b["name_en"]
        base_b_name_ar = base_b["name_ar"]
        base_b_type_tarif = base_b["type_tarif"]
        base_b_unit = base_b["prix"]
        base_b_total = base_b["total"]
        base_b_category = base_b["categorie"]
        base_b_caution = base_b["caution"]

        base_c = search_option_DA_cache("BASE_P_3", total_days, lieu_depart)
        base_c_name = base_c["name"]
        base_c_name_en = base_c["name_en"]
        base_c_name_ar = base_c["name_ar"]
        base_c_type_tarif = base_c["type_tarif"]
        base_c_unit = base_c["prix"]
        base_c_total = base_c["total"]
        base_c_category = base_c["categorie"]
        base_c_caution = base_c["caution"]

        standart_a = search_option_DA_cache("STANDART_P_1", total_days, lieu_depart)
        standart_a_name = standart_a["name"]
        standart_a_name_en = standart_a["name_en"]
        standart_a_name_ar = standart_a["name_ar"]
        standart_a_type_tarif = standart_a["type_tarif"]
        standart_a_unit = standart_a["prix"]
        standart_a_total = standart_a["total"]
        standart_a_caution = standart_a["caution"]

        standart_b = search_option_DA_cache("STANDART_P_2", total_days, lieu_depart)
        standart_b_name = standart_b["name"]
        standart_b_name_en = standart_b["name_en"]
        standart_b_name_ar = standart_b["name_ar"]
        standart_b_type_tarif = standart_b["type_tarif"]
        standart_b_unit = standart_b["prix"]
        standart_b_total = standart_b["total"]
        standart_b_caution = standart_b["caution"]

        standart_c = search_option_DA_cache("STANDART_P_3", total_days, lieu_depart)
        standart_c_name = standart_c["name"]
        standart_c_name_en = standart_c["name_en"]
        standart_c_name_ar = standart_c["name_ar"]
        standart_c_type_tarif = standart_c["type_tarif"]
        standart_c_unit = standart_c["prix"]
        standart_c_total = standart_c["total"]
        standart_c_caution = standart_c["caution"]

        max_a = search_option_DA_cache("MAX_P_1", total_days, lieu_depart)
        max_a_name = max_a["name"]
        max_a_name_en = max_a["name_en"]
        max_a_name_ar = max_a["name_ar"]
        max_a_type_tarif = max_a["type_tarif"]
        max_a_unit = max_a["prix"] if max_a["total"] > max_a["min_prix"] else max_a["min_prix"] / total_days
        max_a_total = max_a["total"] if max_a["total"] > max_a["min_prix"] else max_a["min_prix"]
        max_a_caution = max_a["caution"] 

        max_b = search_option_DA_cache("MAX_P_2", total_days, lieu_depart)
        max_b_name = max_b["name"]
        max_b_name_en = max_b["name_en"]
        max_b_name_ar = max_b["name_ar"]
        max_b_type_tarif = max_b["type_tarif"]
        max_b_unit = max_b["prix"] if max_b["total"] > max_b["min_prix"] else max_b["min_prix"] / total_days
        max_b_total = max_b["total"] if max_b["total"] > max_b["min_prix"] else max_b["min_prix"]
        max_b_caution = max_b["caution"]

        max_c = search_option_DA_cache("MAX_P_3", total_days, lieu_depart)
        max_c_name = max_c["name"]
        max_c_name_en = max_c["name_en"]
        max_c_name_ar = max_c["name_ar"]
        max_c_type_tarif = max_c["type_tarif"]
        max_c_unit = max_c["prix"] if max_c["total"] > max_c["min_prix"] else max_c["min_prix"] / total_days
        max_c_total = max_c["total"] if max_c["total"] > max_c["min_prix"] else max_c["min_prix"]
        max_c_caution = max_c["caution"]

        # Protection basique (option_code BASE_P_1) : toujours son total, sans catégorie client
        recap_protection_basique_a_total = base_a_total

        if recap_protection_basique_a_total:
            recap_protection_basique_a_color = "black"
        else:
            recap_protection_basique_a_color = "green"
        recap_protection_basique_a_badge = None

        recap_protection_basique_a = {
            "name": {
                "fr": f"Protection {base_a_name}",
                "en": f"Protection {base_a_name_en}",
                "ar": f"حماية {base_a_name_ar}",
            },
            "total": recap_protection_basique_a_total,
            "color": recap_protection_basique_a_color,
            "badge": recap_protection_basique_a_badge,
        }

        # Protection basique (option_code BASE_P_2) : toujours son total, sans catégorie client
        recap_protection_basique_b_total = base_b_total

        if recap_protection_basique_b_total:
            recap_protection_basique_b_color = "black"
        else:
            recap_protection_basique_b_color = "green"
        recap_protection_basique_b_badge = None

        recap_protection_basique_b = {
            "name": {
                "fr": f"Protection {base_b_name}",
                "en": f"Protection {base_b_name_en}",
                "ar": f"حماية {base_b_name_ar}",
            },
            "total": recap_protection_basique_b_total,
            "color": recap_protection_basique_b_color,
            "badge": recap_protection_basique_b_badge,
        }

        # Protection basique (option_code BASE_P_3) : toujours son total, sans catégorie client
        recap_protection_basique_c_total = base_c_total

        if recap_protection_basique_c_total:
            recap_protection_basique_c_color = "black"
        else:
            recap_protection_basique_c_color = "green"
        recap_protection_basique_c_badge = None

        recap_protection_basique_c = {
            "name": {
                "fr": f"Protection {base_c_name}",
                "en": f"Protection {base_c_name_en}",
                "ar": f"حماية {base_c_name_ar}",
            },
            "total": recap_protection_basique_c_total,
            "color": recap_protection_basique_c_color,
            "badge": recap_protection_basique_c_badge,
        }

        if standart_a_total:
            recap_protection_standard_a_total = standart_a_total
            recap_protection_standard_a_color = "black"
            recap_protection_standard_a_badge = None
        else:
            recap_protection_standard_a_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_standard_a_color = "green"
            recap_protection_standard_a_badge = None

        recap_protection_standard_a = {
            "name": {
                "fr": f"Protection {standart_a_name}",
                "en": f"Protection {standart_a_name_en}",
                "ar": f"حماية {standart_a_name_ar}",
            },
            "total": recap_protection_standard_a_total,
            "color": recap_protection_standard_a_color,
            "badge": recap_protection_standard_a_badge,
        }

        if standart_b_total:
            recap_protection_standard_b_total = standart_b_total
            recap_protection_standard_b_color = "black"
            recap_protection_standard_b_badge = None
        else:
            recap_protection_standard_b_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_standard_b_color = "green"
            recap_protection_standard_b_badge = None

        recap_protection_standard_b = {
            "name": {
                "fr": f"Protection {standart_b_name}",
                "en": f"Protection {standart_b_name_en}",
                "ar": f"حماية {standart_b_name_ar}",
            },
            "total": recap_protection_standard_b_total,
            "color": recap_protection_standard_b_color,
            "badge": recap_protection_standard_b_badge,
        }

        if standart_c_total:
            recap_protection_standard_c_total = standart_c_total
            recap_protection_standard_c_color = "black"
            recap_protection_standard_c_badge = None
        else:
            recap_protection_standard_c_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_standard_c_color = "green"
            recap_protection_standard_c_badge = None

        recap_protection_standard_c = {
            "name": {
                "fr": f"Protection {standart_c_name}",
                "en": f"Protection {standart_c_name_en}",
                "ar": f"حماية {standart_c_name_ar}",
            },
            "total": recap_protection_standard_c_total,
            "color": recap_protection_standard_c_color,
            "badge": recap_protection_standard_c_badge,
        }

        if max_a_total and not option_gratuite_protection_maximale:
            recap_protection_maximale_a_total = max_a_total
            recap_protection_maximale_a_color = "black"
            recap_protection_maximale_a_badge = None
        else:
            recap_protection_maximale_a_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_maximale_a_color = "green"
            recap_protection_maximale_a_badge = None

        recap_protection_maximale_a = {
            "name": {
                "fr": f"Protection {max_a_name}",
                "en": f"Protection {max_a_name_en}",
                "ar": f"حماية {max_a_name_ar}",
            },
            "total": recap_protection_maximale_a_total,
            "color": recap_protection_maximale_a_color,
            "badge": recap_protection_maximale_a_badge,
        }

        if max_b_total and not option_gratuite_protection_maximale:
            recap_protection_maximale_b_total = max_b_total
            recap_protection_maximale_b_color = "black"
            recap_protection_maximale_b_badge = None
        else:
            recap_protection_maximale_b_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_maximale_b_color = "green"
            recap_protection_maximale_b_badge = None

        recap_protection_maximale_b = {
            "name": {
                "fr": f"Protection {max_b_name}",
                "en": f"Protection {max_b_name_en}",
                "ar": f"حماية {max_b_name_ar}",
            },
            "total": recap_protection_maximale_b_total,
            "color": recap_protection_maximale_b_color,
            "badge": recap_protection_maximale_b_badge,
        }

        if max_c_total and not option_gratuite_protection_maximale:
            recap_protection_maximale_c_total = max_c_total
            recap_protection_maximale_c_color = "black"
            recap_protection_maximale_c_badge = None
        else:
            recap_protection_maximale_c_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_maximale_c_color = "green"
            recap_protection_maximale_c_badge = None

        recap_protection_maximale_c = {
            "name": {
                "fr": f"Protection {max_c_name}",
                "en": f"Protection {max_c_name_en}",
                "ar": f"حماية {max_c_name_ar}",
            },
            "total": recap_protection_maximale_c_total,
            "color": recap_protection_maximale_c_color,
            "badge": recap_protection_maximale_c_badge,
        }

        modeles_ajoutes = set()
        total_brut = 0

        supplements_valeur_cache = list(Supplement.objects.filter(valeur__gt=0))
        for vehicle in available_vehicles:
            if vehicle.modele.id in modeles_ajoutes:
                continue

            
            tarifs_periodiques = Tarifs.objects.filter(
                modele=vehicle.modele,
                nbr_de__lte=total_days,
                nbr_au__gte=total_days,
                zone=lieu_depart.zone
            ).filter(
                Q(date_depart_one__lte=date_retour, date_fin_one__gte=date_depart) |
                Q(date_depart_two__lte=date_retour, date_fin_two__gte=date_depart) |
                Q(date_depart_three__lte=date_retour, date_fin_three__gte=date_depart) |
                Q(date_depart_four__lte=date_retour, date_fin_four__gte=date_depart)
            )

            # Construire une liste de (date_debut_periode, date_fin_periode, prix) depuis tous les tarifs trouvés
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
                    if debut and fin and debut <= date_retour and fin >= date_depart:
                        periodes_prix.append((debut, fin, t.prix))

            # Pas de tarif pour au moins un jour de la location -> modèle non disponible
            if not periode_entierement_couverte(periodes_prix, date_depart, date_retour):
                continue

            # Calculer le coût total en fonction du chevauchement de chaque période
            cout_total_tarif = 0
            jours_couverts = 0

            for debut, fin, prix in periodes_prix:
                chevauchement_debut = max(debut, date_depart)
                chevauchement_fin = min(fin, date_retour)
                jours = (chevauchement_fin - chevauchement_debut).days
                if jours > 0:
                    jours_couverts += jours
                    cout_total_tarif += jours * float(prix) * taux_change # multiplier par taux_change si DZ

            tarif = len(periodes_prix) > 0  # joue le rôle du "if tarif:"

            if tarif and jours_couverts > 0:
                prix_jour = cout_total_tarif / jours_couverts  # prix moyen pondéré
                total_primary = total
                
                supplements_valeur = supplements_valeur_cache  # PERF : chargé une seule fois avant la boucle
                
                for supplement in supplements_valeur:
                    start_hour = float(heure_depart[:2]) + float(heure_depart[3:])/60
                    end_hour = float(heure_retour[:2]) + float(heure_retour[3:])/60
                    duration = end_hour - start_hour
                    if duration > supplement.reatrd:
                        total_primary += (prix_jour * supplement.valeur) / 100

                total_brut = total_primary + cout_total_tarif 
                prix_unitaire = total_brut / total_days
                # Meilleure promo pour CE véhicule (la plus haute parmi celles qui concernent son modèle)
                # Jour par jour : chaque jour prend la meilleure promo qui le couvre,
                # puis la remise = moyenne des remises sur tous les jours de la location.
                # Un jour i est compté par sa date de fin (date_depart + i + 1).
                meilleure_promo = None
                somme_reduction = 0
                jours_par_promo = {}
                for i in range(total_days):
                    jour = date_depart + timedelta(days=i + 1)
                    promo_jour = None
                    for cand in promos_candidates :
                        if (cand["models"] is None or vehicle.modele.id in cand["models"]) and cand["date_debut"] <= jour <= cand["date_fin"]:
                            if promo_jour is None or cand["value"] > promo_jour["value"]:
                                promo_jour = cand
                    if promo_jour is not None :
                        somme_reduction += promo_jour["value"]
                        jours_par_promo[promo_jour["promo"].id] = jours_par_promo.get(promo_jour["promo"].id, 0) + promo_jour["value"]
                        # Promo principale (nom affiché) = celle qui apporte le plus de remise
                        if meilleure_promo is None or jours_par_promo[promo_jour["promo"].id] > jours_par_promo.get(meilleure_promo["promo"].id, 0):
                            meilleure_promo = promo_jour
                if meilleure_promo is not None and total_days > 0 :
                    promotions = meilleure_promo["promo"]
                    promotion_value = somme_reduction / total_days
                    promotion_name = meilleure_promo["promo"].name
                    model_one = meilleure_promo["promo"].model_one
                    model_two = meilleure_promo["promo"].model_two
                    model_three = meilleure_promo["promo"].model_three
                    model_four = meilleure_promo["promo"].model_four
                    model_five = meilleure_promo["promo"].model_five
                else :
                    promotion_value = 0
                    promotion_name = None
                # La promo s'applique-t-elle à CE véhicule ? (tous modèles ou modèle 1..5)
                model_ids_promo = [m.id for m in (model_one, model_two, model_three, model_four, model_five) if m is not None]
                promo_applicable = bool(promotions) and promotion_value > 0 and (
                    promotions.tout_modele == "oui" or vehicle.modele.id in model_ids_promo
                )

                # Réduction client si la promo ne concerne pas ce véhicule, ou si elle est plus grande que la promo
                if int(client_pr) > 0 and (not promo_applicable or int(client_pr) > promotion_value):
                    promotion = "yes"
                    is_prime = True
                    percentage = client_pr
                    montant_code_prime = prix_jour * client_pr / 100 * total_days
                    montant_promotion = montant_code_prime
                    total_red = total_primary + (((100 - percentage) * prix_jour / 100) * total_days)
                    prix_unitaire_red = total_red / total_days
                elif promo_applicable:
                    promotion = "yes"
                    is_prime = False
                    percentage = promotion_value
                    montant_code_prime = 0
                    montant_promotion = prix_jour * promotion_value / 100 * total_days
                    total_red = total_primary + (((100 - percentage) * prix_jour / 100) * total_days)
                    prix_unitaire_red = total_red / total_days
                else :
                    promotion = "no"
                    is_prime = False
                    percentage = 0
                    montant_promotion = 0
                    montant_code_prime = 0
                    total_red = total_brut
                    prix_unitaire_red = prix_unitaire

                # Promo marquée "code fidélité" dans Odoo : affichée comme Code fidélité (pas le nom de la promo)
                if promotion == "yes" and not is_prime and promotions is not None and promotions.code_fidelite:
                    promo_code_fidelite = True
                else:
                    promo_code_fidelite = False

                # Promotion classique uniquement (sans la promotion dynamique)
                if promotion == "yes" and not is_prime and not promo_code_fidelite:
                    recap_promotion = {
                        "is_promotion": True,
                        "pourcentage": round(float(promotion_value), 2),
                        "valeur": round(float(montant_promotion), 2),
                        "name": {
                            "fr": promotion_name,
                            "en": promotion_name,
                            "ar": promotion_name,
                        },
                        "color": "green",
                        "badge": None,
                    }
                else:
                    recap_promotion = {
                        "is_promotion": False,
                    }

                # Code fidélité : réduction client (sans la promotion dynamique)
                if promotion == "yes" and is_prime:
                    if float(montant_code_prime) > 0:
                        recap_code_fidelite_color = "green"
                    else:
                        recap_code_fidelite_color = "red"

                    recap_code_fidelite = {
                        "is_code_fidelite": True,
                        "pourcentage": round(float(client_pr), 2),
                        "valeur": round(float(montant_code_prime), 2),
                        "categorie_client": recap_categorie_client,
                        "name": {
                            "fr": "Code fidélité",
                            "en": "Loyalty code",
                            "ar": "رمز الوفاء",
                        },
                        "color": recap_code_fidelite_color,
                        "badge": None,
                    }
                elif promo_code_fidelite:
                    recap_code_fidelite = {
                        "is_code_fidelite": True,
                        "pourcentage": round(float(promotion_value), 2),
                        "valeur": round(float(montant_promotion), 2),
                        "categorie_client": recap_categorie_client,
                        "name": {
                            "fr": "Code fidélité",
                            "en": "Loyalty code",
                            "ar": "رمز الوفاء",
                        },
                        "color": "green",
                        "badge": None,
                    }
                else:
                    recap_code_fidelite = {
                        "is_code_fidelite": False,
                    }

                # ── Promotion dynamique (remplissage du planning) ──
                pourcentage_avant_dyn = float(percentage or 0)
                montant_avant_dyn = float(montant_promotion or 0)
                is_promo_dynamique = False
                if promo_code_fidelite:
                    promo_name_vehicule = "Code fidélité"
                else:
                    promo_name_vehicule = promotion_name
                # PERF : même règle que promo_dynamique_pourcentage, via vehicules_trou (calculé une fois)
                pourcentage_dyn = float(tarif_dyn.pourcentage) if vehicle.id in vehicules_trou else 0
                nouveau_pourcentage = appliquer_promo_dynamique(percentage, pourcentage_dyn, tarif_dyn.limit_pourcentage if tarif_dyn else None)
                if nouveau_pourcentage > float(percentage or 0):
                    is_promo_dynamique = True
                    if not percentage:
                        promo_name_vehicule = tarif_dyn.name
                    promotion = "yes"
                    percentage = nouveau_pourcentage
                    montant_promotion = prix_jour * percentage / 100 * total_days
                    if is_prime:
                        montant_code_prime = montant_promotion
                    total_red = total_primary + (((100 - percentage) * prix_jour / 100) * total_days)
                    prix_unitaire_red = total_red / total_days

                # Offre dynamique : uniquement la part ajoutée par la promotion dynamique
                if is_promo_dynamique:
                    recap_offre_dynamique = {
                        "is_offre_dynamique": True,
                        "pourcentage": round(float(percentage) - pourcentage_avant_dyn, 2),
                        "valeur": round(float(montant_promotion) - montant_avant_dyn, 2),
                        "name": {
                            "fr": "Offre Dynamique",
                            "en": "Dynamic Offer",
                            "ar": "عرض ديناميكي",
                        },
                        "color": "green",
                        "badge": {
                            "icon": "⚡",
                            "text": {
                                "fr": "FLASH",
                                "en": "FLASH",
                                "ar": "FLASH",
                            },
                        },
                    }
                else:
                    recap_offre_dynamique = {
                        "is_offre_dynamique": False,
                    }

                solde_anterieur = 0
                if float(client_sold) > 0 : 
                    promotion = "yes"
                    is_solde = True
                    solde_anterieur = client_sold
                    cumul = bool(percentage and percentage > 0)
                    if not cumul:
                        montant_promotion = solde_anterieur
                        percentage = round(float(client_sold) * 100 / float(total_brut),2)
                    # Solde soustrait en plus de la promo / réduction client (minimum 5 € converti en DA)
                    total_avant_solde = float(total_red)
                    total_red = max(total_avant_solde - float(client_sold), 5 * taux_change)
                    prix_unitaire_red = float(total_red) / float(total_days)
                    # Cumul : pourcentage total = (montant promo + solde consommé) / prix de la location
                    base_location = float(prix_jour) * float(total_days)
                    if cumul and base_location > 0:
                        solde_consomme = total_avant_solde - float(total_red)
                        percentage = round((float(montant_promotion) + solde_consomme) * 100 / base_location, 2)
                    # Solde réellement consommé sur cette location : le reste du solde est conservé pour le client
                    solde_consomme = max(total_avant_solde - float(total_red), 0)
                    solde_anterieur = round(solde_consomme, 2)
                    if not cumul:
                        montant_promotion = solde_anterieur
                        percentage = round(solde_consomme * 100 / float(total_brut), 2) if float(total_brut) > 0 else 0
                    # Pourcentage affiché plafonné à 100 %
                    percentage = min(float(percentage), 100)
                
                if int(prime_red) > 0 :
                    promotion = "yes"
                    is_parrainage = True
                    montant_code_prime = prime_red
                    montant_promotion = montant_promotion
                    percentage = round(float(prime_red) * 100 / float(total_brut),2)
                    total_red = float(total_brut) - float(prime_red)
                    prix_unitaire_red = float(prix_unitaire) - (float(prime_red) / float(total_days))
                
                # Récompense parrainage : montant déduit directement (code parrainage)
                if is_parrainage and prime_red and float(prime_red) > 0:
                    recap_recompense_parrainage = {
                        "is_recompense_parrainage": True,
                        "valeur": round(float(prime_red), 2),
                        "name": {
                            "fr": "Récompense Parrainage",
                            "en": "Referral Reward",
                            "ar": "مكافأة الإحالة",
                        },
                        "color": "black",
                        "badge": None,
                    }
                else:
                    recap_recompense_parrainage = {
                        "is_recompense_parrainage": False,
                    }

                if solde_anterieur and float(solde_anterieur) > 0:
                    recap_solde_anterieur = {
                        "is_solde": True,
                        "valeur": round(float(solde_anterieur), 2),
                        "name": {
                            "fr": "Solde antérieur",
                            "en": "Previous balance",
                            "ar": "الرصيد السابق",
                        },
                        "color": "black",
                        "badge": None,
                    }
                else:
                    recap_solde_anterieur = {
                        "is_solde": False,
                    }

                modeles_ajoutes.add(vehicle.modele.id)

                if vehicle.categorie.id == base_a_category :

                    result.append({
                        "promotion": promotion,
                        "percentage": round(percentage, 2),
                        "promotion_name":promo_name_vehicule,
                        "is_promo":True if not is_parrainage and not is_prime and percentage and percentage > 0 else False,
                        "is_prime": is_prime,
                        "is_parrainage": is_parrainage,
                        "is_sold":is_solde,
                        "is_promo_dynamique":is_promo_dynamique,
                        "montant_promotion":montant_promotion,
                        "montant_code_prime":montant_code_prime,
                        "solde_anterieur":solde_anterieur,
                        "currency": "DA",
                        "modele_id": vehicle.modele.id,
                        "categorie":vehicle.categorie.id,
                        "total": total_brut,
                        "last_total":total_red,
                        "prix": prix_unitaire,
                        "last_prix": prix_unitaire_red,
                        "klm_name": opt_klm_name ,
                        "klm_name_en": opt_klm_name_en ,
                        "klm_name_ar": opt_klm_name_ar ,
                        "klm_type_tarif": opt_klm_type_tarif ,
                        "klm_price": opt_klm_unit,
                        "klm_total": opt_klm_total,
                        "klm_limit":opt_klm_limit,
                        "klm_penalite":opt_klm_penalite,
                        "carburant_name": opt_carburant_name,
                        "carburant_name_en": opt_carburant_name_en,
                        "carburant_name_ar": opt_carburant_name_ar,
                        "carburant_type_tarif": opt_carburant_type_tarif,
                        "carburant_price": opt_carburant_unit,
                        "carburant_total": opt_carburant_total,
                        "nd_driver_name": opt_nd_driver_name,
                        "nd_driver_name_en": opt_nd_driver_name_en,
                        "nd_driver_name_ar": opt_nd_driver_name_ar,
                        "nd_driver_type_tarif": opt_nd_driver_type_tarif,
                        "nd_driver_price": opt_nd_driver_unit,
                        "nd_driver_total": opt_nd_driver_total,
                        "paiement_name": opt_payment_name,
                        "paiement_name_en": opt_payment_name_en,
                        "paiement_name_ar": opt_payment_name_ar,
                        "paiement_type_tarif": opt_payment_type_tarif,
                        "paiement_price": opt_payment_unit,
                        "payer_maintenant":prix_jour,
                        "paiement_total": opt_payment_total,
                        "sb_5_name": opt_siege_a_name,
                        "sb_5_name_en": opt_siege_a_name_en,
                        "sb_5_name_ar": opt_siege_a_name_ar,
                        "sb_5_type_tarif": opt_siege_a_type_tarif,
                        "sb_5_price": opt_siege_a_unit,
                        "sb_5_total": opt_siege_a_total,
                        "sb_13_name": opt_siege_b_name,
                        "sb_13_name_en": opt_siege_b_name_en,
                        "sb_13_name_ar": opt_siege_b_name_ar,
                        "sb_13_type_tarif": opt_siege_b_type_tarif,
                        "sb_13_price": opt_siege_b_unit,
                        "sb_13_total": opt_siege_b_total,
                        "sb_18_name": opt_siege_c_name,
                        "sb_18_name_en": opt_siege_c_name_en,
                        "sb_18_name_ar": opt_siege_c_name_ar,
                        "sb_18_type_tarif": opt_siege_c_type_tarif,
                        "sb_18_price": opt_siege_c_unit,
                        "sb_18_total": opt_siege_c_total,
                        "base_protection_name": base_a_name,
                        "base_protection_name_en": base_a_name_en,
                        "base_protection_name_ar": base_a_name_ar,
                        "base_protection_type_tarif": base_a_type_tarif,
                        "base_protection_price": base_a_unit,
                        "base_protection_total": base_a_total,
                        "base_protection_caution": base_a_caution,
                        "standart_protection_name": standart_a_name,
                        "standart_protection_name_en": standart_a_name_en,
                        "standart_protection_name_ar": standart_a_name_ar,
                        "standart_protection_type_tarif": standart_a_type_tarif,
                        "standart_protection_price": standart_a_unit,
                        "standart_protection_total": standart_a_total,
                        "standart_protection_caution": standart_a_caution,
                        "max_protection_name": max_a_name,
                        "max_protection_name_en": max_a_name_en,
                        "max_protection_name_ar": max_a_name_ar,
                        "max_protection_type_tarif": max_a_type_tarif,
                        "max_protection_price": max_a_unit,
                        "max_protection_total": max_a_total,
                        "max_protection_caution": max_a_caution,
                        'id': vehicle.id,
                        'model_name': vehicle.model_name,
                        'nombre_deplace': vehicle.nombre_deplace,
                        'nombre_de_bagage': vehicle.nombre_de_bagage,
                        'nombre_de_porte': vehicle.nombre_de_porte,
                        'boite_vitesse': vehicle.boite_vitesse,
                        'carburant': vehicle.carburant,
                        'marketing_text_fr': vehicle.marketing_text_fr,
                        'description': vehicle.modele.description_fr,
                        'description_en': vehicle.modele.description_en,
                        'description_ar': vehicle.modele.description_ar,
                        'photo_link': vehicle.photo_link,
                        'photo_link_nd': vehicle.photo_link_nd,
                        'age_min': vehicle.age_min,
                        'sticker': vehicle.sticker,
                        'vehicule_type':vehicle.modele.vehicule_type,
                        "date_annulation":date_annulation,
                        "hors_zone":hors_zone,
                        "hors_ville":hors_ville,
                        "recap": {
                            "bail_de_location": round(total_brut, 2),
                            "nombre_de_jours": total_days,
                            "type_de_paiement": type_de_paiement,
                            "categorie_client": recap_categorie_client,
                            "plein_carburant": recap_plein_carburant,
                            "kilometrage_illimite": recap_klm_illimite,
                            "deuxieme_conducteur": recap_deuxieme_conducteur,
                            "siege_bebe_5": recap_siege_bebe_5,
                            "siege_bebe_13": recap_siege_bebe_13,
                            "siege_bebe_18": recap_siege_bebe_18,
                            "solde_anterieur": recap_solde_anterieur,
                            "promotion": recap_promotion,
                            "code_fidelite": recap_code_fidelite,
                            "offre_dynamique": recap_offre_dynamique,
                            "recompense_parrainage": recap_recompense_parrainage,
                            "protection_basique": recap_protection_basique_a,
                            "protection_standard": recap_protection_standard_a,
                            "protection_maximale": recap_protection_maximale_a,
                        },
                    })
                
                if vehicle.categorie.id == base_b_category :
                    result.append({
                        "promotion": promotion,
                        "percentage": round(percentage, 2),
                        "promotion_name":promo_name_vehicule,
                        "is_promo":True if not is_parrainage and not is_prime and percentage and percentage > 0 else False,
                        "is_prime": is_prime,
                        "is_parrainage": is_parrainage,
                        "is_sold":is_solde,
                        "is_promo_dynamique":is_promo_dynamique,
                        "montant_promotion":montant_promotion,
                        "montant_code_prime":montant_code_prime,
                        "solde_anterieur":solde_anterieur,
                        "currency": "DA",
                        "modele_id": vehicle.modele.id,
                        "categorie":vehicle.categorie.id,
                        "total": total_brut,
                        "last_total":total_red,
                        "prix": prix_unitaire,
                        "last_prix": prix_unitaire_red,
                        "klm_name": opt_klm_b_name ,
                        "klm_name_en": opt_klm_b_name_en ,
                        "klm_name_ar": opt_klm_b_name_ar ,
                        "klm_type_tarif": opt_klm_b_type_tarif ,
                        "klm_price": opt_klm_b_unit,
                        "klm_total": opt_klm_b_total,
                        "klm_limit":opt_klm_b_limit,
                        "klm_penalite":opt_klm_b_penalite,
                        "carburant_name": opt_carburant_name,
                        "carburant_name_en": opt_carburant_name_en,
                        "carburant_name_ar": opt_carburant_name_ar,
                        "carburant_type_tarif": opt_carburant_type_tarif,
                        "carburant_price": opt_carburant_unit,
                        "carburant_total": opt_carburant_total,
                        "nd_driver_name": opt_nd_driver_name,
                        "nd_driver_name_en": opt_nd_driver_name_en,
                        "nd_driver_name_ar": opt_nd_driver_name_ar,
                        "nd_driver_type_tarif": opt_nd_driver_type_tarif,
                        "nd_driver_price": opt_nd_driver_unit,
                        "nd_driver_total": opt_nd_driver_total,
                        "paiement_name": opt_payment_name,
                        "paiement_name_en": opt_payment_name_en,
                        "paiement_name_ar": opt_payment_name_ar,
                        "paiement_type_tarif": opt_payment_type_tarif,
                        "paiement_price": opt_payment_unit,
                        "payer_maintenant":prix_jour,
                        "paiement_total": opt_payment_total,
                        "sb_5_name": opt_siege_a_name,
                        "sb_5_name_en": opt_siege_a_name_en,
                        "sb_5_name_ar": opt_siege_a_name_ar,
                        "sb_5_type_tarif": opt_siege_a_type_tarif,
                        "sb_5_price": opt_siege_a_unit,
                        "sb_5_total": opt_siege_a_total,
                        "sb_13_name": opt_siege_b_name,
                        "sb_13_name_en": opt_siege_b_name_en,
                        "sb_13_name_ar": opt_siege_b_name_ar,
                        "sb_13_type_tarif": opt_siege_b_type_tarif,
                        "sb_13_price": opt_siege_b_unit,
                        "sb_13_total": opt_siege_b_total,
                        "sb_18_name": opt_siege_c_name,
                        "sb_18_name_en": opt_siege_c_name_en,
                        "sb_18_name_ar": opt_siege_c_name_ar,
                        "sb_18_type_tarif": opt_siege_c_type_tarif,
                        "sb_18_price": opt_siege_c_unit,
                        "sb_18_total": opt_siege_c_total,
                        "base_protection_name": base_b_name,
                        "base_protection_name_en": base_b_name_en,
                        "base_protection_name_ar": base_b_name_ar,
                        "base_protection_type_tarif": base_b_type_tarif,
                        "base_protection_price": base_b_unit,
                        "base_protection_total": base_b_total,
                        "base_protection_caution": base_b_caution,
                        "standart_protection_name": standart_b_name,
                        "standart_protection_name_en": standart_b_name_en,
                        "standart_protection_name_ar": standart_b_name_ar,
                        "standart_protection_type_tarif": standart_b_type_tarif,
                        "standart_protection_price": standart_b_unit,
                        "standart_protection_total": standart_b_total,
                        "standart_protection_caution": standart_b_caution,
                        "max_protection_name": max_b_name,
                        "max_protection_name_en": max_b_name_en,
                        "max_protection_name_ar": max_b_name_ar,
                        "max_protection_type_tarif": max_b_type_tarif,
                        "max_protection_price": max_b_unit,
                        "max_protection_total": max_b_total,
                        "max_protection_caution": max_b_caution,
                        'id': vehicle.id,
                        'model_name': vehicle.model_name,
                        'nombre_deplace': vehicle.nombre_deplace,
                        'nombre_de_bagage': vehicle.nombre_de_bagage,
                        'nombre_de_porte': vehicle.nombre_de_porte,
                        'boite_vitesse': vehicle.boite_vitesse,
                        'carburant': vehicle.carburant,
                        'marketing_text_fr': vehicle.marketing_text_fr,
                        'description': vehicle.modele.description_fr,
                        'description_en': vehicle.modele.description_en,
                        'description_ar': vehicle.modele.description_ar,
                        'photo_link': vehicle.photo_link,
                        'photo_link_nd': vehicle.photo_link_nd,
                        'age_min': vehicle.age_min,
                        'sticker': vehicle.sticker,
                        'vehicule_type':vehicle.modele.vehicule_type,
                        "date_annulation":date_annulation,
                        "hors_zone":hors_zone,
                        "hors_ville":hors_ville,
                        "recap": {
                            "bail_de_location": round(total_brut, 2),
                            "nombre_de_jours": total_days,
                            "type_de_paiement": type_de_paiement,
                            "categorie_client": recap_categorie_client,
                            "plein_carburant": recap_plein_carburant,
                            "kilometrage_illimite": recap_klm_illimite_b,
                            "deuxieme_conducteur": recap_deuxieme_conducteur,
                            "siege_bebe_5": recap_siege_bebe_5,
                            "siege_bebe_13": recap_siege_bebe_13,
                            "siege_bebe_18": recap_siege_bebe_18,
                            "solde_anterieur": recap_solde_anterieur,
                            "promotion": recap_promotion,
                            "code_fidelite": recap_code_fidelite,
                            "offre_dynamique": recap_offre_dynamique,
                            "recompense_parrainage": recap_recompense_parrainage,
                            "protection_basique": recap_protection_basique_b,
                            "protection_standard": recap_protection_standard_b,
                            "protection_maximale": recap_protection_maximale_b,
                        },
                    })

                if vehicle.categorie.id == base_c_category :
                    result.append({
                        "promotion": promotion,
                        "percentage": round(percentage, 2),
                        "promotion_name":promo_name_vehicule,
                        "is_promo":True if not is_parrainage and not is_prime and percentage and percentage > 0 else False,
                        "is_prime": is_prime,
                        "is_parrainage": is_parrainage,
                        "is_sold":is_solde,
                        "is_promo_dynamique":is_promo_dynamique,
                        "montant_promotion":montant_promotion,
                        "montant_code_prime":montant_code_prime,
                        "solde_anterieur":solde_anterieur,
                        "currency": "DA",
                        "modele_id": vehicle.modele.id,
                        "categorie":vehicle.categorie.id,
                        "total": total_brut,
                        "last_total":total_red,
                        "prix": prix_unitaire,
                        "last_prix": prix_unitaire_red,
                        "klm_name": opt_klm_c_name ,
                        "klm_name_en": opt_klm_c_name_en ,
                        "klm_name_ar": opt_klm_c_name_ar ,
                        "klm_type_tarif": opt_klm_c_type_tarif ,
                        "klm_price": opt_klm_c_unit,
                        "klm_total": opt_klm_c_total,
                        "klm_limit":opt_klm_c_limit,
                        "klm_penalite":opt_klm_c_penalite,
                        "carburant_name": opt_carburant_name,
                        "carburant_name_en": opt_carburant_name_en,
                        "carburant_name_ar": opt_carburant_name_ar,
                        "carburant_type_tarif": opt_carburant_type_tarif,
                        "carburant_price": opt_carburant_unit,
                        "carburant_total": opt_carburant_total,
                        "nd_driver_name": opt_nd_driver_name,
                        "nd_driver_name_en": opt_nd_driver_name_en,
                        "nd_driver_name_ar": opt_nd_driver_name_ar,
                        "nd_driver_type_tarif": opt_nd_driver_type_tarif,
                        "nd_driver_price": opt_nd_driver_unit,
                        "nd_driver_total": opt_nd_driver_total,
                        "paiement_name": opt_payment_name,
                        "paiement_name_en": opt_payment_name_en,
                        "paiement_name_ar": opt_payment_name_ar,
                        "paiement_type_tarif": opt_payment_type_tarif,
                        "paiement_price": opt_payment_unit,
                        "payer_maintenant":prix_jour,
                        "paiement_total": opt_payment_total,
                        "sb_5_name": opt_siege_a_name,
                        "sb_5_name_en": opt_siege_a_name_en,
                        "sb_5_name_ar": opt_siege_a_name_ar,
                        "sb_5_type_tarif": opt_siege_a_type_tarif,
                        "sb_5_price": opt_siege_a_unit,
                        "sb_5_total": opt_siege_a_total,
                        "sb_13_name": opt_siege_b_name,
                        "sb_13_name_en": opt_siege_b_name_en,
                        "sb_13_name_ar": opt_siege_b_name_ar,
                        "sb_13_type_tarif": opt_siege_b_type_tarif,
                        "sb_13_price": opt_siege_b_unit,
                        "sb_13_total": opt_siege_b_total,
                        "sb_18_name": opt_siege_c_name,
                        "sb_18_name_en": opt_siege_c_name_en,
                        "sb_18_name_ar": opt_siege_c_name_ar,
                        "sb_18_type_tarif": opt_siege_c_type_tarif,
                        "sb_18_price": opt_siege_c_unit,
                        "sb_18_total": opt_siege_c_total,
                        "base_protection_name": base_c_name,
                        "base_protection_name_en": base_c_name_en,
                        "base_protection_name_ar": base_c_name_ar,
                        "base_protection_type_tarif": base_c_type_tarif,
                        "base_protection_price": base_c_unit,
                        "base_protection_total": base_c_total,
                        "base_protection_caution": base_c_caution,
                        "standart_protection_name": standart_c_name,
                        "standart_protection_name_en": standart_c_name_en,
                        "standart_protection_name_ar": standart_c_name_ar,
                        "standart_protection_type_tarif": standart_c_type_tarif,
                        "standart_protection_price": standart_c_unit,
                        "standart_protection_total": standart_c_total,
                        "standart_protection_caution": standart_c_caution,
                        "max_protection_name": max_c_name,
                        "max_protection_name_en": max_c_name_en,
                        "max_protection_name_ar": max_c_name_ar,
                        "max_protection_type_tarif": max_c_type_tarif,
                        "max_protection_price": max_c_unit,
                        "max_protection_total": max_c_total,
                        "max_protection_caution": max_c_caution,
                        'id': vehicle.id,
                        'model_name': vehicle.model_name,
                        'nombre_deplace': vehicle.nombre_deplace,
                        'nombre_de_bagage': vehicle.nombre_de_bagage,
                        'nombre_de_porte': vehicle.nombre_de_porte,
                        'boite_vitesse': vehicle.boite_vitesse,
                        'carburant': vehicle.carburant,
                        'marketing_text_fr': vehicle.marketing_text_fr,
                        'description': vehicle.modele.description_fr,
                        'description_en': vehicle.modele.description_en,
                        'description_ar': vehicle.modele.description_ar,
                        'photo_link': vehicle.photo_link,
                        'photo_link_nd': vehicle.photo_link_nd,
                        'age_min': vehicle.age_min,
                        'sticker': vehicle.sticker,
                        'vehicule_type':vehicle.modele.vehicule_type,
                        "date_annulation":date_annulation,
                        "hors_zone":hors_zone,
                        "hors_ville":hors_ville,
                        "recap": {
                            "bail_de_location": round(total_brut, 2),
                            "nombre_de_jours": total_days,
                            "type_de_paiement": type_de_paiement,
                            "categorie_client": recap_categorie_client,
                            "plein_carburant": recap_plein_carburant,
                            "kilometrage_illimite": recap_klm_illimite_c,
                            "deuxieme_conducteur": recap_deuxieme_conducteur,
                            "siege_bebe_5": recap_siege_bebe_5,
                            "siege_bebe_13": recap_siege_bebe_13,
                            "siege_bebe_18": recap_siege_bebe_18,
                            "solde_anterieur": recap_solde_anterieur,
                            "promotion": recap_promotion,
                            "code_fidelite": recap_code_fidelite,
                            "offre_dynamique": recap_offre_dynamique,
                            "recompense_parrainage": recap_recompense_parrainage,
                            "protection_basique": recap_protection_basique_c,
                            "protection_standard": recap_protection_standard_c,
                            "protection_maximale": recap_protection_maximale_c,
                        },
                    })
    else :
        lieu_depart_obj = Lieux.objects.filter(id=lieu_depart_id).first()
        if client_id:
            client_status = check_client(client_id)  
            client = ListeClient.objects.filter(id=client_id).first()
            
            if not client:
                return {"message": "Client introuvable"}
            
            if client_status.get("message") == "negatif":
                return {"message": "Client has a high risk, cannot proceed"}
            elif client_status.get("message") == "positif":
                client_pr = client.reduction if client.reduction is not None else 0
                client_sold = client.solde if client.solde is not None else 0
            else:
                return client_status 
            
        prime_red = 0
        if prime_code and not client_id:
            parent_client = ListeClient.objects.filter(code_prime=prime_code).first() 
            if parent_client :
                resa_client = Reservation.objects.filter(client=parent_client).first()
                if resa_client:
                    parent_sold = SoldeParrainage.objects.filter(name="Solde Parrainage").first()
                    prime_red = float(parent_sold.parrain_solde) if parent_sold.parrain_solde is not None else 0
                else : 
                    prime_red = 0

        # Changement de véhicule (back-office) : pas de solde client, prix calculé pour un seul véhicule
        if ignorer_solde:
            client_sold = 0
        available_vehicles = get_available_vehicles(date_depart, heure_depart, date_retour, heure_retour, zone_id,  lieu_depart_id, lieu_retour_id)
        if vehicule_id_force:
            available_vehicles = list(Vehicule.objects.filter(id=vehicule_id_force).select_related('modele', 'categorie'))
        # Promotion dynamique : pour chaque modèle, proposer en priorité un véhicule qui remplit un trou du planning
        vehicules_trou = vehicules_promo_dynamique(tarif_dyn, available_vehicles, recherche_debut_utc, recherche_fin_utc)
        available_vehicles = sorted(available_vehicles, key=lambda v: v.id not in vehicules_trou)

        frais_livraison = FraisLivraison.objects.filter(depart_id=lieu_depart_id, retour_id=lieu_retour_id)
        if frais_livraison :
            for frais in frais_livraison:
                total += float(frais.montant) if frais else 0.00
        else :
            trajets = list(FraisLivraison.objects.all().values('depart_id', 'retour_id', 'montant'))
            chemins_possibles = [(lieu_depart_id, 0, set())]  # (position, total, lieux_visités)

            meilleur_cout = None

            while chemins_possibles:
                pos, cout, visites = chemins_possibles.pop()
                visites = visites | {pos}

                for t in trajets:
                    if t['depart_id'] == pos and t['retour_id'] not in visites:
                        nouveau_cout = cout + (t['montant'] or 0)
                        if t['retour_id'] == lieu_retour_id:
                            if meilleur_cout is None or nouveau_cout < meilleur_cout:
                                meilleur_cout = nouveau_cout
                        else:
                            chemins_possibles.append((t['retour_id'], nouveau_cout, visites))

            total += float(meilleur_cout or 0)     
        supplements_one = Supplement.objects.filter(
            Q(heure_debut__lte=heure_depart, heure_fin__gte=heure_depart) 
        ).first()

        total += float(supplements_one.montant) if supplements_one else 0.00

        supplements_two = Supplement.objects.filter(
            Q(heure_debut__lte=heure_retour, heure_fin__gte=heure_retour)
        ).first()
        total += float(supplements_two.montant) if supplements_two else 0.00

            

        frais_dossier = search_option_cache("FRAIS_DOSSIER", total_days, lieu_depart)
        total += float(frais_dossier["total"])
        
        paiement_anticipe = search_option_cache("P_ANTICIPE", total_days, lieu_depart)
        opt_payment_name = paiement_anticipe["name"]
        opt_payment_name_en = paiement_anticipe["name_en"]
        opt_payment_name_ar = paiement_anticipe["name_ar"]
        opt_payment_type_tarif = paiement_anticipe["type_tarif"]
        opt_payment_unit = paiement_anticipe["prix"]
        opt_payment_total = paiement_anticipe["total"]

        if client and client.categorie_client:
            recap_categorie_client = {
                "id": client.categorie_client.id,
                "name": client.categorie_client.name,
            }
        else:
            recap_categorie_client = None

        if opt_payment_total and not option_gratuite_paiement:
            type_de_paiement_total = opt_payment_total
            type_de_paiement_color = "black"
            type_de_paiement_badge = None
        else:
            type_de_paiement_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            type_de_paiement_color = "green"
            type_de_paiement_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        type_de_paiement = {
            "name": {
                "fr": opt_payment_name,
                "en": opt_payment_name_en,
                "ar": opt_payment_name_ar,
            },
            "total": type_de_paiement_total,
            "color": type_de_paiement_color,
            "badge": type_de_paiement_badge,
        }

        klm_illimite = search_option_cache("KLM_ILLIMITED", total_days, lieu_depart)
        opt_klm_name = klm_illimite["name"]
        opt_klm_name_en = klm_illimite["name_en"]
        opt_klm_name_ar = klm_illimite["name_ar"]
        opt_klm_type_tarif = klm_illimite["type_tarif"]
        opt_klm_unit = klm_illimite["prix"]
        opt_klm_total = klm_illimite["total"]
        opt_klm_limit = klm_illimite["limit"]
        opt_klm_penalite = klm_illimite["penalite"]

        klm_illimite_b = search_option_cache("KLM_ILLIMITED_B", total_days, lieu_depart)
        opt_klm_b_name = klm_illimite_b["name"]
        opt_klm_b_name_en = klm_illimite_b["name_en"]
        opt_klm_b_name_ar = klm_illimite_b["name_ar"]
        opt_klm_b_type_tarif = klm_illimite_b["type_tarif"]
        opt_klm_b_unit = klm_illimite_b["prix"]
        opt_klm_b_total = klm_illimite_b["total"]
        opt_klm_b_limit = klm_illimite_b["limit"]
        opt_klm_b_penalite = klm_illimite_b["penalite"]

        klm_illimite_c = search_option_cache("KLM_ILLIMITED_C", total_days, lieu_depart)
        opt_klm_c_name = klm_illimite_c["name"]
        opt_klm_c_name_en = klm_illimite_c["name_en"]
        opt_klm_c_name_ar = klm_illimite_c["name_ar"]
        opt_klm_c_type_tarif = klm_illimite_c["type_tarif"]
        opt_klm_c_unit = klm_illimite_c["prix"]
        opt_klm_c_total = klm_illimite_c["total"]
        opt_klm_c_limit = klm_illimite_c["limit"]
        opt_klm_c_penalite = klm_illimite_c["penalite"]

        nd_driver = search_option_cache("ND_DRIVER", total_days, lieu_depart)
        opt_nd_driver_name = nd_driver["name"]
        opt_nd_driver_name_en = nd_driver["name_en"]
        opt_nd_driver_name_ar = nd_driver["name_ar"]
        opt_nd_driver_type_tarif = nd_driver["type_tarif"]
        opt_nd_driver_unit = nd_driver["prix"]
        opt_nd_driver_total = nd_driver["total"]

        plein_carburant = search_option_cache("P_CARBURANT", total_days, lieu_depart)
        opt_carburant_name = plein_carburant["name"]
        opt_carburant_name_en = plein_carburant["name_en"]
        opt_carburant_name_ar = plein_carburant["name_ar"]
        opt_carburant_type_tarif = plein_carburant["type_tarif"]
        opt_carburant_unit = plein_carburant["prix"]
        opt_carburant_total = plein_carburant["total"]

        siege_a = search_option_cache("S_BEBE_5", total_days, lieu_depart)
        opt_siege_a_name = siege_a["name"]
        opt_siege_a_name_en = siege_a["name_en"]
        opt_siege_a_name_ar = siege_a["name_ar"]
        opt_siege_a_type_tarif = siege_a["type_tarif"]
        opt_siege_a_unit = siege_a["prix"]
        opt_siege_a_total = siege_a["total"]

        siege_b = search_option_cache("S_BEBE_13", total_days, lieu_depart)
        opt_siege_b_name = siege_b["name"]
        opt_siege_b_name_en = siege_b["name_en"]
        opt_siege_b_name_ar = siege_b["name_ar"]
        opt_siege_b_type_tarif = siege_b["type_tarif"]
        opt_siege_b_unit = siege_b["prix"]
        opt_siege_b_total = siege_b["total"]

        siege_c = search_option_cache("S_BEBE_18", total_days, lieu_depart)
        opt_siege_c_name = siege_c["name"]
        opt_siege_c_name_en = siege_c["name_en"]
        opt_siege_c_name_ar = siege_c["name_ar"]
        opt_siege_c_type_tarif = siege_c["type_tarif"]
        opt_siege_c_unit = siege_c["prix"]
        opt_siege_c_total = siege_c["total"]

        if opt_carburant_total and not option_gratuite_plein_carburant:
            recap_plein_carburant_total = opt_carburant_total
            recap_plein_carburant_color = "black"
            recap_plein_carburant_badge = None
        else:
            recap_plein_carburant_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_plein_carburant_color = "green"
            recap_plein_carburant_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_plein_carburant = {
            "name": {
                "fr": opt_carburant_name,
                "en": opt_carburant_name_en,
                "ar": opt_carburant_name_ar,
            },
            "total": recap_plein_carburant_total,
            "color": recap_plein_carburant_color,
            "badge": recap_plein_carburant_badge,
        }

        if opt_klm_total and not option_gratuite_klm_illimite:
            recap_klm_illimite_total = opt_klm_total
            recap_klm_illimite_color = "black"
            recap_klm_illimite_badge = None
        else:
            recap_klm_illimite_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_klm_illimite_color = "green"
            recap_klm_illimite_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_klm_illimite = {
            "name": {
                "fr": opt_klm_name,
                "en": opt_klm_name_en,
                "ar": opt_klm_name_ar,
            },
            "total": recap_klm_illimite_total,
            "color": recap_klm_illimite_color,
            "badge": recap_klm_illimite_badge,
        }

        if opt_klm_b_total and not option_gratuite_klm_illimite:
            recap_klm_illimite_b_total = opt_klm_b_total
            recap_klm_illimite_b_color = "black"
            recap_klm_illimite_b_badge = None
        else:
            recap_klm_illimite_b_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_klm_illimite_b_color = "green"
            recap_klm_illimite_b_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_klm_illimite_b = {
            "name": {
                "fr": opt_klm_b_name,
                "en": opt_klm_b_name_en,
                "ar": opt_klm_b_name_ar,
            },
            "total": recap_klm_illimite_b_total,
            "color": recap_klm_illimite_b_color,
            "badge": recap_klm_illimite_b_badge,
        }

        if opt_klm_c_total and not option_gratuite_klm_illimite:
            recap_klm_illimite_c_total = opt_klm_c_total
            recap_klm_illimite_c_color = "black"
            recap_klm_illimite_c_badge = None
        else:
            recap_klm_illimite_c_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_klm_illimite_c_color = "green"
            recap_klm_illimite_c_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_klm_illimite_c = {
            "name": {
                "fr": opt_klm_c_name,
                "en": opt_klm_c_name_en,
                "ar": opt_klm_c_name_ar,
            },
            "total": recap_klm_illimite_c_total,
            "color": recap_klm_illimite_c_color,
            "badge": recap_klm_illimite_c_badge,
        }

        if opt_nd_driver_total and not option_gratuite_deuxieme_conducteur:
            recap_deuxieme_conducteur_total = opt_nd_driver_total
            recap_deuxieme_conducteur_color = "black"
            recap_deuxieme_conducteur_badge = None
        else:
            recap_deuxieme_conducteur_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_deuxieme_conducteur_color = "green"
            recap_deuxieme_conducteur_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_deuxieme_conducteur = {
            "name": {
                "fr": opt_nd_driver_name,
                "en": opt_nd_driver_name_en,
                "ar": opt_nd_driver_name_ar,
            },
            "total": recap_deuxieme_conducteur_total,
            "color": recap_deuxieme_conducteur_color,
            "badge": recap_deuxieme_conducteur_badge,
        }

        if opt_siege_a_total and not option_gratuite_siege_bebe_5:
            recap_siege_bebe_5_total = opt_siege_a_total
            recap_siege_bebe_5_color = "black"
            recap_siege_bebe_5_badge = None
        else:
            recap_siege_bebe_5_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_siege_bebe_5_color = "green"
            recap_siege_bebe_5_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_siege_bebe_5 = {
            "name": {
                "fr": opt_siege_a_name,
                "en": opt_siege_a_name_en,
                "ar": opt_siege_a_name_ar,
            },
            "total": recap_siege_bebe_5_total,
            "color": recap_siege_bebe_5_color,
            "badge": recap_siege_bebe_5_badge,
        }

        if opt_siege_b_total and not option_gratuite_siege_bebe_13:
            recap_siege_bebe_13_total = opt_siege_b_total
            recap_siege_bebe_13_color = "black"
            recap_siege_bebe_13_badge = None
        else:
            recap_siege_bebe_13_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_siege_bebe_13_color = "green"
            recap_siege_bebe_13_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_siege_bebe_13 = {
            "name": {
                "fr": opt_siege_b_name,
                "en": opt_siege_b_name_en,
                "ar": opt_siege_b_name_ar,
            },
            "total": recap_siege_bebe_13_total,
            "color": recap_siege_bebe_13_color,
            "badge": recap_siege_bebe_13_badge,
        }

        if opt_siege_c_total and not option_gratuite_siege_bebe_18:
            recap_siege_bebe_18_total = opt_siege_c_total
            recap_siege_bebe_18_color = "black"
            recap_siege_bebe_18_badge = None
        else:
            recap_siege_bebe_18_total = {
                "fr": "OFFERT",
                "en": "COMPLIMENTARY",
                "ar": "هدية",
            }
            recap_siege_bebe_18_color = "green"
            recap_siege_bebe_18_badge = {
                "icon": "🎁",
                "text": {
                    "fr": "OFFERT",
                    "en": "COMPLIMENTARY",
                    "ar": "هدية",
                },
            }

        recap_siege_bebe_18 = {
            "name": {
                "fr": opt_siege_c_name,
                "en": opt_siege_c_name_en,
                "ar": opt_siege_c_name_ar,
            },
            "total": recap_siege_bebe_18_total,
            "color": recap_siege_bebe_18_color,
            "badge": recap_siege_bebe_18_badge,
        }

        base_a = search_option_cache("BASE_P_1", total_days, lieu_depart)
        base_a_name = base_a["name"]
        base_a_name_en = base_a["name_en"]
        base_a_name_ar = base_a["name_ar"]
        base_a_type_tarif = base_a["type_tarif"]
        base_a_unit = base_a["prix"]
        base_a_total = base_a["total"]
        base_a_category = base_a["categorie"]
        base_a_caution = base_a["caution"]

        base_b = search_option_cache("BASE_P_2", total_days, lieu_depart)
        base_b_name = base_b["name"]
        base_b_name_en = base_b["name_en"]
        base_b_name_ar = base_b["name_ar"]
        base_b_type_tarif = base_b["type_tarif"]
        base_b_unit = base_b["prix"]
        base_b_total = base_b["total"]
        base_b_category = base_b["categorie"]
        base_b_caution = base_b["caution"]

        base_c = search_option_cache("BASE_P_3", total_days, lieu_depart)
        base_c_name = base_c["name"]
        base_c_name_en = base_c["name_en"]
        base_c_name_ar = base_c["name_ar"]
        base_c_type_tarif = base_c["type_tarif"]
        base_c_unit = base_c["prix"]
        base_c_total = base_c["total"]
        base_c_category = base_c["categorie"]
        base_c_caution = base_c["caution"]

        standart_a = search_option_cache("STANDART_P_1", total_days, lieu_depart)
        standart_a_name = standart_a["name"]
        standart_a_name_en = standart_a["name_en"]
        standart_a_name_ar = standart_a["name_ar"]
        standart_a_type_tarif = standart_a["type_tarif"]
        standart_a_unit = standart_a["prix"]
        standart_a_total = standart_a["total"]
        standart_a_caution = standart_a["caution"]

        standart_b = search_option_cache("STANDART_P_2", total_days, lieu_depart)
        standart_b_name = standart_b["name"]
        standart_b_name_en = standart_b["name_en"]
        standart_b_name_ar = standart_b["name_ar"]
        standart_b_type_tarif = standart_b["type_tarif"]
        standart_b_unit = standart_b["prix"]
        standart_b_total = standart_b["total"]
        standart_b_caution = standart_b["caution"]

        standart_c = search_option_cache("STANDART_P_3", total_days, lieu_depart)
        standart_c_name = standart_c["name"]
        standart_c_name_en = standart_c["name_en"]
        standart_c_name_ar = standart_c["name_ar"]
        standart_c_type_tarif = standart_c["type_tarif"]
        standart_c_unit = standart_c["prix"]
        standart_c_total = standart_c["total"]
        standart_c_caution = standart_c["caution"]

        max_a = search_option_cache("MAX_P_1", total_days, lieu_depart)
        max_a_name = max_a["name"]
        max_a_name_en = max_a["name_en"]
        max_a_name_ar = max_a["name_ar"]
        max_a_type_tarif = max_a["type_tarif"]
        max_a_unit = max_a["prix"] if max_a["total"] > max_a["min_prix"] else max_a["min_prix"] / total_days
        max_a_total = max_a["total"] if max_a["total"] > max_a["min_prix"] else max_a["min_prix"]
        max_a_caution = max_a["caution"] 

        max_b = search_option_cache("MAX_P_2", total_days, lieu_depart)
        max_b_name = max_b["name"]
        max_b_name_en = max_b["name_en"]
        max_b_name_ar = max_b["name_ar"]
        max_b_type_tarif = max_b["type_tarif"]
        max_b_unit = max_b["prix"] if max_b["total"] > max_b["min_prix"] else max_b["min_prix"] / total_days
        max_b_total = max_b["total"] if max_b["total"] > max_b["min_prix"] else max_b["min_prix"]
        max_b_caution = max_b["caution"]

        max_c = search_option_cache("MAX_P_3", total_days, lieu_depart)
        max_c_name = max_c["name"]
        max_c_name_en = max_c["name_en"]
        max_c_name_ar = max_c["name_ar"]
        max_c_type_tarif = max_c["type_tarif"]
        max_c_unit = max_c["prix"] if max_c["total"] > max_c["min_prix"] else max_c["min_prix"] / total_days
        max_c_total = max_c["total"] if max_c["total"] > max_c["min_prix"] else max_c["min_prix"]
        max_c_caution = max_c["caution"]

        # Protection basique (option_code BASE_P_1) : toujours son total, sans catégorie client
        recap_protection_basique_a_total = base_a_total

        if recap_protection_basique_a_total:
            recap_protection_basique_a_color = "black"
        else:
            recap_protection_basique_a_color = "green"
        recap_protection_basique_a_badge = None

        recap_protection_basique_a = {
            "name": {
                "fr": f"Protection {base_a_name}",
                "en": f"Protection {base_a_name_en}",
                "ar": f"حماية {base_a_name_ar}",
            },
            "total": recap_protection_basique_a_total,
            "color": recap_protection_basique_a_color,
            "badge": recap_protection_basique_a_badge,
        }

        # Protection basique (option_code BASE_P_2) : toujours son total, sans catégorie client
        recap_protection_basique_b_total = base_b_total

        if recap_protection_basique_b_total:
            recap_protection_basique_b_color = "black"
        else:
            recap_protection_basique_b_color = "green"
        recap_protection_basique_b_badge = None

        recap_protection_basique_b = {
            "name": {
                "fr": f"Protection {base_b_name}",
                "en": f"Protection {base_b_name_en}",
                "ar": f"حماية {base_b_name_ar}",
            },
            "total": recap_protection_basique_b_total,
            "color": recap_protection_basique_b_color,
            "badge": recap_protection_basique_b_badge,
        }

        # Protection basique (option_code BASE_P_3) : toujours son total, sans catégorie client
        recap_protection_basique_c_total = base_c_total

        if recap_protection_basique_c_total:
            recap_protection_basique_c_color = "black"
        else:
            recap_protection_basique_c_color = "green"
        recap_protection_basique_c_badge = None

        recap_protection_basique_c = {
            "name": {
                "fr": f"Protection {base_c_name}",
                "en": f"Protection {base_c_name_en}",
                "ar": f"حماية {base_c_name_ar}",
            },
            "total": recap_protection_basique_c_total,
            "color": recap_protection_basique_c_color,
            "badge": recap_protection_basique_c_badge,
        }

        if standart_a_total:
            recap_protection_standard_a_total = standart_a_total
            recap_protection_standard_a_color = "black"
            recap_protection_standard_a_badge = None
        else:
            recap_protection_standard_a_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_standard_a_color = "green"
            recap_protection_standard_a_badge = None

        recap_protection_standard_a = {
            "name": {
                "fr": f"Protection {standart_a_name}",
                "en": f"Protection {standart_a_name_en}",
                "ar": f"حماية {standart_a_name_ar}",
            },
            "total": recap_protection_standard_a_total,
            "color": recap_protection_standard_a_color,
            "badge": recap_protection_standard_a_badge,
        }

        if standart_b_total:
            recap_protection_standard_b_total = standart_b_total
            recap_protection_standard_b_color = "black"
            recap_protection_standard_b_badge = None
        else:
            recap_protection_standard_b_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_standard_b_color = "green"
            recap_protection_standard_b_badge = None

        recap_protection_standard_b = {
            "name": {
                "fr": f"Protection {standart_b_name}",
                "en": f"Protection {standart_b_name_en}",
                "ar": f"حماية {standart_b_name_ar}",
            },
            "total": recap_protection_standard_b_total,
            "color": recap_protection_standard_b_color,
            "badge": recap_protection_standard_b_badge,
        }

        if standart_c_total:
            recap_protection_standard_c_total = standart_c_total
            recap_protection_standard_c_color = "black"
            recap_protection_standard_c_badge = None
        else:
            recap_protection_standard_c_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_standard_c_color = "green"
            recap_protection_standard_c_badge = None

        recap_protection_standard_c = {
            "name": {
                "fr": f"Protection {standart_c_name}",
                "en": f"Protection {standart_c_name_en}",
                "ar": f"حماية {standart_c_name_ar}",
            },
            "total": recap_protection_standard_c_total,
            "color": recap_protection_standard_c_color,
            "badge": recap_protection_standard_c_badge,
        }

        if max_a_total and not option_gratuite_protection_maximale:
            recap_protection_maximale_a_total = max_a_total
            recap_protection_maximale_a_color = "black"
            recap_protection_maximale_a_badge = None
        else:
            recap_protection_maximale_a_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_maximale_a_color = "green"
            recap_protection_maximale_a_badge = None

        recap_protection_maximale_a = {
            "name": {
                "fr": f"Protection {max_a_name}",
                "en": f"Protection {max_a_name_en}",
                "ar": f"حماية {max_a_name_ar}",
            },
            "total": recap_protection_maximale_a_total,
            "color": recap_protection_maximale_a_color,
            "badge": recap_protection_maximale_a_badge,
        }

        if max_b_total and not option_gratuite_protection_maximale:
            recap_protection_maximale_b_total = max_b_total
            recap_protection_maximale_b_color = "black"
            recap_protection_maximale_b_badge = None
        else:
            recap_protection_maximale_b_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_maximale_b_color = "green"
            recap_protection_maximale_b_badge = None

        recap_protection_maximale_b = {
            "name": {
                "fr": f"Protection {max_b_name}",
                "en": f"Protection {max_b_name_en}",
                "ar": f"حماية {max_b_name_ar}",
            },
            "total": recap_protection_maximale_b_total,
            "color": recap_protection_maximale_b_color,
            "badge": recap_protection_maximale_b_badge,
        }

        if max_c_total and not option_gratuite_protection_maximale:
            recap_protection_maximale_c_total = max_c_total
            recap_protection_maximale_c_color = "black"
            recap_protection_maximale_c_badge = None
        else:
            recap_protection_maximale_c_total = {
                "categorie_client": recap_categorie_client,
            }
            recap_protection_maximale_c_color = "green"
            recap_protection_maximale_c_badge = None

        recap_protection_maximale_c = {
            "name": {
                "fr": f"Protection {max_c_name}",
                "en": f"Protection {max_c_name_en}",
                "ar": f"حماية {max_c_name_ar}",
            },
            "total": recap_protection_maximale_c_total,
            "color": recap_protection_maximale_c_color,
            "badge": recap_protection_maximale_c_badge,
        }

        modeles_ajoutes = set()
        total_brut = 0

        supplements_valeur_cache = list(Supplement.objects.filter(valeur__gt=0))
        for vehicle in available_vehicles:
            if vehicle.modele.id in modeles_ajoutes:
                continue

            tarifs_periodiques = Tarifs.objects.filter(
                modele=vehicle.modele,
                nbr_de__lte=total_days,
                nbr_au__gte=total_days,
                zone=lieu_depart.zone
            ).filter(
                Q(date_depart_one__lte=date_retour, date_fin_one__gte=date_depart) |
                Q(date_depart_two__lte=date_retour, date_fin_two__gte=date_depart) |
                Q(date_depart_three__lte=date_retour, date_fin_three__gte=date_depart) |
                Q(date_depart_four__lte=date_retour, date_fin_four__gte=date_depart)
            )

            # Construire une liste de (date_debut_periode, date_fin_periode, prix) depuis tous les tarifs trouvés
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
                    if debut and fin and debut <= date_retour and fin >= date_depart:
                        periodes_prix.append((debut, fin, t.prix))

            # Pas de tarif pour au moins un jour de la location -> modèle non disponible
            if not periode_entierement_couverte(periodes_prix, date_depart, date_retour):
                continue

            # Calculer le coût total en fonction du chevauchement de chaque période
            cout_total_tarif = 0
            jours_couverts = 0

            for debut, fin, prix in periodes_prix:
                chevauchement_debut = max(debut, date_depart)
                chevauchement_fin = min(fin, date_retour)
                jours = (chevauchement_fin - chevauchement_debut).days
                if jours > 0:
                    jours_couverts += jours
                    cout_total_tarif += jours * float(prix)  # multiplier par taux_change si DZ

            tarif = len(periodes_prix) > 0  # joue le rôle du "if tarif:"

            if tarif and jours_couverts > 0:
                prix_jour = cout_total_tarif / jours_couverts  # prix moyen pondéré
                total_primary = total

                supplements_valeur = supplements_valeur_cache  # PERF : chargé une seule fois avant la boucle
                for supplement in supplements_valeur:
                    start_hour = float(heure_depart[:2]) + float(heure_depart[3:])/60
                    end_hour = float(heure_retour[:2]) + float(heure_retour[3:])/60
                    duration = end_hour - start_hour
                    if duration > supplement.reatrd:
                        total_primary += float((prix_jour * supplement.valeur) / 100 )
                        
                total_brut = total_primary + cout_total_tarif  
                prix_unitaire = total_brut / total_days

                # Meilleure promo pour CE véhicule (la plus haute parmi celles qui concernent son modèle)
                # Jour par jour : chaque jour prend la meilleure promo qui le couvre,
                # puis la remise = moyenne des remises sur tous les jours de la location.
                # Un jour i est compté par sa date de fin (date_depart + i + 1).
                meilleure_promo = None
                somme_reduction = 0
                jours_par_promo = {}
                for i in range(total_days):
                    jour = date_depart + timedelta(days=i + 1)
                    promo_jour = None
                    for cand in promos_candidates :
                        if (cand["models"] is None or vehicle.modele.id in cand["models"]) and cand["date_debut"] <= jour <= cand["date_fin"]:
                            if promo_jour is None or cand["value"] > promo_jour["value"]:
                                promo_jour = cand
                    if promo_jour is not None :
                        somme_reduction += promo_jour["value"]
                        jours_par_promo[promo_jour["promo"].id] = jours_par_promo.get(promo_jour["promo"].id, 0) + promo_jour["value"]
                        # Promo principale (nom affiché) = celle qui apporte le plus de remise
                        if meilleure_promo is None or jours_par_promo[promo_jour["promo"].id] > jours_par_promo.get(meilleure_promo["promo"].id, 0):
                            meilleure_promo = promo_jour
                if meilleure_promo is not None and total_days > 0 :
                    promotions = meilleure_promo["promo"]
                    promotion_value = somme_reduction / total_days
                    promotion_name = meilleure_promo["promo"].name
                    model_one = meilleure_promo["promo"].model_one
                    model_two = meilleure_promo["promo"].model_two
                    model_three = meilleure_promo["promo"].model_three
                    model_four = meilleure_promo["promo"].model_four
                    model_five = meilleure_promo["promo"].model_five
                else :
                    promotion_value = 0
                    promotion_name = None
                # La promo s'applique-t-elle à CE véhicule ? (tous modèles ou modèle 1..5)
                model_ids_promo = [m.id for m in (model_one, model_two, model_three, model_four, model_five) if m is not None]
                promo_applicable = bool(promotions) and promotion_value > 0 and (
                    promotions.tout_modele == "oui" or vehicle.modele.id in model_ids_promo
                )

                # Réduction client si la promo ne concerne pas ce véhicule, ou si elle est plus grande que la promo
                if int(client_pr) > 0 and (not promo_applicable or int(client_pr) > promotion_value):
                    promotion = "yes"
                    is_prime = True
                    percentage = client_pr
                    montant_code_prime = prix_jour * client_pr / 100 * total_days
                    montant_promotion = montant_code_prime
                    # Remise uniquement sur la location (prix_jour x jours) ; frais / suppléments à plein tarif
                    total_red = total_primary + (((100 - percentage) * prix_jour / 100) * total_days)
                    prix_unitaire_red = total_red / total_days
                elif promo_applicable:
                    promotion = "yes"
                    is_prime = False
                    percentage = promotion_value
                    montant_code_prime = 0
                    montant_promotion = prix_jour * promotion_value / 100 * total_days
                    total_red = total_primary + (((100 - percentage) * prix_jour / 100) * total_days)
                    prix_unitaire_red = total_red / total_days
                else :
                    promotion = "no"
                    is_prime = False
                    percentage = 0
                    montant_promotion = 0
                    montant_code_prime = 0
                    total_red = total_brut
                    prix_unitaire_red = prix_unitaire
                # Promo marquée "code fidélité" dans Odoo : affichée comme Code fidélité (pas le nom de la promo)
                if promotion == "yes" and not is_prime and promotions is not None and promotions.code_fidelite:
                    promo_code_fidelite = True
                else:
                    promo_code_fidelite = False

                # Promotion classique uniquement (sans la promotion dynamique)
                if promotion == "yes" and not is_prime and not promo_code_fidelite:
                    recap_promotion = {
                        "is_promotion": True,
                        "pourcentage": round(float(promotion_value), 2),
                        "valeur": round(float(montant_promotion), 2),
                        "name": {
                            "fr": promotion_name,
                            "en": promotion_name,
                            "ar": promotion_name,
                        },
                        "color": "green",
                        "badge": None,
                    }
                else:
                    recap_promotion = {
                        "is_promotion": False,
                    }

                # Code fidélité : réduction client (sans la promotion dynamique)
                if promotion == "yes" and is_prime:
                    if float(montant_code_prime) > 0:
                        recap_code_fidelite_color = "green"
                    else:
                        recap_code_fidelite_color = "red"

                    recap_code_fidelite = {
                        "is_code_fidelite": True,
                        "pourcentage": round(float(client_pr), 2),
                        "valeur": round(float(montant_code_prime), 2),
                        "categorie_client": recap_categorie_client,
                        "name": {
                            "fr": "Code fidélité",
                            "en": "Loyalty code",
                            "ar": "رمز الوفاء",
                        },
                        "color": recap_code_fidelite_color,
                        "badge": None,
                    }
                elif promo_code_fidelite:
                    recap_code_fidelite = {
                        "is_code_fidelite": True,
                        "pourcentage": round(float(promotion_value), 2),
                        "valeur": round(float(montant_promotion), 2),
                        "categorie_client": recap_categorie_client,
                        "name": {
                            "fr": "Code fidélité",
                            "en": "Loyalty code",
                            "ar": "رمز الوفاء",
                        },
                        "color": "green",
                        "badge": None,
                    }
                else:
                    recap_code_fidelite = {
                        "is_code_fidelite": False,
                    }

                # ── Promotion dynamique (remplissage du planning) ──
                pourcentage_avant_dyn = float(percentage or 0)
                montant_avant_dyn = float(montant_promotion or 0)
                is_promo_dynamique = False
                if promo_code_fidelite:
                    promo_name_vehicule = "Code fidélité"
                else:
                    promo_name_vehicule = promotion_name
                # PERF : même règle que promo_dynamique_pourcentage, via vehicules_trou (calculé une fois)
                pourcentage_dyn = float(tarif_dyn.pourcentage) if vehicle.id in vehicules_trou else 0
                nouveau_pourcentage = appliquer_promo_dynamique(percentage, pourcentage_dyn, tarif_dyn.limit_pourcentage if tarif_dyn else None)
                if nouveau_pourcentage > float(percentage or 0):
                    is_promo_dynamique = True
                    if not percentage:
                        promo_name_vehicule = tarif_dyn.name
                    promotion = "yes"
                    percentage = nouveau_pourcentage
                    montant_promotion = prix_jour * percentage / 100 * total_days
                    if is_prime:
                        montant_code_prime = montant_promotion
                    total_red = total_primary + (((100 - percentage) * prix_jour / 100) * total_days)
                    prix_unitaire_red = total_red / total_days

                # Offre dynamique : uniquement la part ajoutée par la promotion dynamique
                if is_promo_dynamique:
                    recap_offre_dynamique = {
                        "is_offre_dynamique": True,
                        "pourcentage": round(float(percentage) - pourcentage_avant_dyn, 2),
                        "valeur": round(float(montant_promotion) - montant_avant_dyn, 2),
                        "name": {
                            "fr": "Offre Dynamique",
                            "en": "Dynamic Offer",
                            "ar": "عرض ديناميكي",
                        },
                        "color": "green",
                        "badge": {
                            "icon": "⚡",
                            "text": {
                                "fr": "FLASH",
                                "en": "FLASH",
                                "ar": "FLASH",
                            },
                        },
                    }
                else:
                    recap_offre_dynamique = {
                        "is_offre_dynamique": False,
                    }

                solde_anterieur = 0
                if float(client_sold) > 0 : 
                    promotion = "yes"
                    is_solde = True
                    solde_anterieur = client_sold
                    cumul = bool(percentage and percentage > 0)
                    if not cumul:
                        montant_promotion = solde_anterieur
                        percentage = round(float(client_sold) * 100 / float(total_brut),2)
                    # Solde soustrait en plus de la promo / réduction client (minimum 5 €)
                    total_avant_solde = float(total_red)
                    total_red = max(total_avant_solde - float(client_sold), 5)
                    prix_unitaire_red = float(total_red) / float(total_days)
                    # Cumul : pourcentage total = (montant promo + solde consommé) / prix de la location
                    base_location = float(prix_jour) * float(total_days)
                    if cumul and base_location > 0:
                        solde_consomme = total_avant_solde - float(total_red)
                        percentage = round((float(montant_promotion) + solde_consomme) * 100 / base_location, 2)
                    # Solde réellement consommé sur cette location : le reste du solde est conservé pour le client
                    solde_consomme = max(total_avant_solde - float(total_red), 0)
                    solde_anterieur = round(solde_consomme, 2)
                    if not cumul:
                        montant_promotion = solde_anterieur
                        percentage = round(solde_consomme * 100 / float(total_brut), 2) if float(total_brut) > 0 else 0
                    # Pourcentage affiché plafonné à 100 %
                    percentage = min(float(percentage), 100)
                
                if int(prime_red) > 0 :
                    promotion = "yes"
                    is_parrainage = True
                    montant_code_prime = prime_red
                    montant_promotion = montant_code_prime
                    percentage = round(float(prime_red) * 100 / float(total_brut),2)
                    total_red = float(total_brut) - float(prime_red)
                    prix_unitaire_red = float(prix_unitaire) - (float(prime_red) / float(total_days))
                
                # Récompense parrainage : montant déduit directement (code parrainage)
                if is_parrainage and prime_red and float(prime_red) > 0:
                    recap_recompense_parrainage = {
                        "is_recompense_parrainage": True,
                        "valeur": round(float(prime_red), 2),
                        "name": {
                            "fr": "Récompense Parrainage",
                            "en": "Referral Reward",
                            "ar": "مكافأة الإحالة",
                        },
                        "color": "black",
                        "badge": None,
                    }
                else:
                    recap_recompense_parrainage = {
                        "is_recompense_parrainage": False,
                    }

                if solde_anterieur and float(solde_anterieur) > 0:
                    recap_solde_anterieur = {
                        "is_solde": True,
                        "valeur": round(float(solde_anterieur), 2),
                        "name": {
                            "fr": "Solde antérieur",
                            "en": "Previous balance",
                            "ar": "الرصيد السابق",
                        },
                        "color": "black",
                        "badge": None,
                    }
                else:
                    recap_solde_anterieur = {
                        "is_solde": False,
                    }

                modeles_ajoutes.add(vehicle.modele.id)

                if vehicle.categorie.id == base_a_category :

                    result.append({
                        "promotion": promotion,
                        "percentage": round(percentage, 2),
                        "promotion_name":promo_name_vehicule,
                        "is_promo":True if not is_parrainage and not is_prime and percentage and percentage > 0 else False,
                        "is_prime": is_prime,
                        "is_parrainage": is_parrainage,
                        "is_sold":is_solde,
                        "is_promo_dynamique":is_promo_dynamique,
                        "montant_promotion":montant_promotion,
                        "montant_code_prime":montant_code_prime,
                        "solde_anterieur":solde_anterieur,
                        "currency": "EUR",
                        "modele_id": vehicle.modele.id,
                        "categorie":vehicle.categorie.id,
                        "total": total_brut,
                        "last_total":total_red,
                        "prix": prix_unitaire,
                        "last_prix": prix_unitaire_red,
                        "klm_name": opt_klm_name ,
                        "klm_name_en": opt_klm_name_en ,
                        "klm_name_ar": opt_klm_name_ar ,
                        "klm_type_tarif": opt_klm_type_tarif ,
                        "klm_price": opt_klm_unit,
                        "klm_total": opt_klm_total,
                        "klm_limit":opt_klm_limit,
                        "klm_penalite":opt_klm_penalite,
                        "carburant_name": opt_carburant_name,
                        "carburant_name_en": opt_carburant_name_en,
                        "carburant_name_ar": opt_carburant_name_ar,
                        "carburant_type_tarif": opt_carburant_type_tarif,
                        "carburant_price": opt_carburant_unit,
                        "carburant_total": opt_carburant_total,
                        "nd_driver_name": opt_nd_driver_name,
                        "nd_driver_name_en": opt_nd_driver_name_en,
                        "nd_driver_name_ar": opt_nd_driver_name_ar,
                        "nd_driver_type_tarif": opt_nd_driver_type_tarif,
                        "nd_driver_price": opt_nd_driver_unit,
                        "nd_driver_total": opt_nd_driver_total,
                        "paiement_name": opt_payment_name,
                        "paiement_name_en": opt_payment_name_en,
                        "paiement_name_ar": opt_payment_name_ar,
                        "paiement_type_tarif": opt_payment_type_tarif,
                        "paiement_price": opt_payment_unit,
                        "payer_maintenant":prix_jour,
                        "paiement_total": opt_payment_total,
                        "sb_5_name": opt_siege_a_name,
                        "sb_5_name_en": opt_siege_a_name_en,
                        "sb_5_name_ar": opt_siege_a_name_ar,
                        "sb_5_type_tarif": opt_siege_a_type_tarif,
                        "sb_5_price": opt_siege_a_unit,
                        "sb_5_total": opt_siege_a_total,
                        "sb_13_name": opt_siege_b_name,
                        "sb_13_name_en": opt_siege_b_name_en,
                        "sb_13_name_ar": opt_siege_b_name_ar,
                        "sb_13_type_tarif": opt_siege_b_type_tarif,
                        "sb_13_price": opt_siege_b_unit,
                        "sb_13_total": opt_siege_b_total,
                        "sb_18_name": opt_siege_c_name,
                        "sb_18_name_en": opt_siege_c_name_en,
                        "sb_18_name_ar": opt_siege_c_name_ar,
                        "sb_18_type_tarif": opt_siege_c_type_tarif,
                        "sb_18_price": opt_siege_c_unit,
                        "sb_18_total": opt_siege_c_total,
                         "base_protection_name": base_a_name,
                        "base_protection_name_en": base_a_name_en,
                        "base_protection_name_ar": base_a_name_ar,
                        "base_protection_type_tarif": base_a_type_tarif,
                        "base_protection_price": base_a_unit,
                        "base_protection_total": base_a_total,
                        "base_protection_caution": base_a_caution,
                        "standart_protection_name": standart_a_name,
                        "standart_protection_name_en": standart_a_name_en,
                        "standart_protection_name_ar": standart_a_name_ar,
                        "standart_protection_type_tarif": standart_a_type_tarif,
                        "standart_protection_price": standart_a_unit,
                        "standart_protection_total": standart_a_total,
                        "standart_protection_caution": standart_a_caution,
                        "max_protection_name": max_a_name,
                        "max_protection_name_en": max_a_name_en,
                        "max_protection_name_ar": max_a_name_ar,
                        "max_protection_type_tarif": max_a_type_tarif,
                        "max_protection_price": max_a_unit,
                        "max_protection_total": max_a_total,
                        "max_protection_caution": max_a_caution,
                        'id': vehicle.id,
                        'model_name': vehicle.model_name,
                        'nombre_deplace': vehicle.nombre_deplace,
                        'nombre_de_bagage': vehicle.nombre_de_bagage,
                        'nombre_de_porte': vehicle.nombre_de_porte,
                        'boite_vitesse': vehicle.boite_vitesse,
                        'carburant': vehicle.carburant,
                        'marketing_text_fr': vehicle.marketing_text_fr,
                        'description': vehicle.modele.description_fr,
                        'description_en': vehicle.modele.description_en,
                        'description_ar': vehicle.modele.description_ar,
                        'photo_link': vehicle.photo_link,
                        'photo_link_nd': vehicle.photo_link_nd,
                        'age_min': vehicle.age_min,
                        'sticker': vehicle.sticker,
                        'vehicule_type':vehicle.modele.vehicule_type,
                        "date_annulation":date_annulation,
                        "hors_zone":hors_zone,
                        "hors_ville":hors_ville,
                        "recap": {
                            "bail_de_location": round(total_brut, 2),
                            "nombre_de_jours": total_days,
                            "type_de_paiement": type_de_paiement,
                            "categorie_client": recap_categorie_client,
                            "plein_carburant": recap_plein_carburant,
                            "kilometrage_illimite": recap_klm_illimite,
                            "deuxieme_conducteur": recap_deuxieme_conducteur,
                            "siege_bebe_5": recap_siege_bebe_5,
                            "siege_bebe_13": recap_siege_bebe_13,
                            "siege_bebe_18": recap_siege_bebe_18,
                            "solde_anterieur": recap_solde_anterieur,
                            "promotion": recap_promotion,
                            "code_fidelite": recap_code_fidelite,
                            "offre_dynamique": recap_offre_dynamique,
                            "recompense_parrainage": recap_recompense_parrainage,
                            "protection_basique": recap_protection_basique_a,
                            "protection_standard": recap_protection_standard_a,
                            "protection_maximale": recap_protection_maximale_a,
                        },
                    })

                
                if vehicle.categorie.id == base_b_category :
                    result.append({
                        "promotion": promotion,
                        "percentage": round(percentage, 2),
                        "promotion_name":promo_name_vehicule,
                        "is_promo":True if not is_parrainage and not is_prime and percentage and percentage > 0 else False,
                        "is_prime": is_prime,
                        "is_parrainage": is_parrainage,
                        "is_sold":is_solde,
                        "is_promo_dynamique":is_promo_dynamique,
                        "montant_promotion":montant_promotion,
                        "montant_code_prime":montant_code_prime,
                        "solde_anterieur":solde_anterieur,
                        "currency": "EUR",
                        "modele_id": vehicle.modele.id,
                        "categorie":vehicle.categorie.id,
                        "total": total_brut,
                        "last_total":total_red,
                        "prix": prix_unitaire,
                        "last_prix": prix_unitaire_red,
                        "klm_name": opt_klm_b_name ,
                        "klm_name_en": opt_klm_b_name_en ,
                        "klm_name_ar": opt_klm_b_name_ar ,
                        "klm_type_tarif": opt_klm_b_type_tarif ,
                        "klm_price": opt_klm_b_unit,
                        "klm_total": opt_klm_b_total,
                        "klm_limit":opt_klm_b_limit,
                        "klm_penalite":opt_klm_b_penalite,
                         "carburant_name": opt_carburant_name,
                        "carburant_name_en": opt_carburant_name_en,
                        "carburant_name_ar": opt_carburant_name_ar,
                        "carburant_type_tarif": opt_carburant_type_tarif,
                        "carburant_price": opt_carburant_unit,
                        "carburant_total": opt_carburant_total,
                        "nd_driver_name": opt_nd_driver_name,
                        "nd_driver_name_en": opt_nd_driver_name_en,
                        "nd_driver_name_ar": opt_nd_driver_name_ar,
                        "nd_driver_type_tarif": opt_nd_driver_type_tarif,
                        "nd_driver_price": opt_nd_driver_unit,
                        "nd_driver_total": opt_nd_driver_total,
                        "paiement_name": opt_payment_name,
                        "paiement_name_en": opt_payment_name_en,
                        "paiement_name_ar": opt_payment_name_ar,
                        "paiement_type_tarif": opt_payment_type_tarif,
                        "paiement_price": opt_payment_unit,
                        "payer_maintenant":prix_jour,
                        "paiement_total": opt_payment_total,
                        "sb_5_name": opt_siege_a_name,
                        "sb_5_name_en": opt_siege_a_name_en,
                        "sb_5_name_ar": opt_siege_a_name_ar,
                        "sb_5_type_tarif": opt_siege_a_type_tarif,
                        "sb_5_price": opt_siege_a_unit,
                        "sb_5_total": opt_siege_a_total,
                        "sb_13_name": opt_siege_b_name,
                        "sb_13_name_en": opt_siege_b_name_en,
                        "sb_13_name_ar": opt_siege_b_name_ar,
                        "sb_13_type_tarif": opt_siege_b_type_tarif,
                        "sb_13_price": opt_siege_b_unit,
                        "sb_13_total": opt_siege_b_total,
                        "sb_18_name": opt_siege_c_name,
                        "sb_18_name_en": opt_siege_c_name_en,
                        "sb_18_name_ar": opt_siege_c_name_ar,
                        "sb_18_type_tarif": opt_siege_c_type_tarif,
                        "sb_18_price": opt_siege_c_unit,
                        "sb_18_total": opt_siege_c_total,
                        "base_protection_name": base_b_name,
                        "base_protection_name_en": base_b_name_en,
                        "base_protection_name_ar": base_b_name_ar,
                        "base_protection_type_tarif": base_b_type_tarif,
                        "base_protection_price": base_b_unit,
                        "base_protection_total": base_b_total,
                        "base_protection_caution": base_b_caution,
                        "standart_protection_name": standart_b_name,
                        "standart_protection_name_en": standart_b_name_en,
                        "standart_protection_name_ar": standart_b_name_ar,
                        "standart_protection_type_tarif": standart_b_type_tarif,
                        "standart_protection_price": standart_b_unit,
                        "standart_protection_total": standart_b_total,
                        "standart_protection_caution": standart_b_caution,
                        "max_protection_name": max_b_name,
                        "max_protection_name_en": max_b_name_en,
                        "max_protection_name_ar": max_b_name_ar,
                        "max_protection_type_tarif": max_b_type_tarif,
                        "max_protection_price": max_b_unit,
                        "max_protection_total": max_b_total,
                        "max_protection_caution": max_b_caution,
                        'id': vehicle.id,
                        'model_name': vehicle.model_name,
                        'nombre_deplace': vehicle.nombre_deplace,
                        'nombre_de_bagage': vehicle.nombre_de_bagage,
                        'nombre_de_porte': vehicle.nombre_de_porte,
                        'boite_vitesse': vehicle.boite_vitesse,
                        'carburant': vehicle.carburant,
                        'marketing_text_fr': vehicle.marketing_text_fr,
                        'description': vehicle.modele.description_fr,
                        'description_en': vehicle.modele.description_en,
                        'description_ar': vehicle.modele.description_ar,
                        'photo_link': vehicle.photo_link,
                        'photo_link_nd': vehicle.photo_link_nd,
                        'age_min': vehicle.age_min,
                        'sticker': vehicle.sticker,
                        'vehicule_type':vehicle.modele.vehicule_type,
                        "date_annulation":date_annulation,
                        "hors_zone":hors_zone,
                        "hors_ville":hors_ville,
                        "recap": {
                            "bail_de_location": round(total_brut, 2),
                            "nombre_de_jours": total_days,
                            "type_de_paiement": type_de_paiement,
                            "categorie_client": recap_categorie_client,
                            "plein_carburant": recap_plein_carburant,
                            "kilometrage_illimite": recap_klm_illimite_b,
                            "deuxieme_conducteur": recap_deuxieme_conducteur,
                            "siege_bebe_5": recap_siege_bebe_5,
                            "siege_bebe_13": recap_siege_bebe_13,
                            "siege_bebe_18": recap_siege_bebe_18,
                            "solde_anterieur": recap_solde_anterieur,
                            "promotion": recap_promotion,
                            "code_fidelite": recap_code_fidelite,
                            "offre_dynamique": recap_offre_dynamique,
                            "recompense_parrainage": recap_recompense_parrainage,
                            "protection_basique": recap_protection_basique_b,
                            "protection_standard": recap_protection_standard_b,
                            "protection_maximale": recap_protection_maximale_b,
                        },
                    })

                if vehicle.categorie.id == base_c_category :
                    result.append({
                        "promotion": promotion,
                        "percentage": round(percentage, 2),
                        "promotion_name":promo_name_vehicule,
                        "is_promo":True if not is_parrainage and not is_prime and percentage and percentage > 0 else False,
                        "is_prime": is_prime,
                        "is_parrainage": is_parrainage,
                        "is_sold":is_solde,
                        "is_promo_dynamique":is_promo_dynamique,
                        "montant_promotion":montant_promotion,
                        "montant_code_prime":montant_code_prime,
                        "solde_anterieur":solde_anterieur,
                        "currency": "EUR",
                        "modele_id": vehicle.modele.id,
                        "categorie":vehicle.categorie.id,
                        "total": total_brut,
                        "last_total":total_red,
                        "prix": prix_unitaire,
                        "last_prix": prix_unitaire_red,
                        "klm_name": opt_klm_c_name ,
                        "klm_type_tarif": opt_klm_c_type_tarif ,
                        "klm_price": opt_klm_c_unit,
                        "klm_total": opt_klm_c_total,
                        "klm_limit":opt_klm_c_limit,
                        "klm_penalite":opt_klm_c_penalite,
                         "carburant_name": opt_carburant_name,
                        "carburant_name_en": opt_carburant_name_en,
                        "carburant_name_ar": opt_carburant_name_ar,
                        "carburant_type_tarif": opt_carburant_type_tarif,
                        "carburant_price": opt_carburant_unit,
                        "carburant_total": opt_carburant_total,
                        "nd_driver_name": opt_nd_driver_name,
                        "nd_driver_name_en": opt_nd_driver_name_en,
                        "nd_driver_name_ar": opt_nd_driver_name_ar,
                        "nd_driver_type_tarif": opt_nd_driver_type_tarif,
                        "nd_driver_price": opt_nd_driver_unit,
                        "nd_driver_total": opt_nd_driver_total,
                        "paiement_name": opt_payment_name,
                        "paiement_name_en": opt_payment_name_en,
                        "paiement_name_ar": opt_payment_name_ar,
                        "paiement_type_tarif": opt_payment_type_tarif,
                        "paiement_price": opt_payment_unit,
                        "payer_maintenant":prix_jour,
                        "paiement_total": opt_payment_total,
                        "sb_5_name": opt_siege_a_name,
                        "sb_5_name_en": opt_siege_a_name_en,
                        "sb_5_name_ar": opt_siege_a_name_ar,
                        "sb_5_type_tarif": opt_siege_a_type_tarif,
                        "sb_5_price": opt_siege_a_unit,
                        "sb_5_total": opt_siege_a_total,
                        "sb_13_name": opt_siege_b_name,
                        "sb_13_name_en": opt_siege_b_name_en,
                        "sb_13_name_ar": opt_siege_b_name_ar,
                        "sb_13_type_tarif": opt_siege_b_type_tarif,
                        "sb_13_price": opt_siege_b_unit,
                        "sb_13_total": opt_siege_b_total,
                        "sb_18_name": opt_siege_c_name,
                        "sb_18_name_en": opt_siege_c_name_en,
                        "sb_18_name_ar": opt_siege_c_name_ar,
                        "sb_18_type_tarif": opt_siege_c_type_tarif,
                        "sb_18_price": opt_siege_c_unit,
                        "sb_18_total": opt_siege_c_total,
                        "base_protection_name": base_c_name,
                        "base_protection_type_tarif": base_c_type_tarif,
                        "base_protection_price": base_c_unit,
                        "base_protection_total": base_c_total,
                        "base_protection_caution": base_c_caution,
                        "standart_protection_name": standart_c_name,
                        "standart_protection_type_tarif": standart_c_type_tarif,
                        "standart_protection_price": standart_c_unit,
                        "standart_protection_total": standart_c_total,
                        "standart_protection_caution": standart_c_caution,
                        "max_protection_name": max_c_name,
                        "max_protection_type_tarif": max_c_type_tarif,
                        "max_protection_price": max_c_unit,
                        "max_protection_total": max_c_total,
                        "max_protection_caution": max_c_caution,
                        'id': vehicle.id,
                        'model_name': vehicle.model_name,
                        'nombre_deplace': vehicle.nombre_deplace,
                        'nombre_de_bagage': vehicle.nombre_de_bagage,
                        'nombre_de_porte': vehicle.nombre_de_porte,
                        'boite_vitesse': vehicle.boite_vitesse,
                        'carburant': vehicle.carburant,
                        'marketing_text_fr': vehicle.marketing_text_fr,
                        'description': vehicle.modele.description_fr,
                        'description_en': vehicle.modele.description_en,
                        'description_ar': vehicle.modele.description_ar,
                        'photo_link': vehicle.photo_link,
                        'photo_link_nd': vehicle.photo_link_nd,
                        'age_min': vehicle.age_min,
                        'sticker': vehicle.sticker,
                        'vehicule_type':vehicle.modele.vehicule_type,
                        "date_annulation":date_annulation,
                        "hors_zone":hors_zone,
                        "hors_ville":hors_ville,
                        "recap": {
                            "bail_de_location": round(total_brut, 2),
                            "nombre_de_jours": total_days,
                            "type_de_paiement": type_de_paiement,
                            "categorie_client": recap_categorie_client,
                            "plein_carburant": recap_plein_carburant,
                            "kilometrage_illimite": recap_klm_illimite_c,
                            "deuxieme_conducteur": recap_deuxieme_conducteur,
                            "siege_bebe_5": recap_siege_bebe_5,
                            "siege_bebe_13": recap_siege_bebe_13,
                            "siege_bebe_18": recap_siege_bebe_18,
                            "solde_anterieur": recap_solde_anterieur,
                            "promotion": recap_promotion,
                            "code_fidelite": recap_code_fidelite,
                            "offre_dynamique": recap_offre_dynamique,
                            "recompense_parrainage": recap_recompense_parrainage,
                            "protection_basique": recap_protection_basique_c,
                            "protection_standard": recap_protection_standard_c,
                            "protection_maximale": recap_protection_maximale_c,
                        },
                    })

    if not result:
        return {"message": "Aucun véhicule disponible pour cette période"}

    result.sort(key=lambda x: x["last_total"])
    return result

            







    


    

        
 






# =============================================================================
# Nouveau flux compte client : envoi OTP -> verification OTP -> infos compte
# Coexiste avec otp_send / otp_verify ci-dessus, qui restent inchanges.
# =============================================================================

OTP_VALIDITY_MINUTES = 5
OTP_MAX_ATTEMPTS = 3

# Champs jamais renvoyes par get_account_info : ce sont les identifiants de
# connexion eux-memes.
ACCOUNT_HIDDEN_FIELDS = {'otp', 'otp_created_at', 'otp_attempts'}


def _find_client_by_email(email):
    """
    Retrouve le client a partir de son email.
    Insensible a la casse, et si plusieurs comptes partagent l'adresse on
    prend le plus ancien (id le plus petit) pour que le resultat soit stable
    d'un appel a l'autre.
    """
    if not email:
        return None
    return ListeClient.objects.filter(email__iexact=email.strip()).order_by('id').first()


def _aware(dt):
    """Securise les dates ecrites en base par Odoo, qui peuvent etre naives."""
    if dt is not None and timezone.is_naive(dt):
        return timezone.make_aware(dt, dt_timezone.utc)
    return dt


def send_otp_code(email):
    """
    Etape 1 : genere un OTP et l'envoie par mail.
    Retourne (True, None) si l'envoi a reussi, sinon (False, motif).
    """
    client = _find_client_by_email(email)
    if client is None:
        return False, "unknown_email"

    otp_code = f"{random.randint(100000, 999999)}"
    client.otp = otp_code
    client.otp_created_at = timezone.now()
    client.otp_attempts = 0
    client.save(update_fields=['otp', 'otp_created_at', 'otp_attempts'])

    html_message = render_to_string('email/otp_email.html', {
        'client': client.nom,
        'client_prenom': client.prenom,
        'otp_code': otp_code,
    })

    try:
        send_mail(
            f"Votre code OTP {otp_code}",
            strip_tags(html_message),
            settings.DEFAULT_FROM_EMAIL,
            [client.email],
            html_message=html_message,
            fail_silently=False,
        )
    except Exception as e:
        return False, f"mail_error: {e}"

    return True, None


def check_otp_code(email, otp):
    """
    Etape 2 : verifie le code.
    Succes  -> {"success": True, "client_id": int, "token": str}
    Echec   -> {"success": False, "error": <motif>}
    """
    client = _find_client_by_email(email)
    if client is None:
        return {"success": False, "error": "unknown_email"}

    if not client.otp or not client.otp_created_at:
        return {"success": False, "error": "no_pending_otp"}

    def _clear():
        client.otp = None
        client.otp_created_at = None
        client.otp_attempts = 0
        client.save(update_fields=['otp', 'otp_created_at', 'otp_attempts'])

    # Peremption d'abord : un code juste mais expire doit etre refuse.
    age = timezone.now() - _aware(client.otp_created_at)
    if age > timedelta(minutes=OTP_VALIDITY_MINUTES):
        _clear()
        return {"success": False, "error": "expired"}

    if str(client.otp) != str(otp).strip():
        attempts = (client.otp_attempts or 0) + 1
        if attempts >= OTP_MAX_ATTEMPTS:
            _clear()
            return {"success": False, "error": "too_many_attempts"}
        client.otp_attempts = attempts
        client.save(update_fields=['otp_attempts'])
        return {
            "success": False,
            "error": "incorrect",
            "attempts_left": OTP_MAX_ATTEMPTS - attempts,
        }

    # Code bon et encore valide : on brule l'OTP et on delivre le token.
    _clear()
    return {
        "success": True,
        "client_id": client.id,
        "token": generate_account_token(client.id),
    }


def get_account_info(client_id):
    """
    Etape 3 : tous les champs de ListeClient pour ce client, sauf les champs
    OTP. Retourne None si le client n'existe plus.
    """
    client = ListeClient.objects.filter(id=client_id).first()
    if client is None:
        return None

    return {
        field.attname: getattr(client, field.attname)
        for field in ListeClient._meta.fields
        if field.name not in ACCOUNT_HIDDEN_FIELDS
    }


# =============================================================================
# Nouveau flux "ma reservation" : otp-send -> otp-verify -> detail
# Le token delivre est le MEME que celui du flux compte (meme signeur, meme
# charge utile client_id), il fonctionne donc indifferemment sur les deux.
# search-ma-reservation/ et ses services restent inchanges.
# =============================================================================

def _find_reservation(ref, email):
    """
    La reference ET l'email doivent correspondre, sinon rien.
    C'est ce couple qui autorise l'envoi de l'OTP.
    """
    if not ref or not email:
        return None
    return Reservation.objects.filter(
        name=str(ref).strip(), email__iexact=email.strip()
    ).order_by('id').first()


def send_reservation_otp(email, ref):
    """
    Etape 1 : verifie le couple (reference, email) puis envoie l'OTP.
    Retourne (True, None) ou (False, motif).
    """
    if _find_reservation(ref, email) is None:
        return False, "no_match"

    envoye, motif = send_otp_code(email)
    # Reservation trouvee mais aucune fiche client sur cet email : on ne
    # distingue pas le cas cote client, ca reviendrait a confirmer la reference.
    if not envoye and motif == "unknown_email":
        return False, "no_match"
    return envoye, motif


def get_reservation_for_client(client_id, ref, country_code):

    client = ListeClient.objects.filter(id=client_id).first()
    if client is None:
        return None, "client_not_found"

    reservation = Reservation.objects.filter(name=str(ref).strip()).first()
    if reservation is None:
        return None, "not_found"

    # Le rapprochement se fait sur la fiche client OU sur l'email, pour couvrir
    # le cas de plusieurs fiches partageant la meme adresse.
    meme_fiche = reservation.client_id == client.id
    meme_email = bool(reservation.email and client.email) and \
        reservation.email.strip().lower() == client.email.strip().lower()
    if not (meme_fiche or meme_email):
        return None, "forbidden"

    # On repasse l'email de la reservation : c'est lui qui sert de filtre dans
    # protections() et option_ma_reservation().
    email = reservation.email
    return {
        "protections": protections(ref=reservation.name, email=email, country_code=country_code),
        "options": option_ma_reservation(ref=reservation.name, email=email, country_code=country_code),
        "results": ma_reservation_detail(ref=reservation.name, email=email, country_code=country_code),
    }, None


# ---------------------------------------------------------------------------
# Historique des modifications de réservation (journal Odoo, INSERT uniquement)
# ---------------------------------------------------------------------------
def snapshot_historique_reservation(reservation):
    """Relève lieu_depart, lieu_retour, date_heure_debut, date_heure_fin."""
    return {
        "lieu_depart": reservation.lieu_depart,
        "lieu_retour": reservation.lieu_retour,
        "date_heure_debut": reservation.date_heure_debut,
        "date_heure_fin": reservation.date_heure_fin,
    }


def _historique_format_date(dt):
    if not dt:
        return None
    from zoneinfo import ZoneInfo
    if timezone.is_naive(dt):
        dt = make_aware(dt, dt_timezone.utc)
    return timezone.localtime(dt, ZoneInfo("Africa/Algiers")).strftime("%d/%m/%Y %H:%M")


def enregistrer_historique_reservation(reservation, avant, apres, did_by):
    """
    Écrit reservation_historique + reservation_historique_ligne.
    did_by présent et non vide -> backoffice, sinon client.
    À appeler dans la même transaction que la mise à jour de la réservation.
    """
    from django.db import connection

    lieux_modifies = []
    for champ, libelle in [("lieu_depart", "Lieu de départ"), ("lieu_retour", "Lieu de retour")]:
        old = avant.get(champ)
        new = apres.get(champ)
        old_id = old.id if old else None
        new_id = new.id if new else None
        if old_id != new_id:
            lieux_modifies.append({
                "champ": champ,
                "champ_libelle": libelle,
                "valeur_avant": old.name if old else None,
                "valeur_apres": new.name if new else None,
            })

    dates_modifiees = []
    for champ, libelle in [("date_heure_debut", "Date de départ"), ("date_heure_fin", "Date de retour")]:
        old = avant.get(champ)
        new = apres.get(champ)
        if old != new:
            dates_modifiees.append({
                "champ": champ,
                "champ_libelle": libelle,
                "valeur_avant": _historique_format_date(old),
                "valeur_apres": _historique_format_date(new),
            })

    if not lieux_modifies and not dates_modifiees:
        print(f"[HISTORIQUE] reservation {reservation.id} : aucune différence, rien écrit")
        return

    # Auteur
    user_id = None
    client_id = None
    if did_by not in (None, "", "None", "null"):
        auteur_type = "backoffice"
        user_id = int(did_by)
        auteur_role = "Back-office"
        auteur_nom = None
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT p.name FROM res_users u JOIN res_partner p ON p.id = u.partner_id WHERE u.id = %s",
                [user_id],
            )
            row = cursor.fetchone()
            if row:
                auteur_nom = row[0]
    else:
        auteur_type = "client"
        client = reservation.client
        client_id = client.id if client else None
        auteur_role = "Espace client"
        auteur_nom = None
        if client:
            prenom = (client.prenom or "").strip()
            nom = (client.nom or "").strip()
            if prenom and nom:
                auteur_nom = f"{prenom} {nom[0].upper()}."
            else:
                auteur_nom = prenom or nom or None

    date_action = timezone.now()

    for action, lignes in [("modif_location", lieux_modifies), ("modif_dates", dates_modifiees)]:
        if not lignes:
            continue
        historique = ReservationHistorique.objects.create(
            reservation_id=reservation.id,
            date_action=date_action,
            auteur_type=auteur_type,
            user_id=user_id,
            client_id=client_id,
            auteur_nom=auteur_nom,
            auteur_role=auteur_role,
            action=action,
            rubrique="location",
            create_uid=user_id,
            create_date=date_action,
            write_uid=user_id,
            write_date=date_action,
        )
        for ligne in lignes:
            ReservationHistoriqueLigne.objects.create(
                historique=historique,
                champ=ligne["champ"],
                champ_libelle=ligne["champ_libelle"],
                valeur_avant=ligne["valeur_avant"],
                valeur_apres=ligne["valeur_apres"],
                reservation_id=reservation.id,
                date_action=date_action,
                rubrique="location",
                auteur_type=auteur_type,
                create_uid=user_id,
                create_date=date_action,
                write_uid=user_id,
                write_date=date_action,
            )
        print(f"[HISTORIQUE] reservation {reservation.id} : {action} ({len(lignes)} ligne(s)) par {auteur_type} {auteur_nom}")


# ---------------------------------------------------------------------------
# Changer le véhicule d'une réservation (back-office Odoo)
# Disponibilité : get_available_vehicles (même règle que search_result_vehicule)
# Prix : search_result_vehicule (même calcul que la recherche), champs = ceux de add_reservation_post_view
# ---------------------------------------------------------------------------
CV_CODES_KLM = ["KLM_ILLIMITED", "KLM_ILLIMITED_B", "KLM_ILLIMITED_C"]


def _cv_decimal(valeur):
    return Decimal(str(round(float(valeur or 0), 2)))


def _cv_local_naive(dt):
    """Datetime de la base (UTC) -> heure locale Africa/Algiers sans fuseau."""
    if timezone.is_naive(dt):
        dt = make_aware(dt, dt_timezone.utc)
    return timezone.localtime(dt).replace(tzinfo=None, second=0, microsecond=0)


def cv_raison_indisponible(vehicule, debut_local, fin_local, zone_id):
    """Texte affiché à l'agent quand get_available_vehicles ne renvoie pas le véhicule."""
    if not vehicule.active_test:
        return f"Le véhicule {vehicule.numero} n'est pas actif."
    if vehicule.zone_id != int(zone_id):
        return f"Le véhicule {vehicule.numero} n'est pas dans la zone de la réservation."
    if vehicule.date_debut_service and vehicule.date_debut_service > debut_local.date():
        return f"Le véhicule {vehicule.numero} n'est en service qu'à partir du {vehicule.date_debut_service.strftime('%d/%m/%Y')}."
    blocage = BlockCar.objects.filter(
        vehicule=vehicule,
        date_from__lte=fin_local.date(),
        date_to__gte=debut_local.date(),
    ).first()
    if blocage:
        return f"Véhicule bloqué du {blocage.date_from.strftime('%d/%m/%Y')} au {blocage.date_to.strftime('%d/%m/%Y')}."
    debut_aware = make_aware(debut_local)
    fin_aware = make_aware(fin_local)
    conflit = Reservation.objects.filter(
        vehicule=vehicule,
        status="confirmee",
        etat_reservation__in=["reserve", "loue"],
        date_heure_debut__lt=fin_aware + timedelta(hours=24),
        date_heure_fin__gt=debut_aware - timedelta(hours=24),
    ).order_by('date_heure_debut').first()
    if conflit:
        return (f"Réservation {conflit.name} du {_cv_local_naive(conflit.date_heure_debut).strftime('%d/%m')} "
                f"au {_cv_local_naive(conflit.date_heure_fin).strftime('%d/%m')}")
    return "Le véhicule n'est pas disponible sur cette période."


def _cv_option_categorie(reservation, prefixe_champ, ancienne_option, codes, vehicule, total_days, avec_caution=False):
    """
    Options qui dépendent de la catégorie du véhicule (kilométrage illimité, protection) :
    même option dans la catégorie du nouveau véhicule. Une option offerte (total 0) reste offerte.
    """
    if ancienne_option is None:
        return {}
    if ancienne_option.categorie_id == vehicule.categorie_id:
        return {}
    nouvelle_option = Options.objects.filter(
        option_code__in=codes,
        zone=reservation.zone,
        categorie=vehicule.categorie,
    ).first()
    if not nouvelle_option:
        raise ValueError(f"Option « {ancienne_option.name} » introuvable pour la catégorie du nouveau véhicule.")
    offerte = not getattr(reservation, f"{prefixe_champ}_total")
    prix = 0 if offerte else float(nouvelle_option.prix or 0)
    total = 0 if offerte else (prix * total_days if nouvelle_option.type_tarif == "jour" else prix)
    champ_prix = "opt_klm_price" if prefixe_champ == "opt_klm" else "opt_protection_price"
    maj = {
        prefixe_champ: nouvelle_option,
        f"{prefixe_champ}_name": nouvelle_option.name,
        champ_prix: prix,
        f"{prefixe_champ}_total": _cv_decimal(total),
    }
    if avec_caution:
        maj["opt_protection_caution"] = _cv_decimal(nouvelle_option.caution or 0)
    return maj


def cv_calculer_prix(reservation, vehicule, debut_local, fin_local):
    """Nouveaux champs de prix (EUR) de la réservation avec le modèle du nouveau véhicule. N'écrit rien."""
    resultats = search_result_vehicule(
        reservation.lieu_depart_id,
        reservation.lieu_retour_id,
        debut_local.strftime("%Y-%m-%d"),
        debut_local.strftime("%H:%M"),
        fin_local.strftime("%Y-%m-%d"),
        fin_local.strftime("%H:%M"),
        reservation.client_id,
        None,
        None,
        vehicule_id_force=vehicule.id,
        ignorer_solde=True,
    )
    if not isinstance(resultats, list):
        message = resultats.get("message") if isinstance(resultats, dict) else None
        raise ValueError(f"Recalcul du tarif impossible : {message or 'aucun tarif trouvé'}.")
    ligne = next((r for r in resultats if r.get("id") == vehicule.id), None)
    if not ligne:
        raise ValueError("Recalcul du tarif impossible : aucun tarif pour ce modèle sur cette période.")

    total_days = (fin_local.date() - debut_local.date()).days
    prix_jour = float(ligne["payer_maintenant"] or 0)

    # Retour tardif : même règle que search_result_vehicule (déjà compris dans ligne["total"])
    retour_tard = 0
    heure_depart = debut_local.strftime("%H:%M")
    heure_retour = fin_local.strftime("%H:%M")
    duree = (float(heure_retour[:2]) + float(heure_retour[3:]) / 60) - (float(heure_depart[:2]) + float(heure_depart[3:]) / 60)
    for supplement in Supplement.objects.filter(valeur__gt=0):
        if duree > supplement.reatrd:
            retour_tard += (prix_jour * supplement.valeur) / 100

    # Options : on garde celles de la réservation ; kilométrage et protection suivent la catégorie
    champs = {}
    if reservation.opt_klm_id:
        champs.update(_cv_option_categorie(reservation, "opt_klm", reservation.opt_klm, CV_CODES_KLM, vehicule, total_days))
    if reservation.opt_protection_id and reservation.opt_protection.option_code:
        famille = reservation.opt_protection.option_code.rsplit("_", 1)[0]  # BASE_P / STANDART_P / MAX_P
        codes = [f"{famille}_1", f"{famille}_2", f"{famille}_3"]
        champs.update(_cv_option_categorie(reservation, "opt_protection", reservation.opt_protection, codes, vehicule, total_days, avec_caution=True))

    options_total = 0
    for champ in ["opt_klm_total", "opt_payment_total", "opt_protection_total", "opt_nd_driver_total",
                  "opt_plein_carburant_total", "opt_siege_a_total", "opt_siege_b_total", "opt_siege_c_total"]:
        valeur = champs[champ] if champ in champs else getattr(reservation, champ)
        options_total += float(valeur or 0)

    # Solde : même montant que celui déjà utilisé par la réservation (minimum 5 €)
    solde = float(reservation.solde_utilise or 0)
    total_afficher = float(ligne["total"] or 0)
    total_afficher_reduit = float(ligne["last_total"] or 0)
    if solde > 0:
        total_afficher_reduit = max(total_afficher_reduit - solde, 5)

    total = total_afficher + options_total
    total_reduit = total_afficher_reduit + options_total

    # Réduction appliquée (mêmes valeurs que add_reservation_post_view)
    percentage = float(ligne.get("percentage") or 0)
    if ligne.get("is_prime"):
        type_reduction = "prime_reduction"
    elif ligne.get("is_promo_dynamique"):
        type_reduction = "promotion_dynamique"
    elif percentage > 0:
        type_reduction = "promotion"
    else:
        type_reduction = None
    promotion = None
    if not ligne.get("is_prime") and ligne.get("promotion_name"):
        promotion = Promotion.objects.filter(name=ligne.get("promotion_name"), active_passive=True).order_by('-id').first()

    champs.update({
        "prix_jour": _cv_decimal(prix_jour),
        "nbr_jour_one": _cv_decimal(total_days),
        "retour_tard": _cv_decimal(retour_tard),
        "options_total": _cv_decimal(options_total),
        "total_afficher": _cv_decimal(total_afficher),
        "prix_jour_afficher": round(float(ligne["prix"] or 0), 2),
        "total_afficher_reduit": _cv_decimal(total_afficher_reduit),
        "prix_jour_afficher_reduit": round(total_afficher_reduit / total_days, 2) if total_days else 0,
        "total": _cv_decimal(total),
        "total_reduit": _cv_decimal(total_reduit),
        "total_reduit_euro": round(total_reduit, 2),
        "reduction": percentage if type_reduction else 0,
        "type_reduction": type_reduction,
        "valeur_reduction": int(round(percentage)) if type_reduction else 0,
        "promotion": promotion,
    })
    return champs


def cv_verifier(reservation, vehicule, recalcul_tarif):
    """Vérification commune aux deux endpoints. N'écrit rien."""
    reponse = {
        "is_available": "no",
        "raison": "",
        "old_total": round(float(reservation.total_reduit_euro or 0), 2),
        "new_total": round(float(reservation.total_reduit_euro or 0), 2),
        "ecart": 0.0,
        "sens": "aucun",
        "refund_amount": 0.0,
        "ancien_vehicule": reservation.vehicule.numero if reservation.vehicule else None,
        "nouveau_vehicule": vehicule.numero,
        "_prix": None,
    }
    if reservation.vehicule_id == vehicule.id:
        reponse["raison"] = "Le véhicule choisi est déjà celui de la réservation."
        return reponse

    debut_local = _cv_local_naive(reservation.date_heure_debut)
    fin_local = _cv_local_naive(reservation.date_heure_fin)
    maintenant = _cv_local_naive(timezone.now())

    # Location déjà commencée : le nouveau véhicule doit être libre à partir de maintenant
    debut_verif = maintenant if debut_local < maintenant else debut_local
    if debut_verif >= fin_local:
        reponse["raison"] = "La location est déjà terminée."
        return reponse

    zone_id = reservation.lieu_depart.zone_id
    disponibles = get_available_vehicles(
        debut_verif.strftime("%Y-%m-%d"), debut_verif.strftime("%H:%M"),
        fin_local.strftime("%Y-%m-%d"), fin_local.strftime("%H:%M"),
        zone_id, reservation.lieu_depart_id, reservation.lieu_retour_id,
    )
    if vehicule.id not in [v.id for v in disponibles]:
        reponse["raison"] = cv_raison_indisponible(vehicule, debut_verif, fin_local, zone_id)
        print(f"[CHANGER VEHICULE] {reservation.name} -> {vehicule.numero} NON dispo : {reponse['raison']}")
        return reponse

    if recalcul_tarif == "yes":
        try:
            prix = cv_calculer_prix(reservation, vehicule, debut_local, fin_local)
        except ValueError as e:
            reponse["raison"] = str(e)
            return reponse
        new_total = round(float(prix["total_reduit_euro"]), 2)
        ecart = round(new_total - reponse["old_total"], 2)
        montant_paye = float(reservation.montant_paye or 0)
        reponse["new_total"] = new_total
        reponse["ecart"] = ecart
        reponse["_prix"] = prix
        # Remboursement seulement si le client a déjà payé plus que le nouveau total
        if ecart < 0 and montant_paye > new_total:
            reponse["sens"] = "rembourser"
            reponse["refund_amount"] = round(montant_paye - new_total, 2)
        elif ecart > 0:
            reponse["sens"] = "payer"

    reponse["is_available"] = "yes"
    print(f"[CHANGER VEHICULE] {reservation.name} -> {vehicule.numero} dispo | old={reponse['old_total']} new={reponse['new_total']} sens={reponse['sens']}")
    return reponse


def enregistrer_historique_changement_vehicule(reservation, ancien_vehicule, nouveau_vehicule, did_by, total_avant=None, total_apres=None):
    """INSERT dans reservation_historique / reservation_historique_ligne. Renvoie l'id de l'action."""
    from django.db import connection

    user_id = int(did_by) if did_by not in (None, "", "None", "null") else None
    auteur_nom = None
    if user_id:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT p.name FROM res_users u JOIN res_partner p ON p.id = u.partner_id WHERE u.id = %s",
                [user_id],
            )
            row = cursor.fetchone()
            if row:
                auteur_nom = row[0]

    date_action = timezone.now()
    historique = ReservationHistorique.objects.create(
        reservation_id=reservation.id,
        date_action=date_action,
        auteur_type="backoffice",
        user_id=user_id,
        client_id=None,
        auteur_nom=auteur_nom,
        auteur_role="Back-office",
        action="changement_vehicule",
        rubrique="vehicule",
        create_uid=user_id,
        create_date=date_action,
        write_uid=user_id,
        write_date=date_action,
    )
    lignes = [
        ("vehicule", "Véhicule",
         ancien_vehicule.numero if ancien_vehicule else None, nouveau_vehicule.numero),
        ("modele", "Modèle",
         ancien_vehicule.modele.name if ancien_vehicule and ancien_vehicule.modele else None,
         nouveau_vehicule.modele.name if nouveau_vehicule.modele else None),
    ]
    if total_avant is not None and total_apres is not None and round(float(total_apres) - float(total_avant), 2) != 0:
        lignes.append(("total_reduit_euro", "Total (EUR)", f"{float(total_avant):.2f}", f"{float(total_apres):.2f}"))
    for champ, libelle, avant, apres in lignes:
        ReservationHistoriqueLigne.objects.create(
            historique=historique,
            champ=champ,
            champ_libelle=libelle,
            valeur_avant=avant,
            valeur_apres=apres,
            reservation_id=reservation.id,
            date_action=date_action,
            rubrique="vehicule",
            auteur_type="backoffice",
            create_uid=user_id,
            create_date=date_action,
            write_uid=user_id,
            write_date=date_action,
        )
    return historique.id


def cv_appliquer(ref, vehicule_id, recalcul_tarif, did_by):
    """Applique le changement de véhicule dans une seule transaction (verrou + revérification)."""
    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().filter(name=ref).first()
        if not reservation:
            return {"success": "no", "raison": "Réservation introuvable."}
        vehicule = Vehicule.objects.select_for_update(of=('self',)).select_related('modele', 'categorie').filter(id=vehicule_id).first()
        if not vehicule:
            return {"success": "no", "raison": "Véhicule introuvable."}
        # Verrou sur les réservations du nouveau véhicule
        list(Reservation.objects.select_for_update().filter(vehicule=vehicule).values_list('id', flat=True))

        verif = cv_verifier(reservation, vehicule, recalcul_tarif)
        if verif["is_available"] != "yes":
            return {"success": "no", "raison": verif["raison"]}

        ancien_vehicule = reservation.vehicule
        total_avant = float(reservation.total_reduit_euro or 0)

        champs = {
            "vehicule": vehicule,
            "modele": vehicule.modele,
            "categorie": vehicule.categorie,
            "carburant": vehicule.carburant,
            "model_name": vehicule.model_name,
            "marketing_text_fr": vehicule.marketing_text_fr,
            "photo_link": vehicule.photo_link,
            "photo_link_nd": vehicule.photo_link_nd,
            "nombre_deplace": vehicule.nombre_deplace,
            "nombre_de_porte": vehicule.nombre_de_porte,
            "nombre_de_bagage": vehicule.nombre_de_bagage,
            "boite_vitesse": vehicule.boite_vitesse,
            "age_min": vehicule.age_min,
            "date_debut_service": vehicule.date_debut_service,
            "date_fin_service": vehicule.date_fin_service,
            "matricule": vehicule.matricule,
            "numero": vehicule.numero,
        }
        if recalcul_tarif == "yes" and verif["_prix"]:
            champs.update(verif["_prix"])
        for champ, valeur in champs.items():
            setattr(reservation, champ, valeur)

        if recalcul_tarif == "yes" and verif["_prix"]:
            reservation.reste_payer = round(
                float(reservation.total_reduit_euro or 0)
                - float(reservation.total_revenue or 0)
                + float(reservation.total_refunds or 0)
                + float(reservation.total_penalites_livraison or 0)
                + float(reservation.total_degradation_limit or 0), 2)
            champs["reste_payer"] = reservation.reste_payer

        reservation.save(update_fields=list(champs.keys()))

        # Copies du véhicule dans les tables liées
        Prolongation.objects.filter(reservation=reservation).update(
            vehicule=vehicule, modele=vehicule.modele, categorie=vehicule.categorie)
        Livraison.objects.filter(reservation=reservation).update(
            vehicule=vehicule, modele=vehicule.modele, carburant=vehicule.carburant)

        # Remboursement (comme verify_and_do) si le client a payé plus que le nouveau total
        if verif["refund_amount"] and verif["refund_amount"] > 0:
            RefundTable.objects.create(
                reservation=reservation,
                amount=_cv_decimal(verif["refund_amount"]),
                status="en_attent",
                date=None,
                action_date=datetime.now(),
                note="Changement de véhicule",
            )

        historique_id = enregistrer_historique_changement_vehicule(
            reservation, ancien_vehicule, vehicule, did_by,
            total_avant if recalcul_tarif == "yes" else None,
            reservation.total_reduit_euro if recalcul_tarif == "yes" else None,
        )
        print(f"[CHANGER VEHICULE] {reservation.name} : {ancien_vehicule.numero if ancien_vehicule else None} -> {vehicule.numero} OK | historique {historique_id}")

        return {
            "success": "yes",
            "ecart": verif["ecart"],
            "sens": verif["sens"],
            "refund_amount": verif["refund_amount"],
            "historique_id": historique_id,
        }


# ---------------------------------------------------------------------------
# Historique : ajout d'options et changement de protection (espace client)
# Jamais bloquant : une erreur est seulement affichée (print), rien n'est annulé.
# ---------------------------------------------------------------------------
HISTORIQUE_CHAMPS_OPTIONS = ["opt_klm", "opt_nd_driver", "opt_plein_carburant", "opt_siege_a", "opt_siege_b", "opt_siege_c"]


def snapshot_historique_options(reservation):
    """Relève les options (id) et la protection avant le changement."""
    try:
        avant = {}
        for champ in HISTORIQUE_CHAMPS_OPTIONS + ["opt_protection"]:
            avant[champ] = getattr(reservation, f"{champ}_id", None)
        print(f"[HISTORIQUE DEBUG] snapshot avant reservation {reservation.id} : {avant}")
        return avant
    except Exception as e:
        print(f"[HISTORIQUE] ERREUR snapshot options : {e}")
        return None


def enregistrer_historique_options(reservation, avant):
    """Après application : 1 action ajout_option (N lignes) et/ou 1 action changement_protection."""
    print(f"[HISTORIQUE DEBUG] enregistrer_historique_options reservation {getattr(reservation, 'id', None)} | avant={avant}")
    if avant is None:
        print("[HISTORIQUE DEBUG] avant=None -> rien écrit")
        return
    try:
        options_ajoutees = []
        for champ in HISTORIQUE_CHAMPS_OPTIONS:
            if not avant.get(champ) and getattr(reservation, f"{champ}_id", None):
                option = getattr(reservation, champ)
                options_ajoutees.append((champ, option.name if option else champ))

        protection_avant_id = avant.get("opt_protection")
        protection_apres_id = getattr(reservation, "opt_protection_id", None)
        protection_changee = protection_apres_id and protection_avant_id != protection_apres_id
        print(f"[HISTORIQUE DEBUG] apres : protection {protection_avant_id} -> {protection_apres_id} | changee={bool(protection_changee)} | options ajoutees={options_ajoutees}")

        if not options_ajoutees and not protection_changee:
            print(f"[HISTORIQUE] reservation {reservation.id} : options/protection inchangées, rien écrit")
            return

        client = reservation.client
        client_id = client.id if client else None
        auteur_nom = None
        if client:
            prenom = (client.prenom or "").strip()
            nom = (client.nom or "").strip()
            if prenom and nom:
                auteur_nom = f"{prenom} {nom[0].upper()}."
            else:
                auteur_nom = prenom or nom or None

        date_action = timezone.now()

        def _action(action, lignes):
            historique = ReservationHistorique.objects.create(
                reservation_id=reservation.id,
                date_action=date_action,
                auteur_type="client",
                user_id=None,
                client_id=client_id,
                auteur_nom=auteur_nom,
                auteur_role="Espace client",
                action=action,
                rubrique="option",
                create_uid=None,
                create_date=date_action,
                write_uid=None,
                write_date=date_action,
            )
            for champ, libelle, valeur_avant, valeur_apres in lignes:
                ReservationHistoriqueLigne.objects.create(
                    historique=historique,
                    champ=champ,
                    champ_libelle=libelle,
                    valeur_avant=valeur_avant,
                    valeur_apres=valeur_apres,
                    reservation_id=reservation.id,
                    date_action=date_action,
                    rubrique="option",
                    auteur_type="client",
                    create_uid=None,
                    create_date=date_action,
                    write_uid=None,
                    write_date=date_action,
                )
            print(f"[HISTORIQUE] reservation {reservation.id} : {action} ({len(lignes)} ligne(s)) par client {auteur_nom}")

        if options_ajoutees:
            _action("ajout_option", [(champ, nom_option, "Non", "Oui") for champ, nom_option in options_ajoutees])

        if protection_changee:
            ancienne = Options.objects.filter(id=protection_avant_id).first() if protection_avant_id else None
            nouvelle = reservation.opt_protection
            _action("changement_protection", [(
                "opt_protection", "Protection",
                ancienne.name if ancienne else None,
                nouvelle.name if nouvelle else None,
            )])
    except Exception as e:
        print(f"[HISTORIQUE] ERREUR options/protection reservation {getattr(reservation, 'id', None)} : {e}")
        import traceback
        traceback.print_exc()


# ---------------------------------------------------------------------------
# Historique du statut (création, confirmation, annulation)
# Jamais bloquant : une erreur est seulement affichée (print), rien n'est annulé.
# ---------------------------------------------------------------------------
HISTORIQUE_LIBELLES_STATUT = {
    "en_attend": "En attente",
    "confirmee": "Confirmé",
    "rejete": "Rejeté",
    "annule": "Annulé",
}


def enregistrer_historique_statut(reservation, action, statut_avant, statut_apres, auteur_type, did_by=None, raison=None):
    """
    action : 'creation' ou 'changement_statut' ; auteur_type : 'client', 'backoffice' ou 'systeme'.
    raison : nom de la raison d'annulation (2e ligne), sinon None.
    """
    try:
        if statut_avant == statut_apres:
            print(f"[HISTORIQUE] reservation {reservation.id} : statut inchangé ({statut_apres}), rien écrit")
            return
        from django.db import connection

        user_id = None
        client_id = None
        auteur_nom = None
        if auteur_type == "backoffice":
            auteur_role = "Back-office"
            if did_by not in (None, "", "None", "null"):
                user_id = int(did_by)
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT p.name FROM res_users u JOIN res_partner p ON p.id = u.partner_id WHERE u.id = %s",
                        [user_id],
                    )
                    row = cursor.fetchone()
                    if row:
                        auteur_nom = row[0]
            if not auteur_nom:
                auteur_nom = "Back-office"
        elif auteur_type == "systeme":
            auteur_nom = "Paiement en ligne"
            auteur_role = "Confirmé par paiement"
        else:
            auteur_type = "client"
            auteur_role = "Espace client"
            client = reservation.client
            client_id = client.id if client else None
            if client:
                prenom = (client.prenom or "").strip()
                nom = (client.nom or "").strip()
                if prenom and nom:
                    auteur_nom = f"{prenom} {nom[0].upper()}."
                else:
                    auteur_nom = prenom or nom or None

        date_action = timezone.now()
        historique = ReservationHistorique.objects.create(
            reservation_id=reservation.id,
            date_action=date_action,
            auteur_type=auteur_type,
            user_id=user_id,
            client_id=client_id,
            auteur_nom=auteur_nom,
            auteur_role=auteur_role,
            action=action,
            rubrique="statut",
            create_uid=user_id,
            create_date=date_action,
            write_uid=user_id,
            write_date=date_action,
        )
        lignes = [(
            "status", "Statut du dossier",
            HISTORIQUE_LIBELLES_STATUT.get(statut_avant, statut_avant) if statut_avant else None,
            HISTORIQUE_LIBELLES_STATUT.get(statut_apres, statut_apres) if statut_apres else None,
        )]
        if raison:
            lignes.append(("annuler_raison", "Raison d'annulation", None, raison))
        for champ, libelle, valeur_avant, valeur_apres in lignes:
            ReservationHistoriqueLigne.objects.create(
                historique=historique,
                champ=champ,
                champ_libelle=libelle,
                valeur_avant=valeur_avant,
                valeur_apres=valeur_apres,
                reservation_id=reservation.id,
                date_action=date_action,
                rubrique="statut",
                auteur_type=auteur_type,
                create_uid=user_id,
                create_date=date_action,
                write_uid=user_id,
                write_date=date_action,
            )
        print(f"[HISTORIQUE] reservation {reservation.id} : {action} {statut_avant} -> {statut_apres} par {auteur_type} {auteur_nom}")
    except Exception as e:
        print(f"[HISTORIQUE] ERREUR statut reservation {getattr(reservation, 'id', None)} : {e}")
        import traceback
        traceback.print_exc()


# ---------------------------------------------------------------------------
# Historique des emails (type de mail + date/heure + destinataire + statut)
# statut : "envoyé" / "échec" / "renvoyé" (renvoyé = même type de mail déjà
# envoyé avec succès au même destinataire pour cette réservation)
# Ne bloque jamais l'envoi ni la requête.
# ---------------------------------------------------------------------------
def enregistrer_historique_email(reservation_id, type_mail, destinataire, succes, erreur=None):
    try:
        if not reservation_id:
            print(f"[HISTORIQUE EMAIL] pas de reservation_id, rien écrit ({type_mail})")
            return

        if succes:
            deja_envoye = False
            historiques_ids = ReservationHistoriqueLigne.objects.filter(
                reservation_id=reservation_id,
                rubrique="email",
                champ="type_mail",
                valeur_apres=type_mail,
            ).values_list("historique_id", flat=True)
            if historiques_ids:
                deja_envoye = ReservationHistoriqueLigne.objects.filter(
                    historique_id__in=list(historiques_ids),
                    champ="destinataire",
                    valeur_apres=(destinataire or "")[:255],
                ).filter(
                    historique_id__in=ReservationHistoriqueLigne.objects.filter(
                        historique_id__in=list(historiques_ids),
                        champ="statut",
                        valeur_apres__in=["envoyé", "renvoyé"],
                    ).values_list("historique_id", flat=True)
                ).exists()
            if deja_envoye:
                statut_mail = "renvoyé"
            else:
                statut_mail = "envoyé"
        else:
            statut_mail = "échec"

        # savepoint : si l'écriture échoue, la transaction en cours n'est pas cassée
        with transaction.atomic():
            date_action = timezone.now()
            historique = ReservationHistorique.objects.create(
                reservation_id=reservation_id,
                date_action=date_action,
                auteur_type="systeme",
                user_id=None,
                client_id=None,
                auteur_nom="Système",
                auteur_role="Envoi email",
                action="envoi_email",
                rubrique="email",
                create_uid=None,
                create_date=date_action,
                write_uid=None,
                write_date=date_action,
            )
            lignes = [
                ("type_mail", "Type de mail", type_mail),
                ("destinataire", "Destinataire", (destinataire or "")[:255]),
                ("statut", "Statut", statut_mail),
            ]
            if erreur is not None:
                lignes.append(("erreur", "Erreur", f"{type(erreur).__name__}: {erreur}"[:255]))
            for champ, champ_libelle, valeur in lignes:
                ReservationHistoriqueLigne.objects.create(
                    historique=historique,
                    champ=champ,
                    champ_libelle=champ_libelle,
                    valeur_avant=None,
                    valeur_apres=valeur,
                    reservation_id=reservation_id,
                    date_action=date_action,
                    rubrique="email",
                    auteur_type="systeme",
                    create_uid=None,
                    create_date=date_action,
                    write_uid=None,
                    write_date=date_action,
                )
        print(f"[HISTORIQUE EMAIL] reservation {reservation_id} : {type_mail} -> {destinataire} : {statut_mail}")
    except Exception as e:
        print(f"[HISTORIQUE EMAIL] ERREUR écriture reservation {reservation_id} ({type_mail}) : {e}")
        import traceback
        traceback.print_exc()


def send_mail_historique(reservation_id, type_mail, sujet, message, expediteur, destinataires, **kwargs):
    """
    Même chose que send_mail, + une ligne d'historique par destinataire.
    Garde le comportement de fail_silently : True -> retourne 0 en cas d'échec,
    False -> relève l'erreur comme avant.
    """
    fail_silently = kwargs.pop("fail_silently", False)
    try:
        resultat = send_mail(sujet, message, expediteur, destinataires, fail_silently=False, **kwargs)
    except Exception as e:
        print(f"[MAIL ECHEC] {type_mail} reservation {reservation_id} : {e}")
        for destinataire in destinataires:
            enregistrer_historique_email(reservation_id, type_mail, destinataire, False, erreur=e)
        if fail_silently:
            return 0
        raise
    for destinataire in destinataires:
        enregistrer_historique_email(reservation_id, type_mail, destinataire, bool(resultat))
    return resultat


# =====================================================================
# App mobile : tokens push (table mobile_token) + pays (res_country)
# Pas encore de route : fonctions prêtes pour les futures vues.
# =====================================================================

def pays_autorises_queryset():
    """Liste des pays à envoyer à l'app : tous sauf Israël (IL)."""
    return ResCountry.objects.exclude(code__in=PAYS_INTERDITS).order_by('code')


def pays_est_autorise(pays_id):
    """True si pays_id existe et n'est pas interdit. À appeler avant d'enregistrer pays_id."""
    if not pays_id:
        return False
    return ResCountry.objects.filter(id=pays_id).exclude(code__in=PAYS_INTERDITS).exists()


@transaction.atomic
def enregistrer_mobile_token(client, token, plateforme=None, appareil=None, version_app=None, ancien_token=None):
    """
    Upsert sur token (connexion, ouverture de l'app ou nouveau token).
    - token existant : réattribué au client connecté, active=True.
    - sinon : création.
    - ancien_token (token renouvelé par Firebase) : passé à active=False.
    """
    maintenant = timezone.now()

    if ancien_token and ancien_token != token:
        MobileToken.objects.filter(token=ancien_token).update(
            active=False,
            write_date=maintenant
        )

    mobile_token, created = MobileToken.objects.update_or_create(
        token=token,
        defaults={
            "client": client,
            "plateforme": plateforme,
            "appareil": appareil,
            "version_app": version_app,
            "date_derniere_utilisation": maintenant,
            "active": True,
            "write_date": maintenant,
        },
        create_defaults={
            "client": client,
            "plateforme": plateforme,
            "appareil": appareil,
            "version_app": version_app,
            "date_derniere_utilisation": maintenant,
            "active": True,
            "create_date": maintenant,
            "write_date": maintenant,
        },
    )
    return mobile_token


def desactiver_mobile_token(token):
    """Déconnexion, ou token refusé par FCM/APNs (UNREGISTERED, NotRegistered...)."""
    return MobileToken.objects.filter(token=token, active=True).update(
        active=False,
        write_date=timezone.now()
    )


def tokens_actifs_client(client_id):
    """Tous les tokens actifs d'un client (plusieurs téléphones possibles)."""
    return list(
        MobileToken.objects.filter(client_id=client_id, active=True).values_list('token', flat=True)
    )


# =====================================================================
# Notifications app : enregistrement dans notification_client (pas d'envoi push pour l'instant)
# =====================================================================

def format_date_notification(dt):
    """Date + heure locale (Africa/Algiers) au format '05/01/2027 à 10 h 30'."""
    if not dt:
        return ""
    if timezone.is_aware(dt):
        dt = timezone.localtime(dt)
    return f"{dt.strftime('%d/%m/%Y')} à {dt.hour:02d} h {dt.minute:02d}"


def remplacer_variables_notification(texte, variables):
    """Remplace chaque {nom} par sa valeur. Les variables absentes restent telles quelles."""
    if not texte:
        return texte
    for nom, valeur in variables.items():
        texte = texte.replace("{" + nom + "}", "" if valeur is None else str(valeur))
    return texte


def creer_notification_client(client, code_modele, variables=None, contenu=None):
    """
    Crée une ligne notification_client pour le client (jamais bloquant).
    - sous-type cherché par code ; rien si le sous-type ou le type est inactif ;
    - respecte le réglage du client (preference 'critique' = toujours) ;
    - titre du sous-type -> titre ; contenu du sous-type -> sous_titre (variables remplacées) ;
    - bouton / icône copiés depuis le sous-type actuel ;
    - contenu : texte/HTML propre à chaque sous-type (ex. lien vers la réservation).
    """
    try:
        if not client:
            print(f"[NOTIFICATION] {code_modele} : pas de client, rien créé")
            return None
        variables = variables or {}

        modele = NotificationModele.objects.select_related('type').filter(code=code_modele).first()
        if not modele:
            print(f"[NOTIFICATION] sous-type {code_modele} introuvable")
            return None
        if not modele.active or not modele.type.active:
            print(f"[NOTIFICATION] {code_modele} inactif, rien créé")
            return None

        preference = modele.type.preference
        # NULL en base = valeur par défaut (true, true, false)
        if preference == "reservation_paiement":
            autorise = client.notif_reservation_paiement is not False
        elif preference == "rappels":
            autorise = client.notif_rappels is not False
        elif preference == "offres":
            autorise = client.notif_offres is True
        else:
            autorise = True   # critique ou vide : toujours
        if not autorise:
            print(f"[NOTIFICATION] {code_modele} : client {client.id} a désactivé '{preference}' (notif_reservation_paiement={client.notif_reservation_paiement}, notif_rappels={client.notif_rappels}, notif_offres={client.notif_offres})")
            return None

        maintenant = timezone.now()
        # savepoint : une erreur ici ne casse pas la transaction de l'appelant
        with transaction.atomic():
            notification = NotificationClient.objects.create(
                client=client,
                modele=modele,
                type=modele.type,
                titre=remplacer_variables_notification(modele.titre, variables),
                sous_titre=remplacer_variables_notification(modele.contenu, variables),
                contenu=contenu,
                bouton_nom=modele.bouton_nom if modele.avec_bouton else None,
                icone=modele.icone,
                lu=False,
                create_date=maintenant,
                write_date=maintenant,
            )
        print(f"[NOTIFICATION] {code_modele} créée id={notification.id} client={client.id}")
        return notification
    except Exception as e:
        print(f"[NOTIFICATION] erreur {code_modele} : {e}")
        return None


def date_char_notification(date_char, dt=None):
    """Date au format DD/MM/YYYY depuis date_depart_char / date_retour_char (sinon depuis dt)."""
    if date_char:
        date_char = str(date_char).strip()
        try:
            return datetime.strptime(date_char[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
        except ValueError:
            return date_char
    if dt:
        if timezone.is_aware(dt):
            dt = timezone.localtime(dt)
        return dt.strftime("%d/%m/%Y")
    return ""


def lien_gerer_ma_reservation(reservation):
    """Lien vers 'Gérer ma réservation' avec la ref et l'e-mail du client."""
    from urllib.parse import urlencode
    email = reservation.client.email if reservation.client_id and reservation.client.email else (reservation.email or "")
    return "https://www.safarelamir.com/gerer-ma-reservation?" + urlencode({"ref": reservation.name, "email": email})


def contenu_gerer_ma_reservation(reservation):
    """Contenu texte : 'Gérer ma réservation - <ref> - <email client>'."""
    email_client = reservation.client.email if reservation.client_id and reservation.client.email else (reservation.email or "")
    return f"Gérer ma réservation - {reservation.name} - {email_client}"


def notif_reservation_confirmee(reservation):
    """Sous-type reservation_confirmee : {reservation_number}, {start_date}, {end_date}, {place}."""
    try:
        variables = {
            "reservation_number": reservation.name,
            "start_date": date_char_notification(reservation.date_depart_char, reservation.date_heure_debut),
            "end_date": date_char_notification(reservation.date_retour_char, reservation.date_heure_fin),
            "place": reservation.lieu_depart.name if reservation.lieu_depart_id else "",
        }
        return creer_notification_client(reservation.client, "reservation_confirmee", variables,
                                         contenu=contenu_gerer_ma_reservation(reservation))
    except Exception as e:
        print(f"[NOTIFICATION] erreur reservation_confirmee reservation {getattr(reservation, 'id', None)} : {e}")
        return None


def notif_bienvenue_bord(reservation):
    """Sous-type bienvenue_bord (livraison réussie) : {model_name}."""
    try:
        model_name = reservation.model_name or (reservation.modele.name if reservation.modele_id else "")
        variables = {
            "model_name": model_name,
        }
        return creer_notification_client(reservation.client, "bienvenue_bord", variables,
                                         contenu=contenu_gerer_ma_reservation(reservation))
    except Exception as e:
        print(f"[NOTIFICATION] erreur bienvenue_bord reservation {getattr(reservation, 'id', None)} : {e}")
        return None


def notif_avis(reservation, html_message):
    """Sous-type avis : {reservation_number} ; contenu = HTML du mail de demande d'avis envoyé."""
    try:
        variables = {
            "reservation_number": reservation.name,
        }
        return creer_notification_client(reservation.client, "avis", variables, contenu=html_message)
    except Exception as e:
        print(f"[NOTIFICATION] erreur avis reservation {getattr(reservation, 'id', None)} : {e}")
        return None


def notif_caution_a_deposer(reservation, html_message):
    """Sous-type caution_a_deposer : pas de variable ; contenu = HTML du mail checklist finale."""
    try:
        return creer_notification_client(reservation.client, "caution_a_deposer", {}, contenu=html_message)
    except Exception as e:
        print(f"[NOTIFICATION] erreur caution_a_deposer reservation {getattr(reservation, 'id', None)} : {e}")
        return None


def notif_caution_liberee(reservation, html_message):
    """Sous-type caution_liberee : {reservation_number} ; contenu = HTML du mail de remboursement de caution."""
    try:
        variables = {
            "reservation_number": reservation.name,
        }
        return creer_notification_client(reservation.client, "caution_liberee", variables, contenu=html_message)
    except Exception as e:
        print(f"[NOTIFICATION] erreur caution_liberee reservation {getattr(reservation, 'id', None)} : {e}")
        return None


def notif_retour_confirme(reservation, html_message):
    """Sous-type retour_confirme : {reservation_number}, {place} = lieu de RETOUR ; contenu = HTML du mail de restitution."""
    try:
        variables = {
            "reservation_number": reservation.name,
            "place": reservation.lieu_retour.name if reservation.lieu_retour_id else "",
        }
        return creer_notification_client(reservation.client, "retour_confirme", variables, contenu=html_message)
    except Exception as e:
        print(f"[NOTIFICATION] erreur retour_confirme reservation {getattr(reservation, 'id', None)} : {e}")
        return None
