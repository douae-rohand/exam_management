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

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for unavailability in self:
            if unavailability.date_start and unavailability.date_end \
                    and unavailability.date_end <= unavailability.date_start:
                raise ValidationError(_("La date de fin doit être postérieure à la date de début."))
