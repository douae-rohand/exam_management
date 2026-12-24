from odoo import fields, models


class ExamLevel(models.Model):
    _name = 'exam.level'
    _description = "Niveau"

    name = fields.Char(string="Niveau", required=True)
    sequence = fields.Integer(string="Ordre", default=10)

    _name_uniq = models.Constraint(
        'UNIQUE (name)',
        "Le nom du niveau doit être unique.",
    )
