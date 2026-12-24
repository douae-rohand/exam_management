from odoo import fields, models


class ExamProgram(models.Model):
    _name = 'exam.program'
    _description = "Filière"

    name = fields.Char(string="Filière", required=True)
    code = fields.Char(string="Code", required=True)

    _code_uniq = models.Constraint(
        'UNIQUE (code)',
        "Le code de la filière doit être unique.",
    )
