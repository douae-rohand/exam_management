from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ExamExam(models.Model):
    _name = 'exam.exam'
    _description = "Examen"

    name = fields.Char(string="Intitulé", required=True)
    code = fields.Char(string="Code", required=True)
    session_id = fields.Many2one(
        comodel_name='exam.session',
        string="Session",
        required=True,
    )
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
    semester = fields.Selection(
        selection=[
            ('s1', "S1"),
            ('s2', "S2"),
            ('s3', "S3"),
            ('s4', "S4"),
            ('s5', "S5"),
            ('s6', "S6"),
            ('s7', "S7"),
            ('s8', "S8"),
            ('s9', "S9"),
            ('s10', "S10"),
        ],
        string="Semestre",
        required=True,
    )
    group_ids = fields.Many2many(
        comodel_name='exam.student.group',
        string="Groupes",
    )
    student_count = fields.Integer(
        string="Effectif",
        compute='_compute_student_count',
        store=True,
    )
    duration = fields.Float(string="Durée")
    responsible_id = fields.Many2one(
        comodel_name='exam.invigilator',
        string="Responsable",
    )
    exam_type = fields.Selection(
        selection=[
            ('normal', "Examen normal"),
            ('resit', "Rattrapage"),
            ('control', "Contrôle"),
        ],
        string="Type",
        required=True,
        default='normal',
    )
    instructions = fields.Text(string="Consignes particulières")

    _duration_positive = models.Constraint(
        'CHECK (duration > 0)',
        "La durée de l'examen doit être supérieure à 0.",
    )

    @api.depends('group_ids', 'group_ids.student_count')
    def _compute_student_count(self):
        for exam in self:
            exam.student_count = sum(exam.group_ids.mapped('student_count'))

    @api.constrains('group_ids')
    def _check_group_ids(self):
        for exam in self:
            if not exam.group_ids:
                raise ValidationError(_("Au moins un groupe doit être renseigné."))

    @api.constrains('group_ids', 'program_id', 'level_id')
    def _check_group_program_level(self):
        for exam in self:
            for group in exam.group_ids:
                if group.program_id != exam.program_id or group.level_id != exam.level_id:
                    raise ValidationError(_(
                        "Le groupe « %s » n'appartient pas à la même filière et au même niveau que l'examen.",
                        group.display_name,
                    ))
