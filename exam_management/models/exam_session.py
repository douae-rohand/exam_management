from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ExamSession(models.Model):
    _name = 'exam.session'
    _description = "Session d'examens"

    name = fields.Char(string="Session", required=True)
    date_start = fields.Date(string="Date de début", required=True)
    date_end = fields.Date(string="Date de fin", required=True)
    exam_ids = fields.One2many(
        comodel_name='exam.exam',
        inverse_name='session_id',
        string="Examens",
    )
    slot_ids = fields.One2many(
        comodel_name='exam.slot',
        inverse_name='session_id',
        string="Créneaux",
    )
    min_invigilators = fields.Integer(
        string="Surveillants minimum par salle",
        default=1,
    )
    max_invigilators = fields.Integer(
        string="Surveillants maximum par salle",
        default=2,
    )
    rest_minutes = fields.Integer(
        string="Repos minimum entre surveillances (minutes)",
        default=0,
    )

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for session in self:
            if session.date_start and session.date_end \
                    and session.date_end < session.date_start:
                raise ValidationError(_("La date de fin doit être égale ou postérieure à la date de début."))
