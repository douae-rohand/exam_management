from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ExamRoomUnavailability(models.Model):
    _name = 'exam.room.unavailability'
    _description = "Indisponibilité de salle"

    room_id = fields.Many2one(
        comodel_name='exam.room',
        string="Salle",
        required=True,
        ondelete='cascade',
    )
    date_start = fields.Datetime(string="Début", required=True)
    date_end = fields.Datetime(string="Fin", required=True)
    reason = fields.Char(string="Motif")

    @api.depends('room_id', 'date_start')
    def _compute_display_name(self):
        """Titre lisible dans le fil d'Ariane (sinon Odoo affiche « modèle, id »)."""
        for unavailability in self:
            if unavailability.room_id and unavailability.date_start:
                start = fields.Datetime.context_timestamp(
                    unavailability, unavailability.date_start)
                unavailability.display_name = _(
                    "Indisponibilité de %(name)s le %(start)s",
                    name=unavailability.room_id.display_name,
                    start=fields.Datetime.to_string(start),
                )
            else:
                unavailability.display_name = _("Indisponibilité de salle")

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for unavailability in self:
            if unavailability.date_start and unavailability.date_end \
                    and unavailability.date_end <= unavailability.date_start:
                raise ValidationError(_("La date de fin doit être postérieure à la date de début."))
