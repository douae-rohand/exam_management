from datetime import timedelta

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class ExamExam(models.Model):
    _name = 'exam.exam'
    _inherit = ['mail.thread']
    _description = "Examen"

    _PLANNING_FIELDS = {'slot_id', 'duration', 'group_ids', 'session_id'}

    name = fields.Char(string="Intitulé", required=True)
    code = fields.Char(string="Code", required=True)
    session_id = fields.Many2one(
        comodel_name='exam.session',
        string="Session",
        required=True,
        tracking=True,
    )
    session_state = fields.Selection(
        related='session_id.state',
        string="État de la session",
    )
    slot_id = fields.Many2one(
        comodel_name='exam.slot',
        string="Créneau",
        tracking=True,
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
        tracking=True,
    )
    student_count = fields.Integer(
        string="Effectif",
        compute='_compute_student_count',
        store=True,
    )
    duration = fields.Float(string="Durée", tracking=True)
    date_start = fields.Datetime(
        string="Début",
        compute='_compute_dates',
        store=True,
    )
    date_end = fields.Datetime(
        string="Fin",
        compute='_compute_dates',
        store=True,
    )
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
    room_line_ids = fields.One2many(
        comodel_name='exam.exam.room',
        inverse_name='exam_id',
        string="Salles et surveillants",
    )
    room_names = fields.Char(
        string="Salles",
        compute='_compute_room_names',
    )
    required_room_type = fields.Selection(
        selection=[
            ('classic', "Salle classique"),
            ('amphitheater', "Amphithéâtre"),
            ('computer_lab', "Laboratoire informatique"),
            ('other', "Autre"),
        ],
        string="Type de salle requis",
    )
    is_auto_proposed = fields.Boolean(string="Proposé automatiquement")
    notify_invigilator_ids = fields.Many2many(
        comodel_name='exam.invigilator',
        relation='exam_exam_notify_invigilator_rel',
        column1='exam_id',
        column2='invigilator_id',
        string="Surveillants à notifier",
    )
    anomalies = fields.Text(
        string="Anomalies",
        compute='_compute_anomalies',
        store=True,
    )
    # Champs d'affichage et de filtrage pour le planning (étape 7B).
    # planning_date n'est PAS stocké : c'est la date locale, qui dépend du
    # fuseau horaire de l'utilisateur et ne doit donc pas être figée en base.
    planning_date = fields.Date(
        string="Date",
        compute='_compute_planning_date',
    )
    room_ids = fields.Many2many(
        comodel_name='exam.room',
        string="Salles (filtre)",
        compute='_compute_room_ids',
        search='_search_room_ids',
    )
    invigilator_ids = fields.Many2many(
        comodel_name='exam.invigilator',
        string="Surveillants",
        compute='_compute_invigilator_ids',
        search='_search_invigilator_ids',
    )

    _duration_positive = models.Constraint(
        'CHECK (duration > 0)',
        "La durée de l'examen doit être supérieure à 0.",
    )

    @api.depends('slot_id', 'slot_id.date_start', 'duration')
    def _compute_dates(self):
        for exam in self:
            if exam.slot_id and exam.duration:
                exam.date_start = exam.slot_id.date_start
                exam.date_end = exam.slot_id.date_start + timedelta(hours=exam.duration)
            else:
                exam.date_start = False
                exam.date_end = False

    @api.depends('room_line_ids.room_id')
    def _compute_room_names(self):
        for exam in self:
            exam.room_names = ", ".join(exam.room_line_ids.mapped('room_id.name'))

    @api.depends('date_start')
    def _compute_planning_date(self):
        for exam in self:
            exam.planning_date = (
                fields.Datetime.context_timestamp(exam, exam.date_start).date()
                if exam.date_start else False
            )

    @api.depends('room_line_ids.room_id')
    def _compute_room_ids(self):
        for exam in self:
            exam.room_ids = exam.room_line_ids.mapped('room_id')

    @api.depends('room_line_ids.invigilator_ids')
    def _compute_invigilator_ids(self):
        for exam in self:
            exam.invigilator_ids = exam._get_invigilators()

    def _search_room_ids(self, operator, value):
        return [('room_line_ids.room_id', operator, value)]

    def _search_invigilator_ids(self, operator, value):
        return [('room_line_ids.invigilator_ids', operator, value)]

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

    @api.constrains('slot_id', 'date_end')
    def _check_duration_fits_slot(self):
        for exam in self:
            if exam.slot_id and exam.date_end and exam.date_end > exam.slot_id.date_end:
                raise ValidationError(_("La durée de l'examen dépasse la fin du créneau."))

    # ------------------------------------------------------------------
    # Verrou et traçabilité du planning
    # ------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            session_id = vals.get('session_id')
            if session_id and self.env['exam.session'].browse(session_id).state == 'validated':
                raise UserError(_(
                    "Impossible d'ajouter un examen à une session validée. "
                    "Remettez d'abord la session en brouillon."))
        return super().create(vals_list)

    def unlink(self):
        if self.filtered(lambda exam: exam.session_id.state == 'validated'):
            raise UserError(_(
                "Impossible de supprimer un examen d'une session validée. "
                "Remettez d'abord la session en brouillon."))
        return super().unlink()

    def write(self, vals):
        planning_change = bool(set(vals) & self._PLANNING_FIELDS)
        room_change = 'room_line_ids' in vals
        if planning_change \
                and not self.env.user.has_group('exam_management.group_exam_manager') \
                and self.filtered(lambda exam: exam.session_id.state == 'validated'):
            raise AccessError(_(
                "La session est validée : seul le responsable des examens peut modifier le planning."))
        # Le drapeau « exam_planning_write » neutralise les contrôles de niveau
        # ligne (exam.exam.room) pendant l'écriture : ils verraient un état
        # intermédiaire. Le contrôle, sur l'état final, est fait ici, après coup.
        result = super(ExamExam, self.with_context(exam_planning_write=True)).write(vals)
        if planning_change:
            self._remember_invigilators()
        if planning_change or room_change:
            self._check_validated_planning_complete()
        return result

    def _remember_invigilators(self):
        """Mémorise les surveillants concernés par un changement (pour l'étape 8)."""
        for exam in self:
            invigilators = exam._get_invigilators()
            if invigilators:
                exam.notify_invigilator_ids = [
                    Command.link(invigilator.id) for invigilator in invigilators]

    def _is_planning_incomplete(self):
        """Vrai si l'état final de l'examen n'est plus un planning complet."""
        self.ensure_one()
        if not self.slot_id or not self.room_line_ids:
            return True
        placed = sum(self.room_line_ids.mapped('student_count'))
        if placed < self.student_count:
            return True
        min_invigilators = self.session_id.min_invigilators or 0
        if min_invigilators and self.room_line_ids.filtered(
                lambda line: len(line.invigilator_ids) < min_invigilators):
            return True
        return False

    def _check_validated_planning_complete(self):
        """Refuse de rendre incomplet un examen appartenant à une session validée.

        Contrôle sur l'état final : remplacer une salle, un surveillant ou un
        créneau reste autorisé ; seule la suppression d'une planification est bloquée.
        Les indisponibilités (salle/surveillant) ne passent pas par ce contrôle et
        restent donc toujours saisissables.
        """
        for exam in self:
            if exam.session_id.state == 'validated' and exam._is_planning_incomplete():
                raise UserError(_(
                    "Planning validé incomplet. Remettez la session en brouillon "
                    "pour retirer une planification."))

    # ------------------------------------------------------------------
    # Outils réutilisables (également utilisés par l'affectation automatique)
    # ------------------------------------------------------------------

    @api.model
    def _periods_overlap(self, start_a, end_a, start_b, end_b):
        """Deux périodes se chevauchent si début_A < fin_B et début_B < fin_A."""
        if not (start_a and end_a and start_b and end_b):
            return False
        return start_a < end_b and start_b < end_a

    def _get_exam_interval(self):
        """Retourne la période (date_start, date_end) de l'examen."""
        self.ensure_one()
        return self.date_start, self.date_end

    def _get_local_day(self, timestamp):
        """Retourne le jour (date) de timestamp dans le fuseau horaire de l'utilisateur."""
        self.ensure_one()
        return fields.Datetime.context_timestamp(self, timestamp).date()

    def _get_invigilators(self):
        """Retourne tous les surveillants affectés à l'examen (toutes salles)."""
        self.ensure_one()
        return self.room_line_ids.mapped('invigilator_ids')

    # ------------------------------------------------------------------
    # Libellés pour le calendrier et les rapports (étape 7B)
    # ------------------------------------------------------------------

    def _planning_date_label(self):
        """Date locale (fuseau utilisateur), format jj/mm/aaaa."""
        self.ensure_one()
        if not self.date_start:
            return ""
        return fields.Datetime.context_timestamp(self, self.date_start).strftime('%d/%m/%Y')

    def _planning_time_label(self):
        """Plage horaire locale (fuseau utilisateur), format HH:MM - HH:MM."""
        self.ensure_one()
        if not self.date_start or not self.date_end:
            return ""
        start = fields.Datetime.context_timestamp(self, self.date_start)
        end = fields.Datetime.context_timestamp(self, self.date_end)
        return "%s - %s" % (start.strftime('%H:%M'), end.strftime('%H:%M'))

    def _groups_label(self):
        self.ensure_one()
        return ", ".join(self.group_ids.mapped('name'))

    def _invigilators_label(self):
        self.ensure_one()
        return ", ".join(self._get_invigilators().mapped('display_name'))

    @api.model
    def _rest_gap_between(self, start_a, end_a, start_b, end_b):
        """Minutes séparant deux périodes ; 0 si chevauchement, None si l'une est incomplète.

        Version générique réutilisée par _rest_gap et par l'affectation assistée.
        """
        if not (start_a and end_a and start_b and end_b):
            return None
        if start_b >= end_a:
            delta = start_b - end_a
        elif start_a >= end_b:
            delta = start_a - end_b
        else:
            return 0
        return delta.total_seconds() / 60.0

    def _rest_gap(self, other_start, other_end):
        """Minutes séparant cet examen d'un autre ; 0 si chevauchement, None si non planifié."""
        self.ensure_one()
        return self._rest_gap_between(self.date_start, self.date_end, other_start, other_end)

    def _find_room_conflicts(self):
        """Lignes de salle (d'autres examens) qui occupent la même salle sur un créneau chevauchant."""
        self.ensure_one()
        conflicts = self.env['exam.exam.room']
        for line in self.room_line_ids:
            conflicts |= self.env['exam.exam.room'].search([
                ('room_id', '=', line.room_id.id),
                ('exam_id', '!=', self.id),
                ('exam_id.date_start', '<', self.date_end),
                ('exam_id.date_end', '>', self.date_start),
            ])
        return conflicts

    def _find_invigilator_conflicts(self, invigilator):
        """Lignes de salle (d'autres examens) qui occupent ce surveillant sur un créneau chevauchant."""
        self.ensure_one()
        return self.env['exam.exam.room'].search([
            ('invigilator_ids', 'in', invigilator.ids),
            ('exam_id', '!=', self.id),
            ('exam_id.date_start', '<', self.date_end),
            ('exam_id.date_end', '>', self.date_start),
        ])

    def _find_group_conflicts(self):
        """Autres examens partageant un groupe avec celui-ci sur un créneau chevauchant."""
        self.ensure_one()
        return self.env['exam.exam'].search([
            ('id', '!=', self.id),
            ('group_ids', 'in', self.group_ids.ids),
            ('date_start', '<', self.date_end),
            ('date_end', '>', self.date_start),
        ])

    # ------------------------------------------------------------------
    # Avertissements (non bloquants)
    # ------------------------------------------------------------------

    @api.depends(
        'slot_id', 'date_start', 'date_end', 'student_count',
        'room_line_ids', 'room_line_ids.student_count',
        'room_line_ids.room_id', 'room_line_ids.room_id.state',
        'room_line_ids.room_id.unavailability_ids',
        'room_line_ids.room_id.unavailability_ids.date_start',
        'room_line_ids.room_id.unavailability_ids.date_end',
        'room_line_ids.invigilator_ids', 'room_line_ids.invigilator_ids.active',
        'room_line_ids.invigilator_ids.unavailability_ids',
        'room_line_ids.invigilator_ids.unavailability_ids.date_start',
        'room_line_ids.invigilator_ids.unavailability_ids.date_end',
        'session_id.min_invigilators',
    )
    def _compute_anomalies(self):
        for exam in self:
            messages = []
            if not exam.slot_id:
                messages.append(_("Créneau manquant : aucun créneau n'est défini pour cet examen."))
            placed = sum(exam.room_line_ids.mapped('student_count'))
            if placed < exam.student_count:
                messages.append(_("%s étudiant(s) non placé(s) dans une salle.",
                                  exam.student_count - placed))
            min_invigilators = exam.session_id.min_invigilators or 0
            for line in exam.room_line_ids:
                room = line.room_id
                if room.state == 'unavailable':
                    messages.append(_("La salle « %s » est indisponible.", room.name))
                elif room.unavailability_ids.filtered(lambda u: exam._periods_overlap(
                        u.date_start, u.date_end, exam.date_start, exam.date_end)):
                    messages.append(_(
                        "La salle « %s » est en période d'indisponibilité sur ce créneau.", room.name))
                if min_invigilators and len(line.invigilator_ids) < min_invigilators:
                    messages.append(_(
                        "La salle « %s » n'a pas assez de surveillants (%s/%s).",
                        room.name, len(line.invigilator_ids), min_invigilators,
                    ))
            for invigilator in exam._get_invigilators():
                if not invigilator.active:
                    messages.append(_("Le surveillant « %s » est archivé.", invigilator.display_name))
                elif invigilator.unavailability_ids.filtered(lambda u: exam._periods_overlap(
                        u.date_start, u.date_end, exam.date_start, exam.date_end)):
                    messages.append(_(
                        "Le surveillant « %s » est en période d'indisponibilité sur ce créneau.",
                        invigilator.display_name,
                    ))
            exam.anomalies = "\n".join(messages)

    # ------------------------------------------------------------------
    # Contrôles bloquants (déclenchés à la modification de l'examen)
    # ------------------------------------------------------------------

    @api.constrains('slot_id', 'duration', 'group_ids', 'program_id', 'level_id')
    def _check_conflicts(self):
        for exam in self:
            exam._check_room_conflicts()
            exam._check_invigilator_conflicts()
            exam._check_group_conflicts()
            exam._check_room_capacity()
            exam._check_total_student_count()
            exam._check_rooms_available()
            exam._check_invigilators_available()
            exam._check_invigilators_max_per_day()
            exam._check_invigilators_max_per_session()
            exam._check_invigilators_rest_time()
            exam._check_invigilators_count()

    def _check_room_conflicts(self):
        self.ensure_one()
        conflicts = self._find_room_conflicts()
        if conflicts:
            raise ValidationError(_(
                "Conflit de salle : %s est déjà occupée par l'examen « %s » sur ce créneau.",
                ", ".join(conflicts.mapped('room_id.name')),
                ", ".join(conflicts.mapped('exam_id.name')),
            ))

    def _check_invigilator_conflicts(self):
        self.ensure_one()
        for line in self.room_line_ids:
            for invigilator in line.invigilator_ids:
                same_exam = self.room_line_ids.filtered(
                    lambda l: l.id != line.id and invigilator in l.invigilator_ids)
                if same_exam:
                    raise ValidationError(_(
                        "Le surveillant « %s » est affecté à deux salles du même examen (%s).",
                        invigilator.display_name,
                        ", ".join(same_exam.mapped('room_id.name')),
                    ))
                conflicts = self._find_invigilator_conflicts(invigilator)
                if conflicts:
                    raise ValidationError(_(
                        "Le surveillant « %s » surveille déjà l'examen « %s » sur ce créneau.",
                        invigilator.display_name,
                        ", ".join(conflicts.mapped('exam_id.name')),
                    ))

    def _check_group_conflicts(self):
        self.ensure_one()
        conflicts = self._find_group_conflicts()
        if conflicts:
            raise ValidationError(_(
                "Conflit de groupe : l'examen « %s » se déroule sur le même créneau que « %s ».",
                self.name, ", ".join(conflicts.mapped('name')),
            ))

    def _check_room_capacity(self):
        self.ensure_one()
        for line in self.room_line_ids:
            if line.student_count and line.student_count > line.room_id.capacity:
                raise ValidationError(_(
                    "La salle « %s » (capacité %s) ne peut pas accueillir %s étudiants.",
                    line.room_id.name, line.room_id.capacity, line.student_count,
                ))

    def _check_total_student_count(self):
        self.ensure_one()
        total = sum(self.room_line_ids.mapped('student_count'))
        if total > self.student_count:
            raise ValidationError(_(
                "Le total des étudiants affectés (%s) dépasse l'effectif de l'examen « %s » (%s).",
                total, self.name, self.student_count,
            ))

    def _check_rooms_available(self):
        self.ensure_one()
        for line in self.room_line_ids:
            room = line.room_id
            if room.state == 'unavailable':
                raise ValidationError(_("La salle « %s » est indisponible.", room.name))
            blocked = room.unavailability_ids.filtered(lambda u: self._periods_overlap(
                u.date_start, u.date_end, self.date_start, self.date_end))
            if blocked:
                raise ValidationError(_(
                    "La salle « %s » est en période d'indisponibilité sur ce créneau.", room.name,
                ))

    def _check_invigilators_available(self):
        self.ensure_one()
        for invigilator in self._get_invigilators():
            if not invigilator.active:
                raise ValidationError(_("Le surveillant « %s » est archivé.", invigilator.display_name))
            blocked = invigilator.unavailability_ids.filtered(lambda u: self._periods_overlap(
                u.date_start, u.date_end, self.date_start, self.date_end))
            if blocked:
                raise ValidationError(_(
                    "Le surveillant « %s » est en période d'indisponibilité sur ce créneau.",
                    invigilator.display_name,
                ))

    def _get_invigilator_supervisions(self, invigilator, same_session=True):
        """Autres surveillances du surveillant (restreintes à la session si demandé)."""
        self.ensure_one()
        domain = [
            ('invigilator_ids', 'in', invigilator.ids),
            ('exam_id', '!=', self.id),
        ]
        if same_session:
            domain.append(('exam_id.session_id', '=', self.session_id.id))
        return self.env['exam.exam.room'].search(domain)

    def _check_invigilators_max_per_day(self):
        self.ensure_one()
        invigilators = self._get_invigilators()
        if not invigilators or not self.date_start:
            return
        day = self._get_local_day(self.date_start)
        for invigilator in invigilators:
            others = self._get_invigilator_supervisions(invigilator, same_session=False).filtered(
                lambda l: l.exam_id.date_start
                and self._get_local_day(l.exam_id.date_start) == day)
            if len(others) + 1 > invigilator.max_per_day:
                raise ValidationError(_(
                    "Le surveillant « %s » dépasse son maximum de %s surveillance(s) par jour.",
                    invigilator.display_name, invigilator.max_per_day,
                ))

    def _check_invigilators_max_per_session(self):
        self.ensure_one()
        for invigilator in self._get_invigilators():
            others = self._get_invigilator_supervisions(invigilator)
            if len(others) + 1 > invigilator.max_per_session:
                raise ValidationError(_(
                    "Le surveillant « %s » dépasse son maximum de %s surveillance(s) par session.",
                    invigilator.display_name, invigilator.max_per_session,
                ))

    def _check_invigilators_rest_time(self):
        self.ensure_one()
        rest = self.session_id.rest_minutes or 0
        if rest <= 0:
            return
        for invigilator in self._get_invigilators():
            for other in self._get_invigilator_supervisions(invigilator):
                gap = self._rest_gap(other.exam_id.date_start, other.exam_id.date_end)
                if gap is not None and 0 < gap < rest:
                    raise ValidationError(_(
                        "Repos insuffisant pour le surveillant « %s » : %s min entre deux "
                        "surveillances alors que %s min sont requis.",
                        invigilator.display_name, int(gap), rest,
                    ))

    def _check_invigilators_count(self):
        self.ensure_one()
        max_invigilators = self.session_id.max_invigilators or 0
        if max_invigilators <= 0:
            return
        for line in self.room_line_ids:
            if len(line.invigilator_ids) > max_invigilators:
                raise ValidationError(_(
                    "Trop de surveillants dans la salle « %s » : %s affecté(s), maximum %s.",
                    line.room_id.name, len(line.invigilator_ids), max_invigilators,
                ))

    # ------------------------------------------------------------------
    # Affectation assistée (utilisée par exam.session._propose_planning)
    # ------------------------------------------------------------------

    def _is_room_free(self, room, start, end):
        """Vrai si la salle est active, disponible et libre sur la période (start, end)."""
        self.ensure_one()
        if not room.active or room.state != 'available':
            return False
        blocked = room.unavailability_ids.filtered(
            lambda u: self._periods_overlap(u.date_start, u.date_end, start, end))
        if blocked:
            return False
        booked = self.env['exam.exam.room'].search_count([
            ('room_id', '=', room.id),
            ('exam_id.date_start', '<', end),
            ('exam_id.date_end', '>', start),
        ])
        return not booked

    def _is_invigilator_free(self, invigilator, start, end):
        """Vrai si le surveillant peut surveiller sur la période (start, end).

        Réutilise les outils de l'étape 5 : _get_invigilator_supervisions,
        _get_local_day et _rest_gap_between.
        """
        self.ensure_one()
        if not invigilator.active:
            return False
        blocked = invigilator.unavailability_ids.filtered(
            lambda u: self._periods_overlap(u.date_start, u.date_end, start, end))
        if blocked:
            return False
        supervisions = self._get_invigilator_supervisions(invigilator, same_session=False)
        if supervisions.filtered(lambda line: self._periods_overlap(
                line.exam_id.date_start, line.exam_id.date_end, start, end)):
            return False
        day = self._get_local_day(start)
        same_day = supervisions.filtered(
            lambda line: line.exam_id.date_start
            and self._get_local_day(line.exam_id.date_start) == day)
        if len(same_day) + 1 > invigilator.max_per_day:
            return False
        in_session = self._get_invigilator_supervisions(invigilator, same_session=True)
        if len(in_session) + 1 > invigilator.max_per_session:
            return False
        rest = self.session_id.rest_minutes or 0
        if rest > 0:
            for line in in_session:
                gap = self._rest_gap_between(
                    start, end, line.exam_id.date_start, line.exam_id.date_end)
                if gap is not None and 0 < gap < rest:
                    return False
        return True

    def _find_candidate_rooms(self, start, end):
        """Salles libres sur la période, du type requis le cas échéant, plus grandes d'abord."""
        self.ensure_one()
        domain = [('active', '=', True), ('state', '=', 'available')]
        if self.required_room_type:
            domain.append(('room_type', '=', self.required_room_type))
        rooms = self.env['exam.room'].search(domain)
        rooms = rooms.filtered(lambda room: self._is_room_free(room, start, end))
        return rooms.sorted(key=lambda room: room.capacity, reverse=True)

    def _pick_rooms(self, rooms, needed):
        """Choisit le moins de salles possible (les plus grandes d'abord) pour couvrir
        `needed` étudiants. Renvoie un recordset vide si la capacité totale est insuffisante.
        """
        self.ensure_one()
        chosen = self.env['exam.room']
        capacity = 0
        for room in rooms:
            chosen |= room
            capacity += room.capacity
            if capacity >= needed:
                return chosen
        return self.env['exam.room']

    def _find_candidate_invigilators(self, start, end):
        """Surveillants disponibles sur la période, du moins chargé au plus chargé."""
        self.ensure_one()
        invigilators = self.env['exam.invigilator'].search([('active', '=', True)])
        invigilators = invigilators.filtered(
            lambda invigilator: self._is_invigilator_free(invigilator, start, end))
        return invigilators.sorted(
            key=lambda invigilator: len(
                self._get_invigilator_supervisions(invigilator, same_session=True)))

    def _auto_place(self, slot):
        """Tente de placer complètement l'examen sur le créneau `slot`.

        Réutilise le contrôle global de l'étape 5 (_check_conflicts) à l'intérieur
        d'un savepoint : en cas d'échec, rien n'est conservé (placement tout ou rien).
        Renvoie (True, '') en cas de succès, sinon (False, raison précise).
        """
        self.ensure_one()
        if not self.student_count:
            return False, _("aucun étudiant à placer")
        start = slot.date_start
        end = slot.date_start + timedelta(hours=self.duration)
        rooms = self._pick_rooms(self._find_candidate_rooms(start, end), self.student_count)
        if not rooms:
            return False, _("capacité de salles insuffisante pour %s étudiant(s)",
                            self.student_count)
        per_room = self.session_id.min_invigilators or 0
        needed = len(rooms) * per_room
        invigilators = self._find_candidate_invigilators(start, end)[:needed]
        if len(invigilators) < needed:
            return False, _("surveillants disponibles insuffisants (%s sur %s)",
                            len(invigilators), needed)
        try:
            with self.env.cr.savepoint():
                self.write({'slot_id': slot.id})
                remaining = self.student_count
                for index, room in enumerate(rooms):
                    count = min(room.capacity, remaining)
                    remaining -= count
                    room_invigilators = invigilators[index * per_room:(index + 1) * per_room]
                    self.env['exam.exam.room'].create({
                        'exam_id': self.id,
                        'room_id': room.id,
                        'student_count': count,
                        'invigilator_ids': [fields.Command.set(room_invigilators.ids)],
                    })
                self._check_conflicts()
        except ValidationError as error:
            return False, str(error.args[0])
        self.write({'is_auto_proposed': True})
        return True, ''

    # ------------------------------------------------------------------
    # Accès surveillant (étape 8B)
    # ------------------------------------------------------------------

    def action_my_planning(self):
        """Ouvre le PDF « Mon planning » du surveillant lié à l'utilisateur courant.

        Utilisé par le bouton « Mon planning » de la vue « Mes surveillances ».
        Méthode d'instance (et non @api.model) : le client envoie toujours la
        liste des identifiants dans args[0] ; pour une méthode @api.model, Odoo
        ne retire pas args[0] et la liste serait alors passée comme argument
        supplémentaire (TypeError). Ici, sans sélection, `self` est simplement
        vide : la méthode ne s'appuie que sur self.env, jamais sur self.
        Le rapport restreint de lui-même un non-responsable à ses propres
        surveillances (report/planning_report.py) : la restriction ne dépend
        donc pas de ce bouton.
        """
        invigilator = self.env['exam.invigilator'].search(
            [('user_id', '=', self.env.user.id)], limit=1)
        if not invigilator:
            raise UserError(_(
                "Aucune fiche surveillant n'est liée à votre utilisateur : "
                "le planning ne peut pas être généré."))
        return self.env.ref('exam_management.action_report_my_planning').report_action(invigilator)
