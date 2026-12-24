from odoo import fields, models


class ExamStudentGroup(models.Model):
    _name = 'exam.student.group'
    _description = "Groupe d'étudiants"

    name = fields.Char(string="Groupe", required=True)
    program_id = fields.Many2one(
        comodel_name='exam.program',
        string="Filière",
        required=True,
    )
    level_id = fields.Many2one(
        comodel_name='exam.level',
        string="Niveau",
        required=True,
    )
    student_count = fields.Integer(string="Effectif")
    active = fields.Boolean(string="Actif", default=True)

    _name_uniq = models.Constraint(
        'UNIQUE (name)',
        "Le nom du groupe doit être unique.",
    )
    _student_count_positive = models.Constraint(
        'CHECK (student_count > 0)',
        "L'effectif du groupe doit être supérieur à 0.",
    )
