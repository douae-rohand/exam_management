from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ExamSlot(models.Model):
    _name = 'exam.slot'
    _description = "Créneau"

    session_id = fields.Many2one(
        comodel_name='exam.session',
        string="Session",
        required=True,
    )
    date_start = fields.Datetime(string="Début", required=True)
    date_end = fields.Datetime(string="Fin", required=True)
    name = fields.Char(
        string="Créneau",
        compute='_compute_name',
        store=True,
    )

    @api.depends('date_start', 'date_end')
    def _compute_name(self):
        for slot in self:
            if slot.date_start and slot.date_end:
                slot.name = "%s - %s" % (
                    slot.date_start.strftime('%d/%m/%Y %H:%M'),
                    slot.date_end.strftime('%d/%m/%Y %H:%M'),
                )
            else:
                slot.name = ''

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for slot in self:
            if slot.date_start and slot.date_end and slot.date_end <= slot.date_start:
                raise ValidationError(_("La fin du créneau doit être postérieure au début."))

    @api.constrains('date_start', 'date_end', 'session_id')
    def _check_within_session(self):
        for slot in self:
            if slot.session_id and slot.date_start and slot.date_end:
                if slot.date_start.date() < slot.session_id.date_start \
                        or slot.date_end.date() > slot.session_id.date_end:
                    raise ValidationError(_("Le créneau doit être compris dans les dates de la session."))

    @api.constrains('date_start', 'date_end')
    def _check_exam_conflicts(self):
        """Une modification du créneau revalide les conflits des examens concernés."""
        exams = self.env['exam.exam'].search([('slot_id', 'in', self.ids)])
        if exams:
            exams.invalidate_recordset(['date_start', 'date_end'], flush=False)
            exams._check_conflicts()
