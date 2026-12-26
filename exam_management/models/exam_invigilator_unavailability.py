from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

MANAGER_GROUP = 'exam_management.group_exam_manager'


class ExamInvigilatorUnavailability(models.Model):
    _name = 'exam.invigilator.unavailability'
    _description = "Indisponibilité de surveillant"

    invigilator_id = fields.Many2one(
        comodel_name='exam.invigilator',
        string="Surveillant",
        required=True,
        ondelete='cascade',
    )
    date_start = fields.Datetime(string="Début", required=True)
    date_end = fields.Datetime(string="Fin", required=True)
    reason = fields.Char(string="Motif")

    @api.depends('invigilator_id', 'date_start')
    def _compute_display_name(self):
        """Titre lisible dans le fil d'Ariane (sinon Odoo affiche « modèle, id »)."""
        for unavailability in self:
            if unavailability.invigilator_id and unavailability.date_start:
                start = fields.Datetime.context_timestamp(
                    unavailability, unavailability.date_start)
                unavailability.display_name = _(
                    "Indisponibilité de %(name)s le %(start)s",
                    name=unavailability.invigilator_id.display_name,
                    start=fields.Datetime.to_string(start),
                )
            else:
                unavailability.display_name = _("Indisponibilité de surveillant")

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for unavailability in self:
            if unavailability.date_start and unavailability.date_end \
                    and unavailability.date_end <= unavailability.date_start:
                raise ValidationError(_("La date de fin doit être postérieure à la date de début."))

    # ------------------------------------------------------------------
    # Auto-service d'un surveillant (étape 8B)
    #
    # Le droit d'accès (security/ir.access.csv) donne au groupe « Surveillant »
    # un domaine limité à ses propres indisponibilités. Ce domaine s'applique à
    # la lecture, la modification et la suppression, mais pas à la création
    # (le contrôle de création n'est fait qu'au niveau du modèle, pas par
    # domaine). La règle « à venir » ne peut pas non plus figurer dans le
    # domaine : celui-ci est mis en cache et ne doit pas dépendre de l'heure.
    # Ces deux règles sont donc appliquées en Python ci-dessous.
    # ------------------------------------------------------------------

    def _is_manager(self):
        return self.env.user.has_group(MANAGER_GROUP)

    def _own_invigilator(self):
        return self.env['exam.invigilator'].search(
            [('user_id', '=', self.env.user.id)], limit=1)

    @api.model
    def _check_start_in_future(self, date_start):
        """Une indisponibilité se saisit toujours dans le futur."""
        if not date_start or date_start <= fields.Datetime.now():
            raise UserError(_(
                "Vous ne pouvez gérer que vos indisponibilités à venir "
                "(début dans le futur)."))

    def _concerned_exams(self, invigilators):
        """Examens dont le planning place l'un de ces surveillants."""
        invigilators = invigilators.exists()
        if not invigilators:
            return self.env['exam.exam']
        return self.env['exam.exam'].sudo().search([
            ('room_line_ids.invigilator_ids', 'in', invigilators.ids),
        ])

    def _refresh_concerned_anomalies(self, invigilators):
        """Recalcule et enregistre l'anomalie des examens concernés.

        Le champ `exam.exam.anomalies` est calculé et stocké, avec une dépendance
        sur les indisponibilités des surveillants : une écriture le marque donc
        normalement « à recalculer ». Mais son calcul lit les indisponibilités de
        TOUS les surveillants placés sur l'examen, alors qu'un surveillant n'a le
        droit de lire que les siennes (domaine de security/ir.access.csv). Sans ce
        recalcul forcé, la saisie d'un surveillant lèverait une AccessError.

        Justification du sudo() : il sert uniquement à écrire le champ calculé ;
        il n'expose aucune donnée à l'utilisateur courant (le résultat n'est lu
        que par le serveur pour être stocké).
        """
        exams = self._concerned_exams(invigilators)
        if exams:
            exams.invalidate_recordset(['anomalies'])
            exams.mapped('anomalies')

    @api.model_create_multi
    def create(self, vals_list):
        is_manager = self._is_manager()
        if not is_manager:
            own = self._own_invigilator()
            for vals in vals_list:
                if not own or vals.get('invigilator_id') != own.id:
                    raise AccessError(_(
                        "Vous ne pouvez créer que vos propres indisponibilités."))
                self._check_start_in_future(vals.get('date_start'))
        records = super().create(vals_list)
        if not is_manager:
            self._refresh_concerned_anomalies(records.invigilator_id)
        return records

    def write(self, vals):
        is_manager = self._is_manager()
        if not is_manager:
            own = self._own_invigilator()
            for unavailability in self:
                self._check_start_in_future(unavailability.date_start)
            if 'invigilator_id' in vals and (not own or vals['invigilator_id'] != own.id):
                raise AccessError(_(
                    "Vous ne pouvez modifier que vos propres indisponibilités."))
            if 'date_start' in vals:
                self._check_start_in_future(vals['date_start'])
        invigilators = self.invigilator_id
        result = super().write(vals)
        if not is_manager:
            self._refresh_concerned_anomalies(invigilators)
        return result

    def unlink(self):
        is_manager = self._is_manager()
        if not is_manager:
            for unavailability in self:
                self._check_start_in_future(unavailability.date_start)
        invigilators = self.invigilator_id
        result = super().unlink()
        if not is_manager:
            self._refresh_concerned_anomalies(invigilators)
        return result
