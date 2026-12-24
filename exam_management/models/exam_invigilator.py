from odoo import api, fields, models


class ExamInvigilator(models.Model):
    _name = 'exam.invigilator'
    _description = "Surveillant"

    last_name = fields.Char(string="Nom", required=True)
    first_name = fields.Char(string="Prénom", required=True)
    registration_number = fields.Char(string="Matricule", required=True)
    email = fields.Char(string="E-mail professionnel", required=True)
    department = fields.Char(string="Département / service")
    invigilator_type = fields.Selection(
        selection=[
            ('permanent', "Enseignant permanent"),
            ('temporary', "Vacataire"),
            ('administrative', "Personnel administratif"),
            ('other', "Autre"),
        ],
        string="Type",
        required=True,
        default='permanent',
    )
    max_per_day = fields.Integer(string="Maximum par jour", default=2)
    max_per_session = fields.Integer(string="Maximum par session", default=10)
    user_id = fields.Many2one(
        comodel_name='res.users',
        string="Utilisateur Odoo",
    )
    active = fields.Boolean(string="Actif", default=True)
    unavailability_ids = fields.One2many(
        comodel_name='exam.invigilator.unavailability',
        inverse_name='invigilator_id',
        string="Indisponibilités",
    )
    supervision_ids = fields.Many2many(
        comodel_name='exam.exam.room',
        relation='exam_exam_room_exam_invigilator_rel',
        column1='exam_invigilator_id',
        column2='exam_exam_room_id',
        string="Surveillances",
        readonly=True,
    )

    _registration_number_uniq = models.Constraint(
        'UNIQUE (registration_number)',
        "Le matricule du surveillant doit être unique.",
    )
    _max_per_day_positive = models.Constraint(
        'CHECK (max_per_day > 0)',
        "Le maximum par jour doit être supérieur à 0.",
    )
    _max_per_session_positive = models.Constraint(
        'CHECK (max_per_session > 0)',
        "Le maximum par session doit être supérieur à 0.",
    )

    @api.depends('last_name', 'first_name')
    def _compute_display_name(self):
        for invigilator in self:
            invigilator.display_name = f"{invigilator.last_name} {invigilator.first_name}".strip()
