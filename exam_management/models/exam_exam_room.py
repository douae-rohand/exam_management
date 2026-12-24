from odoo import fields, models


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
