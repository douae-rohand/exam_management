from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class ExamSlot(models.Model):
    _name = 'exam.slot'
    _description = "Créneau"

    _WATCHED_FIELDS = {'date_start', 'date_end'}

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

    # ------------------------------------------------------------------
    # Verrou et traçabilité du planning
    # ------------------------------------------------------------------

    def write(self, vals):
        if set(vals) & self._WATCHED_FIELDS \
                and not self.env.user.has_group('exam_management.group_exam_manager') \
                and self.filtered(lambda slot: slot.session_id.state == 'validated'):
            raise AccessError(_(
                "La session est validée : seul le responsable des examens peut modifier le planning."))
        snapshots = {slot.id: (slot.date_start, slot.date_end) for slot in self}
        result = super().write(vals)
        for slot in self:
            old_start, old_end = snapshots[slot.id]
            if (slot.date_start, slot.date_end) != (old_start, old_end):
                slot._log_schedule_change(old_start, old_end)
        return result

    def unlink(self):
        used = self.filtered(
            lambda slot: slot.session_id.state == 'validated'
            and self.env['exam.exam'].search_count([('slot_id', '=', slot.id)]))
        if used:
            raise UserError(_(
                "Impossible de supprimer un créneau utilisé dans une session validée."))
        return super().unlink()

    def _log_schedule_change(self, old_start, old_end):
        """Note le changement d'horaire sur le chatter des examens concernés."""
        self.ensure_one()
        exams = self.env['exam.exam'].search([('slot_id', '=', self.id)])
        if not exams:
            return
        message = _("Horaire du créneau modifié : %s → %s.",
                    self._format_period(old_start, old_end),
                    self._format_period(self.date_start, self.date_end))
        for exam in exams:
            exam.message_post(body=message)
            invigilators = exam._get_invigilators()
            if invigilators:
                exam.notify_invigilator_ids = [
                    Command.link(invigilator.id) for invigilator in invigilators]

    def _format_period(self, start, end):
        self.ensure_one()
        if not (start and end):
            return _("(vide)")
        return "%s - %s" % (
            fields.Datetime.context_timestamp(self, start).strftime('%d/%m/%Y %H:%M'),
            fields.Datetime.context_timestamp(self, end).strftime('%d/%m/%Y %H:%M'),
        )
