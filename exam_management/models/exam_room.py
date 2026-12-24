from odoo import fields, models


class ExamRoom(models.Model):
    _name = 'exam.room'
    _description = "Salle d'examen"

    name = fields.Char(string="Nom", required=True)
    code = fields.Char(string="Code", required=True)
    capacity = fields.Integer(string="Capacité", required=True)
    room_type = fields.Selection(
        selection=[
            ('classic', "Salle classique"),
            ('amphitheater', "Amphithéâtre"),
            ('computer_lab', "Laboratoire informatique"),
            ('other', "Autre"),
        ],
        string="Type",
        required=True,
        default='classic',
    )
    state = fields.Selection(
        selection=[
            ('available', "Disponible"),
            ('unavailable', "Indisponible"),
        ],
        string="État",
        required=True,
        default='available',
    )
    active = fields.Boolean(string="Actif", default=True)
    unavailability_ids = fields.One2many(
        comodel_name='exam.room.unavailability',
        inverse_name='room_id',
        string="Indisponibilités",
    )
    room_line_ids = fields.One2many(
        comodel_name='exam.exam.room',
        inverse_name='room_id',
        string="Examens",
    )

    _code_uniq = models.Constraint(
        'UNIQUE (code)',
        "Le code de la salle doit être unique.",
    )
    _capacity_positive = models.Constraint(
        'CHECK (capacity > 0)',
        "La capacité de la salle doit être supérieure à 0.",
    )
