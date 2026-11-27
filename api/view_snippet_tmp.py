def confirmation_category_download(request):
    resrevation_id = request.GET.get("resrevation_id")

    if not resrevation_id :
        return HttpResponse("Reservation non disponible", status=404)

    livraison = Reservation.objects.filter(id=resrevation_id).first()
    if not livraison :
        return HttpResponse("Reservation non disponible", status=404)

    reservation = livraison

    birthday_date = livraison.client.date_de_naissance
    birthday = birthday_date.strftime("%d %B %Y") if birthday_date else None

    permis = livraison.client.date_de_permis
    permit_date = permis.strftime("%B/%Y") if permis else None

    permis_nd = reservation.date_de_permis if reservation.date_de_permis else None
    permit_date_nd = permis_nd.strftime("%B/%Y") if permis_nd else None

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
        "DATE_DE_NAISSANCE": birthday,
        "DATE_PERMIS": permit_date,
        "NOM_2EME_CONDUCTEUR": reservation.nom_nd_condicteur if reservation.nom_nd_condicteur else "",
        "Prenom_2EME_CONDUCTEUR": reservation.prenom_nd_condicteur if reservation.prenom_nd_condicteur else "",
        "BIRTHDAY_2EME_CONDUCTEUR": reservation.date_nd_condicteur if reservation.date_nd_condicteur else "",
        "DATE_PERMIS_2EME": permit_date_nd,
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
        "NUM_VOL": livraison.num_vol,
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

        # ---------- Page 2 : valeurs (A DEFINIR) ----------
        "CODE_PRIME": "",
        "TOTAL_DES_POINTS": "",
        "NOMBRE_RESERVATIONS": "",
        "SOLDE_PARRAINAGE": "",
        "SOLDE_ANTERIEUR": "",
        "POINTS_RESERVATION": "",
    }

    html_string = render_to_string("confirmation_with_category_pdf.html.html", context)

    css_margins = CSS(string='''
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
    pdf_file = html.write_pdf(stylesheets=[css_margins])

    file_name = f"confirmation_{livraison.name}.pdf"

    response = HttpResponse(pdf_file, content_type="application/pdf")
    response['Content-Disposition'] = f'attachment; filename="{file_name}"'
    return response

