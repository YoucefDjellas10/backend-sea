from django.db import models
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
import random
import string
from datetime import date,datetime, timedelta

class IrAttachment(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255, null=True)
    mimetype = models.CharField(max_length=255, null=True)
    #datas = models.TextField(null=True)        # base64 text souvent
    store_fname = models.CharField(max_length=255, null=True)
    res_model = models.CharField(max_length=255, null=True)
    res_id = models.BigIntegerField(null=True)

    class Meta:
        db_table = 'ir_attachment'
        managed = False

class LivraisonIrAttachmentRel(models.Model):
    livraison_id = models.BigIntegerField()
    ir_attachment_id = models.BigIntegerField(primary_key=True)

    class Meta:
        db_table = 'ir_attachment_livraison_rel'
        managed = False
        unique_together = (('livraison_id', 'ir_attachment_id'),)

class LivraisonPhotoDegatRel(models.Model):
    """Table de relation Odoo du champ livraison.photo_degat (Many2many ir.attachment)."""
    livraison_id = models.BigIntegerField()
    ir_attachment_id = models.BigIntegerField(primary_key=True)

    class Meta:
        db_table = 'livraison_photo_degat_rel'
        managed = False
        unique_together = (('livraison_id', 'ir_attachment_id'),)

class TauxChange(models.Model):

    name = models.CharField(
        max_length=255,
        default='Devise €',
        verbose_name=_("Nom"),
        editable=False
    )

    montant = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Montant (DZD)")
    )
    primaire = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=1,
        null=True,
        blank=True,
        verbose_name=_("Montant (Devise)")
    )

    class Meta:
        db_table = 'taux_change'
        managed = False


class Zone(models.Model):
    id = models.AutoField(db_column='id', primary_key=True)
    name = models.CharField(max_length=255, verbose_name="Nom de la zone")
    avis_google = models.CharField(max_length=255, verbose_name="Avis Google")
    transmission_point = models.ForeignKey('Lieux', on_delete=models.CASCADE,db_column='transmission_point', related_name='zones_transmission') 

    class Meta:
        db_table = 'zone'
        managed = False

    def __str__(self):
        return self.name

class AlgerianCities(models.Model):
    name = models.CharField(max_length=255, verbose_name="Nom de la ville")

    class Meta:
        db_table = 'algerian_cities'
        managed = False

    def __str__(self):
        return self.name

class Lieux(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, verbose_name="Agence")
    name_en = models.CharField(max_length=255, verbose_name="Agence")
    name_ar = models.CharField(max_length=255, verbose_name="Agence")
    address = models.CharField(max_length=255, verbose_name="Adresse")
    address_en = models.CharField(null=True, blank=True)
    address_ar = models.CharField(null=True, blank=True)
    rendez_vous = models.CharField(max_length=255, verbose_name="rendez vous")
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE,db_column='zone', verbose_name="Zone de livraison")
    city = models.ForeignKey(AlgerianCities, on_delete=models.CASCADE,db_column='city', verbose_name="Ville")
    lieu_type_choices = [
        ('airport', 'Aéroport'),
        ('office', 'Bureau'),
    ]
    lieu_type = models.CharField(max_length=20, choices=lieu_type_choices, verbose_name="Type de lieu")
    mobile = models.CharField(max_length=20, verbose_name="Mobile")

    class Meta:
        ordering = ['id']
        db_table = 'lieux'
        managed = False

    def __str__(self):
        return self.name

class Categorie(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, verbose_name="Catégorie")
    show_order = models.IntegerField(verbose_name="Ordre d'affichage")
    caution_classic = models.DecimalField(max_digits=6, decimal_places=2, verbose_name="Caution classique")
    caution_red = models.DecimalField(max_digits=6, decimal_places=2, verbose_name="Caution Réduite")

    class Meta:
        db_table = 'categorie'
        managed = False

    def __str__(self):
        return self.name


class Modele(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, verbose_name="Nom du modèle")
    min_age = models.CharField(max_length=255, verbose_name="Âge minimum", null=True, blank=True)
    show_order_model = models.IntegerField(verbose_name="Ordre d'affichage", null=True, blank=True)
    caution_classic = models.DecimalField(max_digits=6, decimal_places=2, verbose_name="Caution classique", null=True, blank=True)
    caution_red = models.DecimalField(max_digits=6, decimal_places=2, verbose_name="Caution Réduite", null=True, blank=True)
    CARBURANT_CHOICES = [
        ('essence', 'Essence'),
        ('diesel', 'Diesel'),
        ('electrique', 'Électrique'),
    ]
    carburant = models.CharField(max_length=20, choices=CARBURANT_CHOICES, verbose_name="Carburant", null=True, blank=True)
    nombre_deplace = models.CharField(max_length=255, verbose_name="Nombre de places", null=True, blank=True)
    nombre_de_porte = models.CharField(max_length=255, verbose_name="Nombre de portes", null=True, blank=True)
    nombre_de_bagage = models.CharField(max_length=255, verbose_name="Nombre de bagages", null=True, blank=True)
    CLIMATISATION_CHOICES = [
        ('yes', 'Oui'),
        ('no', 'Non'),
    ]
    climatisation = models.CharField(max_length=10, choices=CLIMATISATION_CHOICES, verbose_name="Climatisation", null=True, blank=True)
    BOITE_VITESSE_CHOICES = [
        ('manuelle', 'Manuelle'),
        ('automatique', 'Automatique'),
    ]
    boite_vitesse = models.CharField(max_length=20, choices=BOITE_VITESSE_CHOICES, verbose_name="Boite Vitesse", null=True, blank=True)
    description_fr = models.TextField(verbose_name="Description (FR)", null=True, blank=True)
    description_en = models.TextField(verbose_name="Description (EN)", null=True, blank=True)
    description_ar = models.TextField(verbose_name="Description (AR)", null=True, blank=True)
    marketing_text_fr = models.CharField(max_length=255, verbose_name="Texte Marketing (FR)", null=True, blank=True)
    marketing_text_en = models.CharField(max_length=255, verbose_name="Texte Marketing (EN)", null=True, blank=True)
    condition_fr = models.TextField(verbose_name="Condition (FR)", null=True, blank=True)
    condition_en = models.TextField(verbose_name="Condition (EN)", null=True, blank=True)
    RECOMMENDATION_CHOICES = [
        ('yes', 'Oui'),
        ('no', 'Non'),
    ]
    recommendation = models.CharField(max_length=10, choices=RECOMMENDATION_CHOICES, verbose_name="Recommandation", default='no')
    categorie = models.ForeignKey(
        'Categorie',
        on_delete=models.SET_NULL,
        db_column='categorie',
        verbose_name="Catégorie",
        null=True,
        blank=True
    )
    photo_link = models.CharField(max_length=255, verbose_name="Photo Link", null=True, blank=True)
    photo_link_pay = models.CharField(max_length=255, verbose_name="Photo Link Pay", null=True, blank=True)
    STECKERS_CHOICES = [
        ('new', 'New'),
        ('promotion', 'promotion'),
        ('normal', 'Normal')
    ]
    stickers = models.CharField(max_length=10, choices=STECKERS_CHOICES, verbose_name="autocollant", default='normal')
    prix_one = models.IntegerField(verbose_name='Prix One')
    prix_two = models.IntegerField(verbose_name='Prix Two')
    prix_three = models.IntegerField(verbose_name='Prix Three')
    prix_four = models.IntegerField(verbose_name='Prix Four')
    prix_five = models.IntegerField(verbose_name='Prix Five')
    prix_six = models.IntegerField(verbose_name='Prix Six')
    prix_seven = models.IntegerField(verbose_name='Prix Seven')
    prix_eight = models.IntegerField(verbose_name='Prix Eight')
    prix_nine = models.IntegerField(verbose_name='Prix Nine')
    prix_ten = models.IntegerField(verbose_name='Prix Ten')

    MODEL_TYPE_CHOICES = [
        ('citadine', 'CITADINE'),
        ('cross', 'CROSS'),
        ('7_place', '7 PLACE'),
        ('9_place', '9 PLACE'),
        ('sedan', 'SEDAN'),
        ('compact', 'COMPACT')
    ]
    vehicule_type = models.CharField(max_length=10, choices=MODEL_TYPE_CHOICES, verbose_name="Type de véhicule")


    class Meta:
        db_table = 'modele'
        managed = False

    def __str__(self):
        return self.name

class Vehicule(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, verbose_name="Véhicule", null=True, blank=True)
    matricule = models.CharField(max_length=255, verbose_name="Matricule", unique=True)
    model_name = models.CharField(max_length=255, verbose_name="Nom du modèle", unique=True)
    numero = models.CharField(max_length=255, verbose_name="Numéro", unique=True)
    couleur = models.CharField(max_length=255, verbose_name="Couleur", null=True, blank=True)
    couleur_tag = models.IntegerField(verbose_name="Couleur Tag", null=True, blank=True)
    modele = models.ForeignKey(
        'Modele',
        on_delete=models.SET_NULL,
        db_column='modele',
        verbose_name="Modèle",
        null=True,
        blank=True
    )
    categorie = models.ForeignKey(
        'Categorie',
        on_delete=models.SET_NULL,
        db_column='categorie',
        verbose_name="Catégorie",
        null=True,
        blank=True
    )
    carburant = models.CharField(
        max_length=20,
        choices=[
            ('essence', 'Essence'),
            ('diesel', 'Diesel'),
            ('electrique', 'Électrique')
        ],
        verbose_name="Carburant",
        null=True,
        blank=True
    )
    nombre_deplace = models.CharField(max_length=255, verbose_name="Nombre de places", null=True, blank=True)
    nombre_de_porte = models.CharField(max_length=255, verbose_name="Nombre de portes", null=True, blank=True)
    nombre_de_bagage = models.CharField(max_length=255, verbose_name="Nombre de bagages", null=True, blank=True)
    climatisation = models.CharField(
        max_length=10,
        choices=[
            ('yes', 'Oui'),
            ('no', 'Non')
        ],
        verbose_name="Climatisation",
        null=True,
        blank=True
    )
    boite_vitesse = models.CharField(
        max_length=20,
        choices=[
            ('manuelle', 'Manuelle'),
            ('automatique', 'Automatique')
        ],
        verbose_name="Boite Vitesse",
        null=True,
        blank=True
    )
    zone = models.ForeignKey(
        'Zone',
        on_delete=models.SET_NULL,
        db_column='zone',
        verbose_name="Zone de livraison",
        null=True,
        blank=True
    )
    marketing_text_fr = models.CharField(max_length=255, verbose_name="Marketing Text (FR)", null=True, blank=True)
    photo_link = models.CharField(max_length=255, verbose_name="Lien de la photo", null=True, blank=True)
    photo_link_nd = models.CharField(max_length=255, verbose_name="Lien de la 2eme photo", null=True, blank=True)
    age_min = models.CharField(max_length=255, verbose_name="age minimum", null=True, blank=True)
    sticker = models.CharField(max_length=20,
        choices=[
            ('new', 'new'),
            ('normal', 'normal'),
            ('promotion','promotion')
        ],
        verbose_name="sticker",
        null=True,
        blank=True)
    date_debut_service = models.DateField(verbose_name="Date mise en service", null=True, blank=True)
    date_fin_service = models.DateField(verbose_name="Date fin de service", null=True, blank=True)
    dernier_klm = models.IntegerField(verbose_name="Dernier kilométrage", null=True, blank=True)
    active_test = models.BooleanField(verbose_name="Actif", default=True)
    prix_achat = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Prix d'achat (DZD)",
        null=True,
        blank=True
    )
    prix_achat_eur = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Prix d'achat (EUR)",
        null=True,
        blank=True
    )
    COLOR_CHOICES = [
        ('noir', 'Noir'),
        ('blanc', 'Blanc'),
        ('gris', 'Gris'),
        ('bleu', 'Bleu'),
        ('rouge', 'Rouge'),
        ('argent', 'Argent'),
        ('vert', 'Vert'),
        ('orange', 'Orange'),
        ('marron', 'Marron'),
        ('violet', 'Violet'),
        ('beige', 'Beige'),
        ('bronze', 'Bronze'),
        ('bordeaux', 'Bordeaux'),
    ]
    color = models.CharField(
        max_length=20,
        choices=COLOR_CHOICES,
        verbose_name="Couleur du véhicule",
        null=True,
        blank=True
    )

    class Meta:
        db_table = 'vehicule'
        managed = False

    def __str__(self):
        return f"{self.numero} - {self.matricule}"


class CategorieClient(models.Model):
    id = models.AutoField(primary_key=True) 
    name = models.CharField(max_length=255, verbose_name="Catégorie")
    name_en = models.CharField(max_length=255, verbose_name="Catégorie EN")
    name_ar = models.CharField(max_length=255, verbose_name="Catégorie AR")
    du_pts = models.IntegerField(verbose_name="Du (pts)")
    au_pts = models.IntegerField(verbose_name="Au (pts)")
    reduction = models.IntegerField(verbose_name="Réduction (%)")
    reduction_pr = models.CharField(max_length=10, verbose_name="Réduction affichée", blank=True, null=True)
    category_code = models.CharField(max_length=10, verbose_name="CODE")

    option_one = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_one', related_name='option_one')
    option_two = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_two', related_name='option_two')
    option_three = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_three', related_name='option_three')
    option_four = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_four', related_name='option_four')
    option_five = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_five', related_name='option_five')
    option_six = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_six', related_name='option_six')
    option_seven = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_seven', related_name='option_seven')
    option_eight = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_eight', related_name='option_eight')
    option_nine = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_nine', related_name='option_nine')
    option_ten = models.ForeignKey('Options', on_delete=models.SET_NULL, null=True, db_column='option_ten', related_name='option_ten')

    class Meta:
        db_table = 'categorie_client'
        managed = False

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.reduction_pr = f"{self.reduction} %"
        super().save(*args, **kwargs)

    def clean(self):
        if self.au_pts <= self.du_pts:
            raise ValidationError(_("Le champ 'Au (pts)' doit être supérieur à 'Du (pts)'."))

        overlapping_records = CategorieClient.objects.filter(
            id__ne=self.id,
            du_pts__lte=self.au_pts,
            au_pts__gte=self.du_pts
        )
        if overlapping_records.exists():
            overlapping_record = overlapping_records.first()
            raise ValidationError(
                _("Les intervalles de points que vous avez saisis chevauchent avec la catégorie '%(name)s' "
                  "[%(du_pts)d - %(au_pts)d].") % {
                    'name': overlapping_record.name,
                    'du_pts': overlapping_record.du_pts,
                    'au_pts': overlapping_record.au_pts
                }
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class SoldeParrainage(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255, verbose_name="Nom")
    parrain_solde = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Filleul (Euro)"
    )
    parrain_solde_da = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Filleul (Dinar algérien)",
        blank=True,
        null=True
    )

    filleul_solde = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Parrain (Euro)"
    )
    filleul_solde_da = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Parrain (Dinar algérien)",
        blank=True,
        null=True
    )

    class Meta:
        db_table = 'solde_parrainage'
        managed = False


    def __str__(self):
        return self.name


class ResCountry(models.Model):
    """Table standard Odoo des pays (lecture seule côté backend)."""
    code = models.CharField(max_length=2, null=True, blank=True)
    name = models.JSONField(null=True, blank=True)   # JSONB traduit : name['fr_FR'], name['en_US']...
    phone_code = models.IntegerField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'res_country'

    def __str__(self):
        return f"{self.code}"


# Pays interdits pour le client (Israël). La Palestine est 'PS'.
PAYS_INTERDITS = ['IL']


class ListeClient(models.Model):
    LANGUES_APP = [
        ('fr', 'Français'),
        ('ar', 'Arabe'),
        ('en', 'Anglais'),
        ('es', 'Espagnol'),
        ('pt', 'Portugais'),
        ('tr', 'Turc'),
    ]
    CIVILITE_CHOICES = [
        ('Mr', 'M.'),
        ('Mme', 'Mme'),
        ('Mlle', 'Mlle'),
    ]
    RISQUE_CHOICES = [
        ('faible', 'Faible'),
        ('moyen', 'Moyen'),
        ('eleve', 'Elevé'),
    ]

    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, verbose_name="Nom complet", blank=True, null=True)
    civilite = models.CharField(max_length=10, choices=CIVILITE_CHOICES, verbose_name="Civilité", blank=True, null=True)
    nom = models.CharField(max_length=255, verbose_name="Nom", null=False)
    prenom = models.CharField(max_length=255, verbose_name="Prénom", blank=True, null=True)
    email = models.EmailField(verbose_name="Email", blank=True, null=True)
    date_de_naissance = models.DateField(verbose_name="Date de naissance", blank=True, null=True)
    mobile = models.CharField(max_length=20, verbose_name="Mobile", blank=True, null=True)
    telephone = models.CharField(max_length=20, verbose_name="Téléphone", blank=True, null=True)
    risque = models.CharField(
        max_length=10,
        choices=RISQUE_CHOICES,
        verbose_name="Risque",
        default="faible"
    )
    note = models.TextField(verbose_name="Note", blank=True, null=True)
    date_de_permis = models.DateField(verbose_name="Date de permis", blank=True, null=True)
    categorie_client = models.ForeignKey(
        'CategorieClient',
        on_delete=models.SET_NULL,
        db_column='categorie_client',
        verbose_name="Catégorie",
        blank=True,
        null=True
    )
    category_client_name = models.CharField()

    reduction = models.IntegerField(verbose_name="Réduction %", blank=True, null=True)

    total_points = models.IntegerField(verbose_name="Total des points", blank=True, null=True)
    nb_reservations_confirmees = models.IntegerField(verbose_name="Réservations confirmées", blank=True, null=True)
    total_points_char = models.CharField(max_length=50, verbose_name="Total des points (texte)", blank=True, null=True)
    solde = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Solde non consommé",
        blank=True,
        null=True
    )
    total_reservation = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Total des réservations",
        blank=True,
        null=True
    )
    code_prime = models.CharField(
        max_length=50,
        verbose_name="Code Prime",
        blank=True,
        null=True
    )

    parrain = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        db_column='parrain',
        verbose_name="Le parrain",
        blank=True,
        null=True,
        related_name='filleuls'
    )
    solde_total = models.IntegerField(verbose_name="Solde Total", blank=True, null=True)
    solde_consomer = models.IntegerField(verbose_name="Solde consommé", blank=True, null=True)
    otp = models.CharField(max_length=6, null=True, blank=True)
    otp_created_at = models.DateTimeField(null=True, blank=True)
    create_date = models.DateTimeField(null=True, blank=True)
    otp_attempts = models.IntegerField(default=0)

    # Réglages app mobile (valables pour tous les téléphones du client)
    notif_reservation_paiement = models.BooleanField(default=True)
    notif_rappels = models.BooleanField(default=True)
    notif_offres = models.BooleanField(default=False)
    langue_app = models.CharField(max_length=5, choices=LANGUES_APP, default='fr')
    pays = models.ForeignKey(
        'ResCountry',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        db_column='pays_id',
        related_name='clients'
    )

    class Meta:
        db_table = 'liste_client'
        managed = False

    def __str__(self):
        return f"{self.nom} {self.prenom or ''}"

    def compute_full_name(self):
        """Calcule le champ `name` à partir des champs `civilite`, `nom` et `prenom`."""
        self.name = f"{self.civilite or ''} {self.nom} {self.prenom or ''}".strip()

    def compute_total_points_char(self):
        """Convertit les `total_points` en une chaîne de caractères."""
        self.total_points_char = f"{self.total_points} pts" if self.total_points is not None else ""

    def save(self, *args, **kwargs):
        # Contrôles app mobile (Odoo ne contrôle pas les écritures directes)
        if self.langue_app and self.langue_app not in [code for code, label in self.LANGUES_APP]:
            raise ValueError(f"langue_app invalide : {self.langue_app}")
        if self.pays_id:
            if ResCountry.objects.filter(id=self.pays_id, code__in=PAYS_INTERDITS).exists():
                raise ValueError("Ce pays n'est pas autorisé.")
        self.compute_full_name()
        self.compute_total_points_char()
        super().save(*args, **kwargs)



class Saison(models.Model):
    name = models.CharField(max_length=255, verbose_name="Nom complet", blank=True, null=True)

    class Meta:
        db_table = 'saison'
        managed = False

class Periode(models.Model):
    name = models.CharField(max_length=255, editable=False, null=True, blank=True)
    saison = models.ForeignKey('Saison', on_delete=models.CASCADE,db_column='saison', related_name='periodes')
    date_debut = models.DateField()
    date_fin = models.DateField()
    tarif_id = models.ForeignKey(
        'Tarifs', on_delete=models.CASCADE,db_column='tarif_id', verbose_name="Tarif"
    )

    class Meta:
        db_table = 'periode'
        managed = False

    def save(self, *args, **kwargs):
        self.name = f"{self.saison} ({self.date_debut} - {self.date_fin})"
        super().save(*args, **kwargs)

    def clean(self):
        if self.date_fin <= self.date_debut:
            raise ValidationError("La date de fin doit être postérieure à la date de début.")

class NombreDeJour(models.Model):
    name = models.CharField(max_length=255, editable=False, null=True, blank=True)
    de = models.IntegerField()
    au = models.IntegerField()

    class Meta:
        db_table = 'nb_jour'
        managed = False

    def save(self, *args, **kwargs):
        self.name = f"{self.de} et +"
        super().save(*args, **kwargs)

    def clean(self):
        if self.de >= self.au:
            raise ValidationError("La valeur de 'au' doit être strictement supérieure à la valeur de 'de'.")

        overlapping_records = NombreDeJour.objects.filter(
            de__lte=self.au,
            au__gte=self.de
        ).exclude(id=self.id)
        if overlapping_records.exists():
            overlapping_intervals = ", ".join(
                f"de: {rec.de}, au: {rec.au}"
                for rec in overlapping_records
            )
            raise ValidationError(
                f"Les intervalles se chevauchent avec les enregistrements suivants : {overlapping_intervals}"
            )

class Tarifs(models.Model):
    name = models.CharField(max_length=255, editable=False, null=True, blank=True)
    saison = models.ForeignKey(
        'Saison', on_delete=models.CASCADE, db_column='saison',verbose_name="Saison", related_name="tarifs"
    )
    zone = models.ForeignKey(
        'Zone', on_delete=models.CASCADE, db_column='zone',verbose_name="zone", related_name="tarifs"
    )
    modele = models.ForeignKey(
        'Modele', on_delete=models.CASCADE, db_column='modele', verbose_name="Modèle", related_name="tarifs"
    )
    categorie = models.ForeignKey(
        'Categorie', on_delete=models.CASCADE, db_column='categorie', verbose_name="Categorie", related_name="tarifs"
    )
    prix = models.IntegerField(verbose_name="Prix")
    nb_jour = models.ForeignKey(
        'NombreDeJour', on_delete=models.CASCADE,db_column='nb_jour', verbose_name="Nombre de jours", related_name="tarifs"
    )
    nbr_de = models.IntegerField(editable=False, null=True, blank=True)
    nbr_au = models.IntegerField(editable=False, null=True, blank=True)
    date_depart_one = models.DateField(editable=False, null=True, blank=True)
    date_fin_one = models.DateField(editable=False, null=True, blank=True)
    date_depart_two = models.DateField(editable=False, null=True, blank=True)
    date_fin_two = models.DateField(editable=False, null=True, blank=True)
    date_depart_three = models.DateField(editable=False, null=True, blank=True)
    date_fin_three = models.DateField(editable=False, null=True, blank=True)
    date_depart_four = models.DateField(editable=False, null=True, blank=True)
    date_fin_four = models.DateField(editable=False, null=True, blank=True)

    class Meta:
        db_table = 'tarifs'
        managed = False

class TarifsDynamique(models.Model):
    name = models.CharField(max_length=255, verbose_name="Nom", null=True, blank=True)
    pourcentage = models.IntegerField(verbose_name="Pourcentage", null=True, blank=True)
    borne_inf = models.IntegerField(verbose_name="Borne inférieure", null=True, blank=True)
    borne_sup = models.IntegerField(verbose_name="Borne supérieure", null=True, blank=True)
    limit_pourcentage = models.IntegerField(verbose_name="Limite pourcentage", null=True, blank=True)
    active = models.BooleanField(verbose_name="Actif", default=True)

    class Meta:
        db_table = 'tarifs_dynamique'
        managed = False

    def __str__(self):
        return self.name or ''

class TypeOptions(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name="Type",
        null=False,
        blank=False
    )
    class Meta:
        db_table = 'type_options'
        managed = False

    def __str__(self):
        return self.name

class Options(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(
        max_length=255,
        verbose_name="Nom de l'option",
        null=False,
        blank=False
    )
    type_option = models.ForeignKey(
        'TypeOptions',
        on_delete=models.CASCADE,
        db_column='type_option',
        verbose_name="Type de l'option",
        related_name="options"
    )
    description = models.TextField(
        verbose_name="Description",
        null=True,
        blank=True
    )
    tout_modele = models.CharField(
        max_length=3,
        choices=[('oui', 'Oui'), ('non', 'Non')],
        verbose_name="Appliquer sur toutes les catégories",
        default='oui'
    )
    modele = models.ForeignKey(
        'Modele',
        on_delete=models.CASCADE,
        verbose_name="Modèle",
        db_column='modele',
        null=True,
        blank=True,
        related_name="options"
    )
    zone = models.ForeignKey(
        'Zone',
        on_delete=models.CASCADE,
        verbose_name="Zone",
        db_column='zone',
        null=True,
        blank=True,
        related_name="options"
    )
    categorie = models.ForeignKey(
        'Categorie',
        on_delete=models.CASCADE,
        db_column='categorie',
        verbose_name="Catégorie",
        null=True,
        blank=True,
        related_name="options"
    )
    prix = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Prix",
        null=True,
        blank=True
    )
    min_prix = models.FloatField(
        verbose_name="Prix Min",
        null=True,
        blank=True
    )
    type_tarif = models.CharField(
        max_length=10,
        choices=[('jour', 'Par jour'), ('fixe', 'Montant fixe'),('un_jour', 'prix un jour')],
        verbose_name="Type de Tarif",
        default='jour'
    )
    option_code = models.CharField(
        max_length=255,
        verbose_name="CODE",
        null=False,
        blank=False
    )
    caution = models.IntegerField(
        verbose_name="Caution",
        null=True,
        blank=True
    )
    limit_Klm = models.IntegerField(
        verbose_name="Limit KLM",
        null=True,
        blank=True
    )
    penalite_Klm = models.FloatField(
        verbose_name="Penalité KLM",
        null=True,
        blank=True
    )
    name_en = models.CharField(
        max_length=255,
        verbose_name="Nom de l'option",
        null=False,
        blank=False
    ) 
    name_ar = models.CharField(
        max_length=255,
        verbose_name="Nom de l'option",
        null=False,
        blank=False
    )

    class Meta:
        db_table = 'options'
        managed = False

    def __str__(self):
        return self.name

class FraisLivraison(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name="Nom",
        blank=True,
        null=True
    )
    depart = models.ForeignKey(
        'Lieux',
        on_delete=models.CASCADE,
        db_column='depart',
        verbose_name="Départ",
        related_name="livraisons_depart",
        null=False,
        blank=False
    )
    zone = models.ForeignKey(
        'Zone',
        on_delete=models.CASCADE,
        verbose_name="Zone",
        db_column='zone',
        related_name="livraisons_zone",
        null=True,
        blank=True
    )
    retour = models.ForeignKey(
        'Lieux',
        on_delete=models.CASCADE,
        db_column='retour',
        verbose_name="Retour",
        related_name="livraisons_retour",
        null=False,
        blank=False
    )
    montant = models.IntegerField(
        verbose_name="Montant",
        null=True,
        blank=True
    )

    class Meta:
        db_table = 'frais_livraison'
        managed = False

    def __str__(self):
        if self.depart and self.retour:
            return f"De {self.depart.name} au {self.retour.name}"
        return "Frais de Livraison"

    def save(self, *args, **kwargs):
        """Calcule automatiquement le nom avant de sauvegarder."""
        if self.depart and self.retour:
            self.name = f"De {self.depart.name} au {self.retour.name}"
        else:
            self.name = ""
        super().save(*args, **kwargs)

class Supplement(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name="Nom",
        blank=True,
        null=True
    )
    heure_debut = models.CharField(
        max_length=5,
        verbose_name="Heure début",
        blank=True,
        null=True
    )
    heure_fin = models.CharField(
        max_length=5,
        verbose_name="Heure Fin",
        blank=True,
        null=True
    )
    heure_debut_float = models.FloatField(
        verbose_name="Heure début (float)",
        blank=True,
        null=True
    )
    heure_fin_float = models.FloatField(
        verbose_name="Heure Fin (float)",
        blank=True,
        null=True
    )
    montant = models.IntegerField(
        verbose_name="Montant",
        blank=True,
        null=True
    )
    reatrd = models.IntegerField(
        verbose_name="Si dépasse (heure)",
        blank=True,
        null=True
    )
    valeur = models.IntegerField(
        verbose_name="Valeur %",
        blank=True,
        null=True
    )

    class Meta:
        db_table = 'supplements'
        managed = False

    def __str__(self):
        return self.name or "Supplément"


class Promotion(models.Model):
    name = models.CharField(
        max_length=255,
        verbose_name="Nom",
        blank=True,
        null=True
    )
    tout_modele = models.CharField(
        max_length=3,
        choices=[('oui', 'Oui'), ('non', 'Non')],
        default='oui',
        verbose_name="Appliquer sur tout les modèles"
    )
    modele = models.ForeignKey(
        'Modele',
        on_delete=models.SET_NULL,
        db_column='modele',
        verbose_name="Modèle",
        null=True,
        blank=True
    )
    date_debut = models.DateField(
        verbose_name="Date début",
        default=date.today
    )
    date_fin = models.DateField(
        verbose_name="Date fin",
        default=lambda: date.today() + timedelta(days=30)
    )
    debut_visibilite = models.DateField(
        verbose_name="Début visibilité",
        default=date.today
    )
    fin_visibilite = models.DateField(
        verbose_name="Fin visibilité",
        default=lambda: date.today() + timedelta(days=30)
    )
    code_promo = models.CharField(
        max_length=255,
        verbose_name="Code promo",
        blank=True,
        null=True
    )
    reduction = models.IntegerField(
        verbose_name="Réduction %",
        blank=True,
        null=True
    )
    zone = models.ForeignKey(
        'Zone',
        on_delete=models.SET_NULL,
        db_column='zone',
        verbose_name="Zone", null=True, blank=True)
    active_passive = models.BooleanField(
        verbose_name="Active",
        default=False
    )
    tout_zone = models.CharField(
        max_length=3,
        choices=[('oui', 'Oui'), ('non', 'Non')],
        default='oui',
        verbose_name="Appliquer sur tout les modèles"
    )
    model_one = models.ForeignKey(Modele, on_delete=models.SET_NULL,related_name='model_one', db_column='model_one', verbose_name="Modèle", null=True, blank=True)
    model_two = models.ForeignKey(Modele, on_delete=models.SET_NULL,related_name='model_two', db_column='model_two', verbose_name="Modèle", null=True, blank=True)
    model_three = models.ForeignKey(Modele, on_delete=models.SET_NULL,related_name='model_three', db_column='model_three', verbose_name="Modèle", null=True, blank=True)
    model_four = models.ForeignKey(Modele, on_delete=models.SET_NULL,related_name='model_four', db_column='model_four', verbose_name="Modèle", null=True, blank=True)
    model_five = models.ForeignKey(Modele, on_delete=models.SET_NULL,related_name='model_five', db_column='model_five', verbose_name="Modèle", null=True, blank=True)
    zone_one = models.ForeignKey(Zone, on_delete=models.SET_NULL,related_name='zone_one', db_column='zone_one', verbose_name="Modèle", null=True, blank=True)
    zone_two = models.ForeignKey(Zone, on_delete=models.SET_NULL,related_name='zone_two', db_column='zone_two', verbose_name="Modèle", null=True, blank=True)
    zone_three = models.ForeignKey(Zone, on_delete=models.SET_NULL,related_name='zone_three', db_column='zone_three', verbose_name="Modèle", null=True, blank=True)
    nbr_model = models.IntegerField(null=True, blank=True)
    nbr_zone = models.IntegerField(null=True, blank=True)
    tout_categorie = models.CharField(
        max_length=3,
        choices=[('oui', 'Oui'), ('non', 'Non')],
        default='oui',
        verbose_name="Appliquer sur tout les Catégories client"
    )
    categorie_one = models.ForeignKey('CategorieClient', on_delete=models.SET_NULL, related_name='promo_categorie_one', db_column='categorie_one', verbose_name="Catégorie", null=True, blank=True)
    categorie_two = models.ForeignKey('CategorieClient', on_delete=models.SET_NULL, related_name='promo_categorie_two', db_column='categorie_two', verbose_name="Catégorie", null=True, blank=True)
    categorie_three = models.ForeignKey('CategorieClient', on_delete=models.SET_NULL, related_name='promo_categorie_three', db_column='categorie_three', verbose_name="Catégorie", null=True, blank=True)
    categorie_four = models.ForeignKey('CategorieClient', on_delete=models.SET_NULL, related_name='promo_categorie_four', db_column='categorie_four', verbose_name="Catégorie", null=True, blank=True)
    code_fidelite = models.BooleanField(default=False, verbose_name="Code fidélité")

    class Meta:
        db_table = 'promotion'
        managed = False

    def __str__(self):
        return self.name or "Promotion"

class AnnulerRaison(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.IntegerField()
    name_en = models.CharField()
    name_ar = models.CharField()
    visible = models.CharField(
        max_length=3,
        choices=[('oui', 'Oui'), ('non', 'Non')],
        default='non',
        verbose_name="visible au clients"
    )
    class Meta:
        db_table = 'annuler_raison'
        managed = False

class Users(models.Model):
    id = models.AutoField(primary_key=True)
    class Meta:
        db_table = 'res_users'
        managed = False

class Reservation(models.Model):
    STATUS_CHOICES = [
        ('en_attend', 'En attente'),
        ('rejete', 'Rejeté'),
        ('annule', 'Annulé'),
        ('confirmee', 'Confirmée'),
        ('confirme', 'Confirmé')
    ]

    ETAT_RESERVATION_CHOICES = [
        ('reserve', 'Réservé'),
        ('loue', 'Loué'),
        ('annule', 'Annulé')
    ]

    CHOICES = [
        ('oui', 'oui'),
        ('non', 'non')
    ]

    TYPE_REDUCTION_CHOICES = [
        ('promotion', 'Promotion'),
        ('prime_reduction', 'Prime reduction'),
        ('promotion_dynamique', 'Promotion dynamique')
    ]

    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=10, unique=True, editable=False, default='')
    country_code = models.CharField(max_length=10, unique=True, editable=False, default='')
    numero_lieu = models.CharField(max_length=10, editable=False)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    check_list = models.CharField(max_length=10, choices=CHOICES)
    avis_google = models.CharField(max_length=10, choices=CHOICES)
    avis_tustpilot = models.CharField(max_length=10, choices=CHOICES)
    avis_tripadvisor = models.CharField(max_length=10, choices=CHOICES)
    update_category = models.CharField(max_length=10, choices=CHOICES)
    is_complement = models.BooleanField(default=False)

    create_date = models.DateTimeField(default=datetime.now)
    etat_reservation = models.CharField(max_length=10, choices=ETAT_RESERVATION_CHOICES, default='reserve')
    date_heure_debut = models.DateTimeField(default=datetime.now)
    date_heure_fin = models.DateTimeField(default=lambda: datetime.now() + timedelta(days=3))
    nbr_jour_reservation = models.IntegerField(editable=False)
    duree_dereservation = models.CharField(max_length=100, editable=False)

    feuil_red = models.FloatField()
    parrain = models.ForeignKey('ListeClient', on_delete=models.CASCADE,
                                db_column='parrain', 
                                related_name='parrain_reservations',
                                null=True, blank=True)
    type_reduction = models.CharField(max_length=30, choices=TYPE_REDUCTION_CHOICES, null=True, blank=True)
    valeur_reduction = models.IntegerField(default=0, null=True, blank=True)

    kilometrage_autorise = models.IntegerField()
    lieu_depart = models.ForeignKey('Lieux', on_delete=models.CASCADE,db_column='lieu_depart', related_name='lieu_depart_reservations')
    zone = models.ForeignKey('Zone', on_delete=models.CASCADE,db_column='zone', related_name='zone_reservations', editable=False)
    lieu_retour = models.ForeignKey('Lieux', on_delete=models.CASCADE,db_column='lieu_retour', related_name='lieu_retour_reservations')
    vehicule = models.ForeignKey('Vehicule', on_delete=models.CASCADE,db_column='vehicule', null=True, blank=True)
    modele = models.ForeignKey('Modele', on_delete=models.CASCADE,db_column='modele', editable=False, null=True, blank=True)
    categorie = models.ForeignKey('Categorie', on_delete=models.CASCADE,db_column='categorie', editable=False, null=True, blank=True)
    carburant = models.CharField(max_length=50, editable=False, null=True, blank=True)
    date_debut_service = models.DateField(editable=False, null=True, blank=True)
    date_fin_service = models.DateField(editable=False, null=True, blank=True)
    matricule = models.CharField(max_length=50, editable=False, null=True, blank=True)
    numero = models.CharField(max_length=50, editable=False, null=True, blank=True)
    solde_utilise = models.IntegerField(null=True, blank=True)
    type_caution = models.CharField(max_length=20, choices=[
        ('espece', 'Espèce'),
        ('depose', 'Déposée'),
    ], verbose_name='Type caution', null=True, blank=True)
    model_name = models.CharField(max_length=50, editable=False, null=True, blank=True)
    marketing_text_fr = models.CharField(max_length=50, editable=False, null=True, blank=True)
    photo_link_nd = models.CharField(max_length=50, editable=False, null=True, blank=True)
    photo_link = models.CharField(max_length=50, editable=False, null=True, blank=True)
    nombre_deplace = models.CharField(max_length=50, editable=False, null=True, blank=True)
    nombre_de_porte = models.CharField(max_length=50, editable=False, null=True, blank=True)
    nombre_de_bagage = models.CharField(max_length=50, editable=False, null=True, blank=True)
    boite_vitesse = models.CharField(max_length=50, editable=False, null=True, blank=True)
    age_min = models.CharField(max_length=50, editable=False, null=True, blank=True)
    changes = models.CharField(max_length=20, choices=[
        ('no', 'no'),
        ('yes', 'yes'),
    ], verbose_name='Changes', null=True, blank=True)
    add_options = models.CharField(max_length=20, choices=[
        ('no', 'no'),
        ('yes', 'yes'),
    ], verbose_name='Add options', null=True, blank=True)

    client = models.ForeignKey('ListeClient', on_delete=models.CASCADE,db_column='client', related_name='reservations')
    nd_client = models.ForeignKey('ListeClient', on_delete=models.CASCADE,db_column='nd_client', related_name='nd_client_reservations')
    nom = models.CharField(max_length=255, editable=False)
    prenom = models.CharField(max_length=255, editable=False)
    email = models.EmailField(editable=False)
    date_de_naissance = models.DateField(editable=False, null=True, blank=True)
    permis_date = models.DateField(editable=False, null=True, blank=True)
    mobile = models.CharField(max_length=50, editable=False, null=True, blank=True)
    telephone = models.CharField(max_length=50, editable=False, null=True, blank=True)
    risque = models.CharField(max_length=50, editable=False, null=True, blank=True)
    note = models.TextField(editable=False, null=True, blank=True)
    categorie_client = models.ForeignKey('CategorieClient', on_delete=models.SET_NULL,db_column='categorie_client', null=True, blank=True, editable=False)
    code_prime = models.CharField(max_length=100, editable=False, null=True, blank=True)
    reduction = models.IntegerField(editable=False, null=True, blank=True)
    solde = models.DecimalField(max_digits=10, decimal_places=2, editable=False, null=True, blank=True)
    solde_total = models.IntegerField(editable=False, null=True, blank=True)
    solde_consomer = models.IntegerField(editable=False, null=True, blank=True)
    exchange_amount = models.FloatField(null=True, blank=True)

    prix_jour = models.IntegerField(editable=False)
    prix_jour_two = models.IntegerField(null=True, blank=True)
    nbr_jour_two = models.IntegerField(null=True, blank=True)
    nbr_jour_one = models.IntegerField(null=True, blank=True)
    frais_de_livraison = models.IntegerField(editable=False)
    options_total = models.IntegerField(editable=False)
    options_total_reduit = models.IntegerField(editable=False)

    total = models.IntegerField(editable=False)
    total_reduit = models.IntegerField(editable=False)
    total_reduit_euro = models.DecimalField(max_digits=12, decimal_places=2, editable=False)
    total_revenue = models.FloatField()
    total_refunds = models.FloatField(null=True, blank=True)
    montant_paye = models.FloatField()
    du_au = models.CharField(max_length=255, editable=False)

    total_afficher = models.IntegerField(editable=False)
    total_afficher_reduit = models.IntegerField(editable=False)
    prix_jour_afficher = models.FloatField(editable=False)
    prix_jour_afficher_reduit = models.FloatField(editable=False)
    supplements = models.IntegerField(editable=False)
    retour_tard = models.IntegerField(editable=False)

    civilite_nd_condicteur = models.CharField(
        max_length=10,
        choices=[('Mr', 'M.'), ('Mme', 'Mme'), ('Mlle', 'Mlle')],
        null=True, blank=True
    )
    nom_nd_condicteur = models.CharField(max_length=255, null=True, blank=True)
    prenom_nd_condicteur = models.CharField(max_length=255, null=True, blank=True)
    email_nd_condicteur = models.EmailField(null=True, blank=True)
    date_nd_condicteur = models.DateField(null=True, blank=True)
    date_de_permis = models.DateField(null=True, blank=True)
    nd_conducteur = models.CharField(
        max_length=10,
        choices=[('oui', 'oui'), ('non', 'non')],
        default='non'
    )
    nd_conducteur_two = models.CharField(
        max_length=10,
        choices=[('oui', 'oui'), ('non', 'non')],
        default='non'
    )
    is_nd_cond = models.BooleanField(editable=False)

    client_created = models.BooleanField(default=False)
    liste_client_id = models.ForeignKey('ListeClient', on_delete=models.SET_NULL,db_column='liste_client_id', null=True, blank=True)
    note_lv_d = models.TextField(null=True, blank=True)
    note_lv_r = models.TextField(null=True, blank=True)
    annuler_raison = models.ForeignKey('AnnulerRaison', on_delete=models.SET_NULL,db_column='annuler_raison', null=True, blank=True)
    #rejet_raison = models.ForeignKey('RejetRaison', on_delete=models.SET_NULL, null=True, blank=True)
    prolonge = models.CharField(
        max_length=10,
        choices=[('non', 'Non'), ('oui', 'Oui')],
        default='non'
    )
    total_prolone = models.IntegerField(editable=False)
    depart_retour = models.CharField(max_length=255, editable=False)
    frais_de_dossier = models.IntegerField(editable=False)
    retour_avance = models.BooleanField(default=False)
    date_retour_avance = models.DateTimeField(null=True, blank=True)

    klm_moyen = models.CharField(max_length=255, editable=False)
    klm_moyen_int = models.IntegerField(editable=False)

    color_tag = models.IntegerField(null=True, blank=True)
    solde_reduit = models.IntegerField(null=True, blank=True)
    total_retours_avance = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    total_prolongations = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    total_penalites_livraison = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    total_degradation_limit = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    credit_solde_retour = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    promotion = models.ForeignKey('Promotion', on_delete=models.SET_NULL, db_column='promotion_id', related_name='reservations_promotion', null=True, blank=True)

    opt_payment = models.ForeignKey('Options', on_delete=models.CASCADE,db_column='opt_payment', related_name='opt_payment')
    opt_payment_name = models.CharField(max_length=255, null=True, blank=True)
    opt_payment_price = models.FloatField(null=True, blank=True)
    opt_payment_total = models.IntegerField(null=True, blank=True)
    opt_klm = models.ForeignKey(
        'Options', on_delete=models.CASCADE,
        db_column='opt_klm', related_name='opt_klm',
        null=True, blank=True
    ) 
    opt_klm_name = models.CharField(max_length=255, null=True, blank=True)
    opt_klm_price = models.FloatField(null=True, blank=True)
    opt_klm_total = models.IntegerField(null=True, blank=True)
    opt_kilometrage = models.IntegerField(null=True, blank=True)
    opt_protection = models.ForeignKey('Options', on_delete=models.CASCADE,db_column='opt_protection', related_name='opt_protection', null=True, blank=True)
    opt_protection_name = models.CharField(max_length=255, null=True, blank=True)
    opt_protection_caution = models.IntegerField(null=True, blank=True)
    opt_protection_price = models.FloatField(null=True, blank=True)
    opt_protection_total = models.IntegerField(null=True, blank=True)
    opt_nd_driver = models.ForeignKey(
        'Options',
        on_delete=models.CASCADE,
        db_column='opt_nd_driver',
        related_name='opt_nd_driver',
        null=True,
        blank=True
    )
    opt_nd_driver_name = models.CharField(max_length=255, null=True, blank=True)
    opt_nd_driver_price = models.FloatField(null=True, blank=True)
    opt_nd_driver_total = models.IntegerField(null=True, blank=True)
    opt_plein_carburant = models.ForeignKey(
        'Options', on_delete=models.CASCADE,
        db_column='opt_plein_carburant', related_name='opt_plein_carburant',
        null=True, blank=True
    )
    opt_plein_carburant_name = models.CharField(max_length=255, null=True, blank=True)
    opt_plein_carburant_prix = models.FloatField(null=True, blank=True)
    opt_plein_carburant_total = models.IntegerField(null=True, blank=True)
    opt_siege_a = models.ForeignKey(
        'Options', on_delete=models.CASCADE,
        db_column='opt_siege_a', related_name='opt_siege_a',
        null=True, blank=True
    )
    opt_siege_a_name = models.CharField(max_length=255, null=True, blank=True)
    opt_siege_a_prix = models.FloatField(null=True, blank=True)
    opt_siege_a_total = models.IntegerField(null=True, blank=True)
    opt_siege_b = models.ForeignKey(
        'Options', on_delete=models.CASCADE,
        db_column='opt_siege_b', related_name='opt_siege_b',
        null=True, blank=True
    )
    opt_siege_b_name = models.CharField(max_length=255, null=True, blank=True)
    opt_siege_b_prix = models.FloatField(null=True, blank=True)
    opt_siege_b_total = models.IntegerField(null=True, blank=True)
    opt_siege_c = models.ForeignKey(
        'Options', on_delete=models.CASCADE,
        db_column='opt_siege_c', related_name='opt_siege_c',
        null=True, blank=True
    )
    opt_siege_c_prix = models.FloatField(null=True, blank=True)
    opt_siege_c_name = models.CharField(max_length=255, null=True, blank=True)
    opt_siege_c_total = models.IntegerField(null=True, blank=True)
    num_vol = models.CharField()
    client_create_date = models.DateTimeField()
    address_fr = models.CharField(null=True, blank=True)
    address_en = models.CharField(null=True, blank=True)
    address_ar = models.CharField(null=True, blank=True)
    du_au_modifier = models.CharField(null=True, blank=True)
    ancien_lieu = models.CharField(null=True, blank=True)
    reste_payer = models.FloatField(null=True, blank=True)
    
    date_depart_char = models.CharField(null=True, blank=True)
    date_retour_char = models.CharField(null=True, blank=True)
    heure_depart_char = models.CharField(null=True, blank=True)
    heure_retour_char = models.CharField(null=True, blank=True)
    
    confirmation_date = models.DateTimeField(null=True, blank=True)
    cancelation_date = models.DateTimeField(null=True, blank=True)
    opt_klm_date = models.DateField()
    opt_protection_date = models.DateField()
    opt_plein_carburant_date = models.DateField()
    opt_nd_driver_date = models.DateField()
    opt_siege_a_date = models.DateField()
    opt_siege_b_date = models.DateField()
    opt_siege_c_date = models.DateField()


    class Meta:
        db_table = 'reservation'

    def save(self, *args, **kwargs):
        if not self.name:
            self.name = self._generate_unique_code_()
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_unique_code_():
        current_date = datetime.now()
        year = current_date.strftime('%y')  
        while True:
            random_digits = ''.join(random.choices(string.digits, k=4)) 
            unique_code = f'{year}{random_digits}'
            if not Reservation.objects.filter(name=unique_code).exists():
                return unique_code

    def __str__(self):
        return self.name

class Livraison(models.Model):
    id = models.AutoField(db_column='id', primary_key=True)
    name = models.CharField(max_length=255, verbose_name='Nom')
    reservation = models.ForeignKey('Reservation', on_delete=models.CASCADE,db_column='reservation', related_name='livraisons', verbose_name='Reservation')
    total_prolone = models.IntegerField(verbose_name='Prolongation', null=True, blank=True)
    total_prolone_eur = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Prolongation (EUR)', null=True, blank=True)
    lv_type = models.CharField(max_length=20, choices=[('livraison', 'D'), ('restitution', 'R')], verbose_name='Type')
    status = models.CharField(max_length=50, verbose_name='État', null=True, blank=True)
    note_lv_d = models.TextField(verbose_name='Note LV Début', null=True, blank=True)
    note_lv_r = models.TextField(verbose_name='Note LV Retour', null=True, blank=True)
    date_heure_debut = models.DateTimeField(verbose_name='Date Début', null=True, blank=True)
    date_de_reservation = models.DateTimeField(verbose_name='Date de Réservation', null=True, blank=True)
    date_heure_fin = models.DateTimeField(verbose_name='Date Fin', null=True, blank=True)
    nbr_jour_reservation = models.IntegerField(verbose_name='Durée de Réservation', null=True, blank=True)
    duree_dereservation = models.CharField(max_length=255, verbose_name='Durée', null=True, blank=True)

    lieu_depart = models.ForeignKey('Lieux', on_delete=models.SET_NULL,db_column='lieu_depart', null=True, blank=True, related_name='depart_livraisons', verbose_name='Lieu de Départ')
    zone = models.ForeignKey('Zone', on_delete=models.SET_NULL,db_column='zone', null=True, blank=True, verbose_name='Zone')
    lieu_retour = models.ForeignKey('Lieux', on_delete=models.SET_NULL,db_column='lieu_retour', null=True, blank=True, related_name='retour_livraisons', verbose_name='Lieu de Retour')
    vehicule = models.ForeignKey('Vehicule', on_delete=models.SET_NULL,db_column='vehicule', null=True, blank=True, verbose_name='Véhicule')
    modele = models.ForeignKey('Modele', on_delete=models.SET_NULL, null=True,db_column='modele', blank=True, verbose_name='Modèle')
    lieu_retour_zone = models.ForeignKey('Zone', on_delete=models.SET_NULL,db_column='lieu_retour_zone', null=True, blank=True, verbose_name=' lieu retour Zone')

    caution_classic = models.FloatField(verbose_name='Caution Classique', null=True, blank=True)
    caution_red = models.FloatField(verbose_name='Caution Réduite', null=True, blank=True)
    caution_classic_eur = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Caution (EUR)', null=True, blank=True)
    carburant = models.CharField(max_length=50, verbose_name='Carburant', null=True, blank=True)

    client = models.ForeignKey('ListeClient', on_delete=models.SET_NULL,db_column='client', null=True, blank=True, verbose_name='Client')
    nom = models.CharField(max_length=255, verbose_name='Nom Client', null=True, blank=True)
    prenom = models.CharField(max_length=255, verbose_name='Prénom Client', null=True, blank=True)
    email = models.EmailField(verbose_name='Email', null=True, blank=True)
    mobile = models.CharField(max_length=20, verbose_name='Mobile', null=True, blank=True)
    categorie_client = models.ForeignKey('CategorieClient', on_delete=models.SET_NULL,db_column='categorie_client', null=True, blank=True, editable=False)

    kilomtrage = models.IntegerField(verbose_name='Kilométrage', null=True, blank=True)
    siege_bebe = models.BooleanField(default=False, verbose_name='Siège Bébé')
    document_vehicule = models.BooleanField(default=True, verbose_name='Document Véhicule')
    garantie = models.BooleanField(default=False, verbose_name='Caution Déposée')
    etat_carburant = models.CharField(max_length=20, choices=[
        ('plein', 'Plein carburant'),
        ('demi', '1/2 plein carburant'),
        ('tiere', '1/3 plein carburant'),
        ('quart', '1/4 plein carburant'),
    ], verbose_name='État du Carburant', null=True, blank=True)
    document_fournis = models.CharField(max_length=20, choices=[
        ('passport', 'Passport'),
        ('cin', 'CIN'),
    ], verbose_name='Document Fourni', null=True, blank=True)
    type_caution = models.CharField(max_length=20, choices=[
        ('espece', 'Espèce'),
        ('depose', 'Déposée'),
    ], verbose_name='Type caution', null=True, blank=True)

    payer_type = models.CharField(max_length=20, choices=[
        ('liquide', 'Liquide'),
        ('en_ligne', 'En ligne'),
    ], verbose_name='Type paiement', null=True, blank=True)
    #signature = models.TextField(verbose_name='Signature', null=True, blank=True)

    total_da = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Total Dégradation (DA)', null=True, blank=True)
    total_eur = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Dégradation (EUR)', null=True, blank=True)

    stage = models.CharField(max_length=20, choices=[
        ('reserve', 'Planifié'),
        ('livre', 'Livré'),
    ], default='reserve', verbose_name='Étape')

    total_da = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Total dégradation (DA)")
    )
    total_eur = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Dégradation (EUR)")
    )
    total_restitution_eur = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Total restitution (EUR)")
    )
    lv_note = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("Note")
    )
    assurance_complementaire = models.BooleanField(
        default=False,
        verbose_name=_("Assurance complémentaire")
    )
    change_lieu_retour = models.BooleanField(
        default=False,
        verbose_name=_("Changer lieu de retour")
    )
    change_heure_retour = models.BooleanField(
        default=False,
        verbose_name=_("Changer heure de retour")
    )
    action_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Date")
    )
    action_lieu = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        verbose_name=_("Lieu")
    )
    color = models.IntegerField(
        null=True,
        blank=True,
        verbose_name=_("Couleur")
    )
    total_reduit_euro = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Total réduit (EUR)")
    )
    date_retour_one = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_("Ancienne date retour")
    )
    lieu_retour_one = models.ForeignKey(
        'Lieux',
        on_delete=models.SET_NULL,
        db_column='lieu_retour_one',
        related_name='anciennes_livraisons',
        null=True,
        verbose_name=_("Ancien lieu retour")
    )
    total_rduit_one = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Ancien total")
    )
    ecart_a_paye = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Écart à payer")
    )
    montant_dz_pay = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Total  (DA)")
    )
    montant_euro_pay = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("Total (EUR)")
    )

    penalit_klm_dinar = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("penalite klm (DA)")
    )

    penalit_carburant = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name=_("penalite carburant (DA)")
    )
    opt_protection =  models.CharField()

    opt_carburant = models.ForeignKey(Options, on_delete=models.SET_NULL, related_name='+',db_column='opt_carburant', null=True, blank=True, verbose_name='Lieu de Départ')
    opt_carburant_check = models.BooleanField()
    opt_klm = models.ForeignKey(Options, on_delete=models.SET_NULL, related_name='+',db_column='opt_klm', null=True, blank=True, verbose_name='Lieu de Départ')
    opt_klm_check = models.BooleanField()
    opt_nd_driver = models.ForeignKey(Options, on_delete=models.SET_NULL, related_name='+',db_column='opt_nd_driver', null=True, blank=True, verbose_name='Lieu de Départ')
    opt_nd_driver_check = models.BooleanField()
    opt_sb_a = models.ForeignKey(Options, on_delete=models.SET_NULL, related_name='+',db_column='opt_sb_a', null=True, blank=True, verbose_name='Lieu de Départ')
    opt_sb_a_check = models.BooleanField()
    opt_sb_b = models.ForeignKey(Options, on_delete=models.SET_NULL, related_name='+',db_column='opt_sb_b', null=True, blank=True, verbose_name='Lieu de Départ')
    opt_sb_b_check = models.BooleanField()
    opt_sb_c = models.ForeignKey(Options, on_delete=models.SET_NULL, related_name='+',db_column='opt_sb_c', null=True, blank=True, verbose_name='Lieu de Départ')
    opt_sb_c_check = models.BooleanField()

    date_depart_char_lv = models.CharField(null=True, blank=True, db_column='date_depart_char_')
    date_retour_char_lv = models.CharField(null=True, blank=True, db_column='date_retour_char_')
    heure_depart_char_lv = models.CharField(null=True, blank=True, db_column='heure_depart_char_')
    heure_retour_char_lv = models.CharField(null=True, blank=True, db_column='heure_retour_char_')
    num_vol = models.CharField()

    opt_protection_caution = models.IntegerField(null=True, blank=True)

    total_payer = models.FloatField(null=True, blank=True)
    total_payer_dz = models.FloatField(null=True, blank=True)
    date_de_livraison = models.DateTimeField(null=True, blank=True)
    degradation_limit_euro = models.FloatField(db_column="degradation_limit_euro",null=True, blank=True)


    class Meta:
        db_table = 'livraison'
        managed = False


    def __str__(self):
        return self.name

class BookCar(models.Model):

    name = models.CharField(max_length=255, verbose_name='Name',default='test')
    lieu_depart = models.ForeignKey(
        Lieux,
        related_name='lieu_depart',
        db_column='lieu_depart',
        on_delete=models.CASCADE,
        verbose_name='Lieu de départ'
    )
    zone = models.ForeignKey(
        Zone,
        db_column='zone',
        on_delete=models.CASCADE,
        verbose_name='Zone de départ',
        editable=False,
        null=True,
        blank=True
    )
    lieu_retour = models.ForeignKey(
        Lieux,
        related_name='lieu_retour',
        db_column='lieu_retour',
        on_delete=models.CASCADE,
        verbose_name='Lieu de retour'
    )
    date_depart = models.DateField(verbose_name='Date de départ')
    date_retour = models.DateField(verbose_name='Date de retour')
    heure_debut = models.CharField(max_length=5, verbose_name='Heure début')
    heure_fin = models.CharField(max_length=5, verbose_name='Heure Fin')

    class Meta:
        db_table = 'book_car'

    def save(self, *args, **kwargs):
        if self.lieu_depart and self.lieu_depart.zone:
            self.zone = self.lieu_depart.zone
        super().save(*args, **kwargs)


class SujetContact(models.Model):
    name = models.CharField(max_length=255)
    description = models.CharField(max_length=255, null=True, blank=True)
    icone = models.CharField(max_length=64)
    sequence = models.IntegerField(null=True)
    active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        managed = False
        db_table = 'sujet_contact'
        ordering = ['sequence', 'id']


class ContactMessage(models.Model):
    name = models.CharField(max_length=255, verbose_name='ID', editable=False)
    nom_complet = models.CharField(max_length=255, verbose_name='Nom Complet', editable=False)
    email = models.CharField(max_length=255, verbose_name='E-mail', editable=False)
    message = models.TextField(verbose_name='Message', editable=False)
    client = models.ForeignKey(ListeClient, on_delete=models.CASCADE, verbose_name='Client', db_column='client')
    create_date = models.DateTimeField(verbose_name='Date')
    sujet = models.ForeignKey(SujetContact, null=True, blank=True, on_delete=models.SET_NULL, db_column='sujet_id', db_constraint=False)
    telephone = models.CharField(max_length=64, null=True, blank=True)
    source = models.CharField(max_length=20, default='site',
                              choices=[('site', 'Site web'), ('application', 'Application')])

    def __str__(self):
        return self.name

    class Meta:
        db_table = 'contact_message'




class ListeAttente(models.Model):
    name = models.CharField(max_length=255, verbose_name='id')
    client = models.ForeignKey(ListeClient, on_delete=models.CASCADE, verbose_name='Client', db_column='client')
    full_name = models.CharField(max_length=255, verbose_name='Nom et Prenom')
    email = models.CharField(max_length=255, verbose_name='Email')
    phone_number = models.CharField(max_length=255, verbose_name='Numero de telephone')
    car_model = models.ForeignKey(Modele, on_delete=models.CASCADE, verbose_name='Modele', db_column='car_model')
    lieu_depart = models.ForeignKey(Lieux, on_delete=models.CASCADE, related_name='departures',db_column='lieu_depart', verbose_name='Lieu de depart')
    date_depart = models.DateField(verbose_name='Date de depart')
    lieu_retour = models.ForeignKey(Lieux, on_delete=models.CASCADE, related_name='returns',db_column='lieu_retour', verbose_name='Lieu de retour')
    date_retour = models.DateField(verbose_name='Date de retour')
    heure_debut = models.CharField(max_length=5, verbose_name='Heure début')
    heure_fin = models.CharField(max_length=5, verbose_name='Heure Fin')
    heure_debut_float = models.FloatField(verbose_name='Heure début (float)', editable=False)
    heure_fin_float = models.FloatField(verbose_name='Heure Fin (float)', editable=False)

    def save(self, *args, **kwargs):
        self.heure_debut_float = self._convert_hour_to_float(self.heure_debut)
        self.heure_fin_float = self._convert_hour_to_float(self.heure_fin)
        super().save(*args, **kwargs)

    def _convert_hour_to_float(self, heure_str):
        if heure_str:
            try:
                time_obj = datetime.strptime(heure_str, '%H:%M')
                return time_obj.hour + time_obj.minute / 60
            except ValueError:
                raise ValidationError(f"L'heure {heure_str} n'est pas au format HH:MM")
        return 0.0

    def __str__(self):
        return self.name

    class Meta:
        db_table = 'lite_atente'

#test
class ConditionAnnulation(models.Model):
    name = models.CharField(max_length=255, default='condition d annulation')
    haute_saison = models.ForeignKey(Saison, on_delete=models.SET_NULL, db_column='haute_saison', null=True, related_name='haute_saison')
    basse_saison = models.ForeignKey(Saison, on_delete=models.SET_NULL, db_column='basse_saison', null=True, related_name='basse_saison')
    haute_montant = models.IntegerField(verbose_name='Jour Haute saison')
    basse_montant = models.IntegerField(verbose_name='Jour Basse saison')

    def __str__(self):
        return self.name
    class Meta:
        db_table = 'condition_annulation'

from django.core.validators import MinValueValidator

class Payment(models.Model):
    name = models.CharField(max_length=255, unique=True, editable=False)
    reservation = models.ForeignKey(Reservation, db_column='reservation', on_delete=models.CASCADE,related_name='payments')
    vehicule = models.ForeignKey(Vehicule, on_delete=models.CASCADE,db_column='vehicule', null=True, blank=True,related_name='vehicule')
    modele = models.ForeignKey(Modele, on_delete=models.CASCADE, db_column='modele', verbose_name="Modèle", related_name='modele')
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE,db_column='zone', verbose_name="Zone de livraison",related_name='zone')
    total_reduit_euro = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency_id = models.IntegerField(blank=True, null=True)
    montant = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    montant_dzd = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    montant_eur_dzd = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    montant_dzd_eur = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    note = models.TextField(blank=True, null=True)
    total_reduit_dinar = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    ecart_eur = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    ecart_da = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    MODE_PAIEMENT_CHOICES = [
        ('carte', 'Banque'),
        ('liquide', 'Liquide'),
        ('autre', 'Autre'),
    ]
    mode_paiement = models.CharField(max_length=10, choices=MODE_PAIEMENT_CHOICES)
    total_encaisse = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    create_date = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.name:
            self.name = f'PAY-{self.reservation.id}'
        super().save(*args, **kwargs)
    
    def __str__(self):
        return self.name
    class Meta:
        db_table = 'revenue_record'


class HistoriqueSolde(models.Model):
    name = models.CharField(max_length=255)
    client = models.ForeignKey(ListeClient,db_column='client' ,on_delete=models.CASCADE, related_name='client')
    reservation = models.ForeignKey(Reservation,db_column='reservation', on_delete=models.CASCADE, related_name='historique_soldes')
    montant = models.DecimalField(max_digits=10, decimal_places=2)
    create_date = models.DateTimeField()
    TYPE_CHOICES = [
            ("parrain", "Parrain"),
            ("retour", "Retour anticipé"),
            ("jeste", "Jeste commercial"),
            ("consomation", "Consomation"),
            ("filleul", "Filleul")
    ]
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    
    def __str__(self):
        return f"{self.name} - {self.client} - {self.montant}"
    class Meta:
        db_table = 'historique_solde'


class NewsLetter(models.Model):
    name = models.CharField(max_length=255, verbose_name='Name')
    email = models.EmailField(verbose_name='Email')
    SUBSCRIBE_CHOICES = [
        ('oui', 'Oui'),
        ('non', 'Non'),
    ]
    subscribe = models.CharField(max_length=3, choices=SUBSCRIBE_CHOICES, default='oui', verbose_name='Civilité')

    def __str__(self):
        return self.name
    class Meta:
        db_table = 'news_letter'



class RefundTable(models.Model):
    name = models.CharField(max_length=100, verbose_name='ref', editable=False)
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE,db_column='reservation', verbose_name='Reservation')
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Montant')
    STATUS_CHOICES = [
        ('en_attent', 'En attent'),
        ('effectuer', 'Effectué'),
        ('refuser', 'Refusé'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='en_attent', verbose_name='Statut')
    date = models.DateTimeField(verbose_name='Date')
    action_date = models.DateTimeField(verbose_name='Date')
    note = models.TextField(verbose_name='Note')

    class Meta:
        db_table = 'refund_table'

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super(RefundTable, self).save(*args, **kwargs)
        if is_new:
            self.name = f'refund-{self.pk}'
            super(RefundTable, self).save(update_fields=['name'])

    def __str__(self):
        return self.name
    
class Prolongation(models.Model):
    STAGE_CHOICES = [
        ('en_attend', 'En Attend'),
        ('confirme', 'Confirmé'),
    ]
    
    name = models.CharField(
        max_length=255, 
        verbose_name='Name', 
        default='New',
        help_text='Nom de la prolongation'
    )
    effectuer_par = models.ForeignKey(
        Users,  
        on_delete=models.CASCADE,
        verbose_name='effectuer_par',
        db_column='effectuer_par',
        related_name='retours_avance'
    )
    
    stage = models.CharField(
        max_length=20,
        choices=STAGE_CHOICES,
        default='en_attend',
        verbose_name='Status'
    )
    reservation = models.ForeignKey(
        Reservation,  
        on_delete=models.CASCADE,
        verbose_name='Réservation',
        db_column='reservation',
        related_name='prolongations'
    )
    
    status = models.CharField(
        max_length=50,
        verbose_name='Etat de confirmation',
        blank=True,
        null=True
    )
    
    etat_reservation = models.CharField(
        max_length=50,
        verbose_name='Etat de réservation',
        blank=True,
        null=True
    )
    
    date_heure_debut = models.DateTimeField(
        verbose_name='Date heure début',
        null=True,
        blank=True
    )
    
    date_heure_fin = models.DateTimeField(
        verbose_name='Date heure fin',
        null=True,
        blank=True
    )
    
    nbr_jour_reservation = models.IntegerField(
        verbose_name='Durée (jours)',
        null=True,
        blank=True
    )
    
    duree_dereservation = models.CharField(
        max_length=100,
        verbose_name='Durée',
        blank=True,
        null=True
    )
    
    lieu_depart = models.ForeignKey(
        Lieux,  
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Lieu de départ',
        db_column='lieu_depart',
        related_name='prolongations_depart'
    )
    
    zone = models.ForeignKey(
        Zone,  
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Zone de départ',
        db_column='zone',
        related_name='prolongations_zone'
    )
    
    lieu_retour = models.ForeignKey(
        Lieux,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Lieu de retour',
        db_column='lieu_retour',
        related_name='prolongations_retour'
    )
    
    vehicule = models.ForeignKey(
        Vehicule,  
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Véhicule',
        db_column='vehicule',
        related_name='prolongations'
    )
    
    modele = models.ForeignKey(
        Modele,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Modèle',
        db_column='modele',
        related_name='prolongations'
    )
    
    categorie = models.ForeignKey(
        Categorie,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Catégorie',
        db_column='categorie',
        related_name='prolongations'
    )
    
    prix_jour = models.IntegerField(
        verbose_name='Prix par jour',
        default=0
    )
    
    prix_jour_two = models.IntegerField(
        verbose_name='Prix Jour Two',
        default=0
    )
    
    nbr_jour_two = models.IntegerField(
        verbose_name='Nombre de Jours Two',
        default=0
    )
    
    nbr_jour_one = models.IntegerField(
        verbose_name='Nombre de Jours One',
        default=0
    )
    
    frais_de_livraison = models.IntegerField(
        verbose_name='Frais de livraison',
        default=0
    )
    
    options_total = models.IntegerField(
        verbose_name='Total des options',
        default=0
    )
    
    total = models.IntegerField(
        verbose_name='Total Général',
        default=0
    )
    
    total_afficher = models.IntegerField(
        verbose_name='Total Afficher',
        default=0
    )
    
    prix_jour_afficher = models.FloatField(
        verbose_name='Prix par jour Afficher',
        default=0.0
    )
    
    supplements = models.IntegerField(
        verbose_name='Suppléments',
        default=0
    )
    
    retour_tard = models.IntegerField(
        verbose_name='Retour tard',
        default=0
    )
    
    date_prolonge = models.DateTimeField(
        verbose_name='Date prolongée',
        null=True,
        blank=True
    )
    
    nb_jour_prolonge = models.IntegerField(
        verbose_name='Jour prolongé',
        default=0,
        editable=False  
    )
    
    heure_prolonge = models.IntegerField(
        verbose_name='Heure prolongé',
        default=0,
        editable=False  
    )
    
    nb_jour_prolonge_l = models.CharField(
        max_length=50,
        verbose_name='Jour prolongé (libellé)',
        blank=True,
        editable=False
    )
    
    heure_prolonge_l = models.CharField(
        max_length=50,
        verbose_name='Heure prolongé (libellé)',
        blank=True,
        editable=False
    )
    
    prix_prolongation = models.IntegerField(
        verbose_name='Prix de prolongation',
        default=0,
        editable=False
    )
    
    total_option_prolonge = models.IntegerField(
        verbose_name='Total options prolongées',
        default=0,
        editable=False
    )
    
    total_prolongation = models.IntegerField(
        verbose_name='Total Prolongation',
        default=0,
        editable=False
    )
    
    supplements_prolonge = models.IntegerField(
        verbose_name='Suppléments Prolongés',
        default=0,
        editable=False
    )
    
    date_fin_un = models.DateTimeField(
        verbose_name='Ancienne date fin',
        null=True,
        blank=True
    )
    
    prix_prolongation_devise = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name='Prix de prolongation (devise)',
        default=0.00,
        editable=False
    )

    date_du_au = models.CharField()
    date_du_au_new = models.CharField()
    date_prolongation = models.DateTimeField()
    
    class Meta:
        db_table = 'prolongation'
        managed = False  

class RetourAvance(models.Model):
    
    name = models.CharField(max_length=255, verbose_name='Nom', null=True, blank=True)
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, db_column='reservation', verbose_name='Reservation')
    lieu_depart = models.ForeignKey(Lieux, on_delete=models.CASCADE, related_name='+', db_column='lieu_depart', verbose_name='lieu_depart')
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, db_column='zone', verbose_name='zone')
    lieu_retour = models.ForeignKey(Lieux, on_delete=models.CASCADE, related_name='+', db_column='lieu_retour', verbose_name='lieu_retour')
    
    date_retour_avance = models.DateTimeField(
        verbose_name='Date de retour avance', 
        null=True, 
        blank=True,
        help_text='Date prévue pour le retour anticipé'
    )
    effectuer_par = models.ForeignKey(
        Users,  
        on_delete=models.CASCADE,
        verbose_name='effectuer_par',
        db_column='effectuer_par',
        related_name='prolongationss'
    )
    
    differance_heure = models.IntegerField(
        verbose_name='Différence Heure',
        default=0,
        help_text='Différence en heures par rapport à la date de fin prévue'
    )
    
    date_du_au = models.CharField(
        max_length=255,
        verbose_name='Anciennes dates',
        blank=True,
        null=True,
        help_text='Dates originales de la réservation'
    )
    
    date_du_au_new = models.CharField(
        max_length=255,
        verbose_name='Nouvelles dates',
        blank=True,
        null=True,
        help_text='Nouvelles dates après modification'
    )
    
    date_retour_avance = models.DateTimeField(
        verbose_name='Date de prolongation',
        null=True,
        blank=True,
        help_text='Date à laquelle la modification a été effectuée'
    )
    prix_retour_avance = models.FloatField()

    class Meta:
        verbose_name = 'Retour Avancé'
        db_table = 'retour_avance'

    def __str__(self):
        return f"- {self.name or f'Réservation {self.reservation.name}'}"
    
class BlockCar(models.Model):
    vehicule = models.ForeignKey(
        Vehicule,
        on_delete=models.CASCADE,
        verbose_name="Véhicule à bloquer",
        related_name="blocks"
    )
    date_from = models.DateField(verbose_name="Du")
    date_to = models.DateField(verbose_name="Au")
    reason = models.TextField(verbose_name="Raison du blocage")
    class Meta:
        verbose_name = 'Blocker un vehicule'
        db_table = 'block_car'

class ReservationCorrection(models.Model):
    # Relations Many2one -> ForeignKey
    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.CASCADE,
        db_column='reservation',
        related_name="corrections",
        verbose_name="Réservation"
    )

    status = models.CharField(
        max_length=20,
        choices=[
            ('en_attend', 'En attente'),
            ('rejete', 'Rejeté'),
            ('annule', 'Annulé'),
            ('confirmee', 'Confirmé'),
        ],
        verbose_name="État confirmation",
        blank=True,
        null=True
    )

    date_depart = models.DateField(verbose_name="Date départ", blank=True, null=True)
    date_retour = models.DateField(verbose_name="Date retour", blank=True, null=True)
    heure_depart = models.CharField(max_length=10, verbose_name="Heure départ", blank=True, null=True)
    heure_retour = models.CharField(max_length=10, verbose_name="Heure retour", blank=True, null=True)

    vehicule = models.ForeignKey(
        Vehicule,
        on_delete=models.SET_NULL,
        db_column='vehicule',
        related_name="corrections",
        verbose_name="Véhicule",
        blank=True,
        null=True
    )

    status_new = models.CharField(
        max_length=20,
        choices=[
            ('en_attend', 'En attente'),
            ('rejete', 'Rejeté'),
            ('annule', 'Annulé'),
            ('confirmee', 'Confirmé'),
        ],
        verbose_name="Nouvel état confirmation",
        blank=True,
        null=True
    )

    date_depart_new = models.DateField(verbose_name="Nouvelle date départ", blank=True, null=True)
    date_retour_new = models.DateField(verbose_name="Nouvelle date retour", blank=True, null=True)
    heure_depart_new = models.CharField(max_length=10, verbose_name="Nouvelle heure départ", blank=True, null=True)
    heure_retour_new = models.CharField(max_length=10, verbose_name="Nouvelle heure retour", blank=True, null=True)

    vehicule_new = models.ForeignKey(
        Vehicule,
        on_delete=models.SET_NULL,
        db_column='vehicule_new',
        related_name="corrections_new",
        verbose_name="Nouveau véhicule",
        blank=True,
        null=True
    )

    class Meta:
        verbose_name = 'reservation correction'
        db_table = 'reservation_correction'



class GestionCaution(models.Model):

    STATUS_RESERVATION_CHOICES = [
        ('reserve', 'Réservée'),
        ('en_cours', 'En cours'),
        ('termine', 'Terminée'),
    ]

    STATUS_CHOICES = [
        ('depose', 'Déposée'),
        ('rembourse', 'Remboursée'),
        ('pas_rembourse', 'Pas de remboursement'),
        ('partiel_rembourse', 'Partiellement Remboursée'),
    ]

    name = models.CharField(max_length=255, blank=True, null=True)
    reservation = models.ForeignKey(
        'Reservation',
        on_delete=models.CASCADE,
        related_name='cautions',
        db_column='reservation'
    )

    date_heure_debut = models.DateTimeField()
    date_heure_fin = models.DateTimeField()
    date_de_reservation = models.DateTimeField()
    nbr_jour_reservation = models.IntegerField()
    caution = models.IntegerField()
    status_reservation = models.CharField(
        max_length=20,
        choices=STATUS_RESERVATION_CHOICES
    )
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        blank=True,
        null=True
    )
    montant_rembourse = models.IntegerField(
        blank=True,
        null=True
    )
    date_creation = models.DateTimeField()

    #fields extra 

    stripe_payment_intent_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="ID du PaymentIntent Stripe"
    )
    stripe_charge_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="ID du Charge Stripe"
    )
    stripe_refund_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="ID du Refund Stripe"
    )
    paiement_encaisse = models.BooleanField(
        default=False,
        help_text="Indique si le paiement a été encaissé"
    )
    date_encaissement = models.DateTimeField(
        blank=True,
        null=True,
        help_text="Date d'encaissement du paiement"
    )
    date_remboursement = models.DateTimeField(
        blank=True,
        null=True,
        help_text="Date du remboursement"
    )

    #end extra fields 
    
    def __str__(self):
        return f"Caution - {self.reservation}"
    
    class Meta:
        verbose_name = 'gestion des cautions'
        db_table = 'gestion_caution'


# Journal des modifications de réservation (tables créées et gérées par Odoo : INSERT uniquement)
class ReservationHistorique(models.Model):
    id = models.AutoField(primary_key=True)
    reservation_id = models.IntegerField()
    date_action = models.DateTimeField()
    auteur_type = models.CharField(max_length=20)
    user_id = models.IntegerField(null=True, blank=True)
    client_id = models.IntegerField(null=True, blank=True)
    auteur_nom = models.CharField(max_length=255, null=True, blank=True)
    auteur_role = models.CharField(max_length=255, null=True, blank=True)
    action = models.CharField(max_length=50)
    rubrique = models.CharField(max_length=50)
    create_uid = models.IntegerField(null=True, blank=True)
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.IntegerField(null=True, blank=True)
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'reservation_historique'
        managed = False


class ReservationHistoriqueLigne(models.Model):
    id = models.AutoField(primary_key=True)
    historique = models.ForeignKey('ReservationHistorique', on_delete=models.DO_NOTHING, db_column='historique_id', related_name='lignes')
    champ = models.CharField(max_length=50)
    champ_libelle = models.CharField(max_length=255)
    valeur_avant = models.CharField(max_length=255, null=True, blank=True)
    valeur_apres = models.CharField(max_length=255, null=True, blank=True)
    reservation_id = models.IntegerField()
    date_action = models.DateTimeField()
    rubrique = models.CharField(max_length=50)
    auteur_type = models.CharField(max_length=20)
    create_uid = models.IntegerField(null=True, blank=True)
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.IntegerField(null=True, blank=True)
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'reservation_historique_ligne'
        managed = False


# ============================================================
# Demandes « Avec chauffeur » (tables gérées par Odoo)
# ============================================================

class AvecChauffeurRaison(models.Model):
    TYPE_RAISON_CHOICES = [
        ('rejet', 'Rejet'),
        ('refus_client', 'Refus client'),
    ]
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    type_raison = models.CharField(max_length=50, choices=TYPE_RAISON_CHOICES)
    active = models.BooleanField(null=True, blank=True, default=True)
    create_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='create_uid', null=True, blank=True, related_name='ac_raison_create')
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='write_uid', null=True, blank=True, related_name='ac_raison_write')
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'avec_chauffeur_raison'
        managed = False

    def __str__(self):
        return self.name


class AvecChauffeur(models.Model):
    TYPE_VEHICULE_CHOICES = [
        ('berline', 'Berline'),
        ('suv', 'SUV'),
        ('van_7', 'Van 7 places'),
        ('minibus_16', 'Minibus 16 places'),
    ]
    TYPE_PRESTATION_CHOICES = [
        ('transfert', 'Transfert'),
        ('navette', 'Navette'),
        ('convoi_diplomatique', 'Convoi diplomatique'),
        ('mise_disposition', 'Mise à disposition'),
        ('autre', 'Autre'),
    ]
    STATUT_CHOICES = [
        ('demande', 'Demande'),
        ('devis_envoye', 'Devis envoyé'),
        ('accepte', 'Accepté'),
        ('consomme', 'Consommé'),
        ('rejete', 'Rejeté'),
        ('annule_client', 'Annulé par le client'),
    ]
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True)
    nom = models.CharField(max_length=255, null=True, blank=True)
    prenom = models.CharField(max_length=255, null=True, blank=True)
    telephone = models.CharField(max_length=255, null=True, blank=True)
    email = models.CharField(max_length=255, null=True, blank=True)
    message = models.TextField(null=True, blank=True)
    numero_vol = models.CharField(max_length=255, null=True, blank=True)
    type_vehicule = models.CharField(max_length=50, choices=TYPE_VEHICULE_CHOICES, null=True, blank=True)
    nombre_passagers = models.IntegerField(null=True, blank=True)
    nombre_bagages = models.IntegerField(null=True, blank=True)
    aeroport = models.ForeignKey(Lieux, on_delete=models.DO_NOTHING, db_column='aeroport_id', null=True, blank=True, related_name='avec_chauffeur_aeroport')
    trajet = models.TextField(null=True, blank=True)
    date_depart = models.DateField(null=True, blank=True)
    heure_depart = models.FloatField(null=True, blank=True)
    date_retour = models.DateField(null=True, blank=True)
    heure_retour = models.FloatField(null=True, blank=True)
    type_prestation = models.CharField(max_length=50, choices=TYPE_PRESTATION_CHOICES, null=True, blank=True)
    statut = models.CharField(max_length=50, choices=STATUT_CHOICES, default='demande')
    prix_propose = models.FloatField(null=True, blank=True)
    date_devis = models.DateTimeField(null=True, blank=True)
    devis_par = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='devis_par', null=True, blank=True, related_name='ac_devis_par')
    raison_rejet = models.ForeignKey(AvecChauffeurRaison, on_delete=models.DO_NOTHING, db_column='raison_rejet_id', null=True, blank=True, related_name='ac_rejets')
    raison_refus = models.ForeignKey(AvecChauffeurRaison, on_delete=models.DO_NOTHING, db_column='raison_refus_id', null=True, blank=True, related_name='ac_refus')
    date_traitement = models.DateTimeField(null=True, blank=True)
    traite_par = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='traite_par', null=True, blank=True, related_name='ac_traite_par')
    note_interne = models.TextField(null=True, blank=True)
    create_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='create_uid', null=True, blank=True, related_name='ac_create')
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='write_uid', null=True, blank=True, related_name='ac_write')
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'avec_chauffeur'
        managed = False
        ordering = ['-create_date']

    def __str__(self):
        return self.name


# ============================================================
# Demandes d'assistance (tables gérées par Odoo)
# ============================================================

class AssistanceSymptome(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    sequence = models.IntegerField(null=True, blank=True, default=10)
    active = models.BooleanField(null=True, blank=True, default=True)
    create_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='create_uid', null=True, blank=True, related_name='ast_symptome_create')
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='write_uid', null=True, blank=True, related_name='ast_symptome_write')
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'assistance_symptome'
        managed = False
        ordering = ['sequence', 'id']

    def __str__(self):
        return self.name


class AssistanceSituation(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    sequence = models.IntegerField(null=True, blank=True, default=10)
    active = models.BooleanField(null=True, blank=True, default=True)
    create_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='create_uid', null=True, blank=True, related_name='ast_situation_create')
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='write_uid', null=True, blank=True, related_name='ast_situation_write')
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'assistance_situation'
        managed = False
        ordering = ['sequence', 'id']

    def __str__(self):
        return self.name


class DemandeAssistance(models.Model):
    TYPE_ASSISTANCE_CHOICES = [
        ('panne', 'Panne'),
        ('accident', 'Accident'),
        ('crevaison', 'Crevaison'),
        ('cle_perdue', 'Clé perdue'),
    ]
    STATUT_CHOICES = [
        ('recherche_agent', "Recherche d'un agent"),
        ('agent_en_route', 'Agent en route'),
        ('intervention', 'Intervention sur place'),
        ('resolu', 'Résolu'),
    ]
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True)
    type_assistance = models.CharField(max_length=50, choices=TYPE_ASSISTANCE_CHOICES)
    lien_gps = models.CharField(max_length=255, null=True, blank=True)
    symptome = models.ForeignKey(AssistanceSymptome, on_delete=models.DO_NOTHING, db_column='symptome_id', null=True, blank=True, related_name='demandes')
    situation = models.ForeignKey(AssistanceSituation, on_delete=models.DO_NOTHING, db_column='situation_id', null=True, blank=True, related_name='demandes')
    description = models.TextField(null=True, blank=True)
    client = models.ForeignKey(ListeClient, on_delete=models.DO_NOTHING, db_column='client', null=True, blank=True, related_name='demandes_assistance')
    reservation = models.ForeignKey(Reservation, on_delete=models.DO_NOTHING, db_column='reservation', null=True, blank=True, related_name='demandes_assistance')
    date_creation = models.DateTimeField(null=True, blank=True)
    statut = models.CharField(max_length=50, choices=STATUT_CHOICES, default='recherche_agent')
    date_resolution = models.DateTimeField(null=True, blank=True)
    resolu_par = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='resolu_par', null=True, blank=True, related_name='ast_resolu_par')
    create_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='create_uid', null=True, blank=True, related_name='ast_create')
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='write_uid', null=True, blank=True, related_name='ast_write')
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'demande_assistance'
        managed = False
        ordering = ['-date_creation']

    def __str__(self):
        return self.name


class DemandeAssistancePhotoRel(models.Model):
    """Table de relation Odoo du champ demande.assistance.photo_ids (Many2many ir.attachment)."""
    demande_id = models.IntegerField()
    attachment_id = models.IntegerField(primary_key=True)

    class Meta:
        db_table = 'demande_assistance_photo_rel'
        managed = False
        unique_together = (('demande_id', 'attachment_id'),)


class MobileToken(models.Model):
    """Un enregistrement = une installation de l'app (un téléphone). Token UNIQUE."""
    PLATEFORMES = [
        ('android', 'Android'),
        ('ios', 'iOS'),
    ]

    client = models.ForeignKey(
        'ListeClient',
        on_delete=models.CASCADE,
        db_column='client_id',
        related_name='mobile_tokens'
    )
    token = models.CharField(max_length=4096, unique=True)
    plateforme = models.CharField(max_length=10, choices=PLATEFORMES, null=True, blank=True)
    appareil = models.CharField(max_length=255, null=True, blank=True)
    version_app = models.CharField(max_length=50, null=True, blank=True)
    date_derniere_utilisation = models.DateTimeField(null=True, blank=True)
    active = models.BooleanField(default=True)
    create_date = models.DateTimeField(null=True, blank=True)
    write_date = models.DateTimeField(null=True, blank=True)
    create_uid = models.IntegerField(null=True, blank=True)
    write_uid = models.IntegerField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'mobile_token'

    def __str__(self):
        return f"{self.client_id} - {self.plateforme} - {self.appareil}"


class NotificationType(models.Model):
    """Types de notification (filtres de l'app). Chercher par code, jamais par id."""
    code = models.CharField(max_length=64, unique=True)   # reservation, rappels, alertes, emails (offres plus tard)
    name = models.CharField(max_length=255)
    preference = models.CharField(max_length=32, null=True, blank=True)   # reservation_paiement | rappels | offres | critique
    icone = models.CharField(max_length=64, null=True, blank=True)
    sequence = models.IntegerField(null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = 'notification_type'

    def __str__(self):
        return f"{self.code}"


class NotificationModele(models.Model):
    """Sous-types (modèles) de notification. Chercher par code (ex. 'retour_1h')."""
    type = models.ForeignKey(
        'NotificationType',
        on_delete=models.PROTECT,
        db_column='type_id',
        related_name='modeles'
    )
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    titre = models.CharField(max_length=255)
    contenu = models.TextField(null=True, blank=True)
    icone = models.CharField(max_length=64, null=True, blank=True)
    avec_bouton = models.BooleanField(default=False)
    bouton_nom = models.CharField(max_length=255, null=True, blank=True)
    sequence = models.IntegerField(null=True, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        managed = False
        db_table = 'notification_modele'

    def __str__(self):
        return f"{self.code}"


class NotificationClient(models.Model):
    """Notifications reçues par un client (titre/contenu/bouton/icône copiés au moment de l'envoi)."""
    client = models.ForeignKey(
        'ListeClient',
        on_delete=models.CASCADE,
        db_column='client_id',
        related_name='notifications'
    )
    modele = models.ForeignKey(
        'NotificationModele',
        on_delete=models.PROTECT,
        db_column='modele_id',
        null=True,
        blank=True,
        related_name='notifications_client'
    )
    type = models.ForeignKey(
        'NotificationType',
        on_delete=models.PROTECT,
        db_column='type_id',
        null=True,
        blank=True,
        related_name='notifications_client'
    )
    titre = models.CharField(max_length=255)
    sous_titre = models.CharField(max_length=255, null=True, blank=True)
    contenu = models.TextField(null=True, blank=True)   # HTML possible
    bouton_nom = models.CharField(max_length=255, null=True, blank=True)
    icone = models.CharField(max_length=64, null=True, blank=True)
    lu = models.BooleanField(default=False)
    create_date = models.DateTimeField(null=True, blank=True)
    write_date = models.DateTimeField(null=True, blank=True)
    create_uid = models.IntegerField(null=True, blank=True)
    write_uid = models.IntegerField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'notification_client'

    def __str__(self):
        return f"{self.client_id} - {self.titre}"


# =============================================================================
# Contestation des frais (tables créées et gérées par Odoo : managed = False)
# =============================================================================

class ContestationMotif(models.Model):
    """Motifs proposés au client (contestation_motif). Lire avec active=True, jamais en dur."""
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    sequence = models.IntegerField(null=True, blank=True, default=10)
    active = models.BooleanField(null=True, blank=True, default=True)
    create_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='create_uid', null=True, blank=True, related_name='ctf_motif_create')
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='write_uid', null=True, blank=True, related_name='ctf_motif_write')
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'contestation_motif'
        managed = False
        ordering = ['sequence', 'id']

    def __str__(self):
        return self.name


class ContestationFrais(models.Model):
    """Une contestation des frais retenus à la restitution (contestation_frais).
    Le backend crée la ligne (statut 'demande_recue') ; statut / décision sont changés dans Odoo seulement."""
    STATUT_CHOICES = [
        ('demande_recue', 'Demande reçue'),
        ('en_cours', 'En cours de traitement'),
        ('decision', 'Décision rendue'),
    ]
    DECISION_CHOICES = [
        ('frais_retenus', 'Frais retenus'),
        ('frais_liberes', 'Frais libérés'),
    ]
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True)
    reservation = models.ForeignKey(Reservation, on_delete=models.DO_NOTHING, db_column='reservation', related_name='contestations_frais')
    restitution = models.ForeignKey(Livraison, on_delete=models.DO_NOTHING, db_column='restitution', null=True, blank=True, related_name='contestations_frais')
    client = models.ForeignKey(ListeClient, on_delete=models.DO_NOTHING, db_column='client', null=True, blank=True, related_name='contestations_frais')
    motif = models.ForeignKey(ContestationMotif, on_delete=models.DO_NOTHING, db_column='motif_id', null=True, blank=True, related_name='contestations')
    description = models.TextField(null=True, blank=True)
    date_creation = models.DateTimeField(null=True, blank=True)
    statut = models.CharField(max_length=50, choices=STATUT_CHOICES, default='demande_recue')
    decision = models.CharField(max_length=50, choices=DECISION_CHOICES, null=True, blank=True)
    explication = models.TextField(null=True, blank=True)
    date_decision = models.DateTimeField(null=True, blank=True)
    decide_par = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='decide_par', null=True, blank=True, related_name='ctf_decide_par')
    create_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='create_uid', null=True, blank=True, related_name='ctf_create')
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='write_uid', null=True, blank=True, related_name='ctf_write')
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'contestation_frais'
        managed = False
        ordering = ['-date_creation']

    def __str__(self):
        return self.name


class ContestationFraisPhoto(models.Model):
    """Table de relation Odoo du champ contestation.frais.photo_ids (Many2many ir.attachment)."""
    contestation_id = models.IntegerField()
    attachment_id = models.IntegerField(primary_key=True)

    class Meta:
        db_table = 'contestation_frais_photo_rel'
        managed = False
        unique_together = (('contestation_id', 'attachment_id'),)


# =============================================================================
# Dégradations constatées à la restitution (tables Odoo, lecture seule : managed = False)
# reservation -> livraison (lv_type = 'restitution') -> degradation
# =============================================================================

class BaremeDegradation(models.Model):
    """Ligne du barème des dégradations (bareme_degradation). Seuls id et name sont utilisés."""
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'bareme_degradation'
        managed = False

    def __str__(self):
        return self.name or str(self.id)


class Degradation(models.Model):
    """Une dégradation constatée sur une restitution. prix / prix_eur sont calculés par Odoo
    après la couverture de la protection (0 = couvert). Photo = ir_attachment (res_model 'degradation', res_field 'photo')."""
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255, null=True, blank=True)
    livraison = models.ForeignKey(Livraison, on_delete=models.DO_NOTHING, db_column='livraison', null=True, blank=True, related_name='degradations')
    categorie_lv = models.IntegerField(null=True, blank=True)
    type_degradation = models.IntegerField(null=True, blank=True)
    bareme = models.ForeignKey(BaremeDegradation, on_delete=models.DO_NOTHING, db_column='degradation', null=True, blank=True, related_name='degradations')
    type = models.IntegerField(null=True, blank=True)
    categorie = models.IntegerField(null=True, blank=True)
    devise = models.IntegerField(null=True, blank=True)
    devise_eur = models.IntegerField(null=True, blank=True)
    prix = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    prix_eur = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    note = models.TextField(null=True, blank=True)
    create_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='create_uid', null=True, blank=True, related_name='degradation_create')
    create_date = models.DateTimeField(null=True, blank=True)
    write_uid = models.ForeignKey(Users, on_delete=models.DO_NOTHING, db_column='write_uid', null=True, blank=True, related_name='degradation_write')
    write_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'degradation'
        managed = False
        ordering = ['id']

    def __str__(self):
        return str(self.id)
