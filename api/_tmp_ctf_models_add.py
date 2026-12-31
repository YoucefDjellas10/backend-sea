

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
