from odoo import api, fields, models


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
