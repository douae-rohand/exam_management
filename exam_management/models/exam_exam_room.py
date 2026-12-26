from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError


class ExamExamRoom(models.Model):
    _name = 'exam.exam.room'
    _description = "Affectation de salle"

    exam_id = fields.Many2one(
        comodel_name='exam.exam',
        string="Examen",
        required=True,
        ondelete='cascade',
    )
    room_id = fields.Many2one(
        comodel_name='exam.room',
        string="Salle",
        required=True,
    )
    student_count = fields.Integer(string="Étudiants affectés")
    invigilator_ids = fields.Many2many(
        comodel_name='exam.invigilator',
        relation='exam_exam_room_exam_invigilator_rel',
        column1='exam_exam_room_id',
        column2='exam_invigilator_id',
        string="Surveillants",
    )
    room_capacity = fields.Integer(related='room_id.capacity', string="Capacité")
    date_start = fields.Datetime(related='exam_id.date_start', string="Début")
    date_end = fields.Datetime(related='exam_id.date_end', string="Fin")
    session_id = fields.Many2one(
        related='exam_id.session_id',
        string="Session",
    )

    _exam_room_uniq = models.Constraint(
        'UNIQUE (exam_id, room_id)',
        "Une salle ne peut être affectée qu'une seule fois par examen.",
    )
    _student_count_positive = models.Constraint(
        'CHECK (student_count > 0)',
        "Le nombre d'étudiants affectés doit être supérieur à 0.",
    )

    @api.onchange('room_id')
    def _onchange_room_id(self):
        """Préremplit le nombre d'étudiants affectés : minimum entre la capacité
        de la salle et le nombre d'étudiants restant à placer dans l'examen."""
        for line in self:
            if not line.room_id or not line.exam_id:
                continue
            exam = line.exam_id
            placed_elsewhere = sum(exam.room_line_ids.mapped('student_count')) - (line.student_count or 0)
            remaining = exam.student_count - placed_elsewhere
            if remaining > 0:
                line.student_count = min(line.room_id.capacity, remaining)

    @api.constrains('room_id', 'student_count', 'invigilator_ids')
    def _check_exam_conflicts(self):
        for line in self:
            if line.exam_id:
                line.exam_id._check_conflicts()

    # ------------------------------------------------------------------
    # Verrou et traçabilité du planning
    # ------------------------------------------------------------------

    def _is_locked(self):
        """Vrai si la ligne appartient à une session validée et l'utilisateur n'est pas responsable."""
        if self.env.user.has_group('exam_management.group_exam_manager'):
            return False
        return bool(self.filtered(lambda line: line.exam_id.session_id.state == 'validated'))

    def _raise_locked(self):
        raise AccessError(_(
            "La session est validée : seul le responsable des examens peut modifier le planning."))

    def _remember_invigilators(self, invigilators):
        """Mémorise les surveillants concernés sur l'examen (pour l'étape 8)."""
        for line in self:
            exam = line.exam_id
            if invigilators:
                exam.notify_invigilator_ids = [
                    Command.link(invigilator.id) for invigilator in invigilators]

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group('exam_management.group_exam_manager'):
            exam_ids = {vals.get('exam_id') for vals in vals_list if vals.get('exam_id')}
            locked = self.env['exam.exam'].browse(list(exam_ids)).filtered(
                lambda exam: exam.session_id.state == 'validated')
            if locked:
                self._raise_locked()
        lines = super().create(vals_list)
        for line in lines:
            line.exam_id.message_post(body=_(
                "Salle ajoutée : « %s » (%s étudiant(s)), surveillants : %s.",
                line.room_id.name,
                line.student_count or 0,
                ", ".join(line.invigilator_ids.mapped('display_name')) or _("aucun"),
            ))
            line._remember_invigilators(line.invigilator_ids)
        if not self.env.context.get('exam_planning_write'):
            lines.exam_id._check_validated_planning_complete()
        return lines

    def write(self, vals):
        if self._is_locked():
            self._raise_locked()
        snapshots = {
            line.id: (line.room_id, line.student_count, line.invigilator_ids)
            for line in self
        }
        result = super().write(vals)
        for line in self:
            old_room, old_count, old_invigilators = snapshots[line.id]
            line._log_change(old_room, old_count, old_invigilators)
        if not self.env.context.get('exam_planning_write'):
            self.exam_id._check_validated_planning_complete()
        return result

    def unlink(self):
        if self._is_locked():
            self._raise_locked()
        exams = self.exam_id
        snapshots = [(line.exam_id, line.room_id.name, line.invigilator_ids) for line in self]
        result = super().unlink()
        for exam, room_name, invigilators in snapshots:
            exam.message_post(body=_("Salle retirée : « %s ».", room_name))
            if invigilators:
                exam.notify_invigilator_ids = [
                    Command.link(invigilator.id) for invigilator in invigilators]
        if not self.env.context.get('exam_planning_write'):
            exams._check_validated_planning_complete()
        return result

    def _log_change(self, old_room, old_count, old_invigilators):
        """Note dans le chatter de l'examen les changements de salle, effectif, surveillants."""
        self.ensure_one()
        exam = self.exam_id
        messages = []
        if self.room_id != old_room:
            messages.append(_("Salle : « %s » → « %s ».",
                              old_room.name or "-", self.room_id.name or "-"))
        if self.student_count != old_count:
            messages.append(_("Étudiants affectés : %s → %s.", old_count, self.student_count))
        added = self.invigilator_ids - old_invigilators
        removed = old_invigilators - self.invigilator_ids
        if added:
            messages.append(_("Surveillants ajoutés : %s.", ", ".join(added.mapped('display_name'))))
        if removed:
            messages.append(_("Surveillants retirés : %s.", ", ".join(removed.mapped('display_name'))))
        if not messages:
            return
        exam.message_post(body=" ".join(messages))
        exam.notify_invigilator_ids = [
            Command.link(invigilator.id)
            for invigilator in (self.invigilator_ids | old_invigilators)
        ]
