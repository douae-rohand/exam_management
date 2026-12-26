from datetime import UTC, datetime, time, timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class ExamRoomAvailabilityWizard(models.TransientModel):
    _name = 'exam.room.availability.wizard'
    _description = "Assistant de disponibilité des salles"

    date = fields.Date(
        string="Date",
        required=True,
        default=fields.Date.context_today,
    )
    slot_id = fields.Many2one(
        comodel_name='exam.slot',
        string="Créneau",
        required=True,
    )
    line_ids = fields.One2many(
        comodel_name='exam.room.availability.line',
        inverse_name='wizard_id',
        string="Salles",
    )

    @api.depends('date', 'slot_id')
    def _compute_display_name(self):
        """Titre lisible dans le fil d'Ariane (sinon Odoo affiche « modèle, id »)."""
        for wizard in self:
            if wizard.slot_id:
                wizard.display_name = _(
                    "Disponibilité des salles - %s", wizard.slot_id.display_name)
            else:
                wizard.display_name = _("Disponibilité des salles")

    # ------------------------------------------------------------------
    # Saisie
    # ------------------------------------------------------------------

    @api.onchange('date')
    def _onchange_date(self):
        """Limite les créneaux proposés à la journée choisie.

        Le domaine est calculé sur la journée locale du responsable (convertie
        en UTC, comme les dates stockées). Un créneau qui ne tombe plus le jour
        choisi est effacé.
        """
        domain = [('id', '=', False)]
        if self.date:
            start, end = self._day_bounds_utc(self.date)
            domain = [('date_start', '>=', start), ('date_start', '<', end)]
        if self.slot_id and self.slot_id.date_start:
            slot_day = fields.Datetime.context_timestamp(self, self.slot_id.date_start).date()
            if slot_day != self.date:
                self.slot_id = False
        return {'domain': {'slot_id': domain}}

    @api.model
    def _day_bounds_utc(self, day):
        """Bornes UTC [début, fin) de la journée locale de l'utilisateur."""
        start_local = datetime.combine(day, time.min, tzinfo=self.env.tz)
        end_local = start_local + timedelta(days=1)
        return (
            start_local.astimezone(UTC).replace(tzinfo=None),
            end_local.astimezone(UTC).replace(tzinfo=None),
        )

    # ------------------------------------------------------------------
    # Calcul
    # ------------------------------------------------------------------

    def action_show_availability(self):
        """Calcule le statut de chaque salle sur le créneau choisi, puis ouvre
        la liste des résultats (filtrable par statut et par type)."""
        self.ensure_one()
        if not self.date or not self.slot_id:
            raise UserError(_("Choisissez une date et un créneau."))
        start = self.slot_id.date_start
        end = self.slot_id.date_end
        self.line_ids.unlink()
        # Les salles archivées sont incluses pour être signalées « Indisponible ».
        rooms = self.env['exam.room'].with_context(active_test=False).search([])
        vals_list = []
        for room in rooms:
            status, exam, reason = self._room_status(room, start, end)
            vals_list.append({
                'wizard_id': self.id,
                'room_id': room.id,
                'status': status,
                'exam_id': exam.id,
                'reason': reason,
            })
        self.env['exam.room.availability.line'].create(vals_list)
        return {
            'type': 'ir.actions.act_window',
            'name': _("Disponibilité des salles (%s)", self.slot_id.display_name),
            'res_model': 'exam.room.availability.line',
            'view_mode': 'list',
            'domain': [('wizard_id', '=', self.id)],
            'target': 'current',
        }

    def _room_status(self, room, start, end):
        """Statut d'une salle sur la période (start, end).

        Réutilise les contrôles de conflits existants du modèle ``exam.exam`` :

        * ``_periods_overlap`` pour tester le chevauchement des périodes ;
        * la recherche d'occupation salle/examen déjà employée par
          ``_is_room_free`` et ``_find_room_conflicts`` ;
        * la logique d'indisponibilité (``room.state`` et ``unavailability_ids``
          avec leur ``reason``).

        Renvoie ``(statut, examen, motif)``. Un examen planifié prime sur une
        indisponibilité (les deux cas étant normalement exclusifs, car
        ``_check_rooms_available`` interdit d'affecter une salle indisponible).
        """
        ExamExam = self.env['exam.exam']
        empty_exam = self.env['exam.exam']
        occupancy = self.env['exam.exam.room'].search([
            ('room_id', '=', room.id),
            ('exam_id.date_start', '<', end),
            ('exam_id.date_end', '>', start),
        ], limit=1)
        if occupancy:
            return 'occupied', occupancy.exam_id, ''
        if not room.active:
            return 'unavailable', empty_exam, _("Salle archivée")
        if room.state == 'unavailable':
            return 'unavailable', empty_exam, _("Salle marquée indisponible")
        blocked = room.unavailability_ids.filtered(
            lambda u: ExamExam._periods_overlap(u.date_start, u.date_end, start, end))
        if blocked:
            return 'unavailable', empty_exam, blocked[0].reason or _("Indisponibilité de salle")
        return 'free', empty_exam, ''


class ExamRoomAvailabilityLine(models.TransientModel):
    _name = 'exam.room.availability.line'
    _description = "Disponibilité d'une salle"

    wizard_id = fields.Many2one(
        comodel_name='exam.room.availability.wizard',
        string="Assistant",
        required=True,
        ondelete='cascade',
    )
    room_id = fields.Many2one(
        comodel_name='exam.room',
        string="Salle",
        required=True,
    )
    code = fields.Char(related='room_id.code', string="Code")
    capacity = fields.Integer(related='room_id.capacity', string="Capacité")
    # Stocké : nécessaire au regroupement (group by) dans la recherche.
    room_type = fields.Selection(
        related='room_id.room_type',
        string="Type",
        store=True,
    )
    status = fields.Selection(
        selection=[
            ('free', "Libre"),
            ('occupied', "Occupée"),
            ('unavailable', "Indisponible"),
        ],
        string="Statut",
        required=True,
    )
    exam_id = fields.Many2one(
        comodel_name='exam.exam',
        string="Examen",
    )
    reason = fields.Char(string="Motif")
