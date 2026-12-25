from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class ExamSession(models.Model):
    _name = 'exam.session'
    _inherit = ['mail.thread']
    _description = "Session d'examens"

    name = fields.Char(string="Session", required=True)
    state = fields.Selection(
        selection=[
            ('draft', "Brouillon"),
            ('validated', "Validé"),
        ],
        string="État",
        default='draft',
        tracking=True,
        copy=False,
    )
    date_start = fields.Date(string="Date de début", required=True)
    date_end = fields.Date(string="Date de fin", required=True)
    exam_ids = fields.One2many(
        comodel_name='exam.exam',
        inverse_name='session_id',
        string="Examens",
    )
    slot_ids = fields.One2many(
        comodel_name='exam.slot',
        inverse_name='session_id',
        string="Créneaux",
    )
    min_invigilators = fields.Integer(
        string="Surveillants minimum par salle",
        default=1,
    )
    max_invigilators = fields.Integer(
        string="Surveillants maximum par salle",
        default=2,
    )
    rest_minutes = fields.Integer(
        string="Repos minimum entre surveillances (minutes)",
        default=0,
    )
    proposal_report = fields.Text(
        string="Rapport du dernier calcul",
        readonly=True,
    )

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for session in self:
            if session.date_start and session.date_end \
                    and session.date_end < session.date_start:
                raise ValidationError(_("La date de fin doit être égale ou postérieure à la date de début."))

    # ------------------------------------------------------------------
    # Validation du planning
    # ------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('state') == 'validated':
                raise AccessError(_("Une session ne peut pas être créée déjà validée."))
        return super().create(vals_list)

    def write(self, vals):
        # Le seul chemin autorisé vers « Validé » est action_validate().
        if 'state' in vals:
            if not self.env.user.has_group('exam_management.group_exam_manager'):
                raise AccessError(_(
                    "Seul le responsable des examens peut valider ou remettre en brouillon une session."))
            if not self.env.context.get('exam_validating'):
                raise UserError(_(
                    "Utilisez les boutons « Valider » ou « Remettre en brouillon » pour changer l'état."))
        # Une session validée n'est modifiable que par le responsable.
        if not self.env.user.has_group('exam_management.group_exam_manager') \
                and self.filtered(lambda session: session.state == 'validated'):
            raise AccessError(_(
                "La session est validée : seul le responsable des examens peut la modifier."))
        result = super().write(vals)
        # Augmenter le minimum de surveillants peut rendre un examen validé incomplet.
        if 'min_invigilators' in vals:
            self.exam_ids._check_validated_planning_complete()
        return result

    def unlink(self):
        if self.filtered(lambda session: session.state == 'validated'):
            raise UserError(_(
                "Impossible de supprimer une session validée. Remettez-la d'abord en brouillon."))
        return super().unlink()

    def action_validate(self):
        """Bouton « Valider » : relance tous les contrôles et liste les problèmes."""
        self.ensure_one()
        if not self.env.user.has_group('exam_management.group_exam_manager'):
            raise AccessError(_("Seul le responsable des examens peut valider une session."))
        problems = self._collect_validation_problems()
        if problems:
            raise UserError(_("La session ne peut pas être validée :\n\n%s", "\n".join(problems)))
        self.with_context(exam_validating=True).write({'state': 'validated'})
        return True

    def action_draft(self):
        """Bouton « Remettre en brouillon »."""
        self.ensure_one()
        if not self.env.user.has_group('exam_management.group_exam_manager'):
            raise AccessError(_("Seul le responsable des examens peut remettre une session en brouillon."))
        self.with_context(exam_validating=True).write({'state': 'draft'})
        return True

    def _collect_validation_problems(self):
        """Rassemble tous les problèmes qui bloquent la validation de la session.

        Le champ « anomalies » regroupe déjà le créneau manquant, les étudiants
        non placés, les salles sans assez de surveillants et les indisponibilités ;
        on y ajoute les conflits bloquants de l'étape 5 (_check_conflicts).
        """
        self.ensure_one()
        problems = []
        if not self.exam_ids:
            return [_("La session ne contient aucun examen.")]
        for exam in self.exam_ids:
            label = "[%s] %s" % (exam.code, exam.name)
            for message in (exam.anomalies or "").splitlines():
                if message:
                    problems.append(_("%s : %s", label, message))
            try:
                exam._check_conflicts()
            except ValidationError as error:
                problems.append(_("%s : %s", label, error.args[0]))
        return problems

    # ------------------------------------------------------------------
    # Affectation assistée
    # ------------------------------------------------------------------

    def action_propose_planning(self):
        """Bouton « Proposer un planning » : place les examens non planifiés."""
        self.ensure_one()
        report, has_failure = self._propose_planning()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Affectation assistée"),
                'message': report.splitlines()[0] if report else '',
                'type': 'warning' if has_failure else 'success',
                'sticky': True,
            },
        }

    def action_cancel_proposal(self):
        """Bouton « Annuler la proposition » : retire ce qui a été proposé automatiquement."""
        self.ensure_one()
        count = self._cancel_proposal()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("Proposition annulée"),
                'message': _("%s affectation(s) automatique(s) retirée(s).", count),
                'type': 'info',
                'sticky': False,
            },
        }

    def _propose_planning(self):
        """Place automatiquement les examens sans créneau ni salle.

        Renvoie (rapport, a_des_echecs) et enregistre le rapport complet
        dans le champ proposal_report.
        """
        self.ensure_one()
        if self.state == 'validated':
            raise UserError(_("Session validée : remettez-la en brouillon pour lancer une proposition."))
        exams = self.exam_ids.filtered(
            lambda exam: not exam.slot_id and not exam.room_line_ids
        ).sorted(key=lambda exam: exam.student_count, reverse=True)
        results = []
        for exam in exams:
            placed, reason = self._place_exam(exam)
            results.append((exam, placed, reason))
        report = self._format_report(results)
        self.proposal_report = report
        has_failure = any(not placed for _exam, placed, _reason in results)
        return report, has_failure

    def _place_exam(self, exam):
        """Tente de placer un examen sur l'un des créneaux de la session.

        Renvoie (True, '') si placé, sinon (False, raison précise).
        """
        self.ensure_one()
        if not exam.duration:
            return False, _("durée non renseignée")
        slots = self.slot_ids.sorted(key=lambda slot: slot.date_start)
        if not slots:
            return False, _("aucun créneau défini dans la session")
        reason = _("aucun créneau assez long pour une durée de %s", exam.duration)
        for slot in slots:
            if slot.date_start + timedelta(hours=exam.duration) > slot.date_end:
                continue
            success, message = exam._auto_place(slot)
            if success:
                return True, ''
            reason = message
        return False, reason

    def _cancel_proposal(self):
        """Retire uniquement les affectations proposées automatiquement."""
        self.ensure_one()
        if self.state == 'validated':
            raise UserError(_("Session validée : remettez-la en brouillon pour annuler la proposition."))
        exams = self.exam_ids.filtered(lambda exam: exam.is_auto_proposed)
        for exam in exams:
            exam.room_line_ids.unlink()
            exam.write({'slot_id': False, 'is_auto_proposed': False})
        return len(exams)

    def _format_report(self, results):
        """Construit le rapport texte : examens placés et non placés avec leur raison."""
        self.ensure_one()
        placed = [exam for exam, ok, _reason in results if ok]
        failed = [(exam, reason) for exam, ok, reason in results if not ok]
        lines = [_("%s placé(s), %s non placé(s).", len(placed), len(failed))]
        if not results:
            lines.append(_("Aucun examen à placer : tous ont déjà un créneau et/ou des salles."))
            return "\n".join(lines)
        if placed:
            lines.append("")
            lines.append(_("PLACÉS"))
            for exam in placed:
                rooms = ", ".join(
                    "%s (%s)" % (line.room_id.name, line.student_count)
                    for line in exam.room_line_ids)
                lines.append("- [%s] %s : %s -> %s" % (
                    exam.code, exam.name, exam.slot_id.name, rooms))
        if failed:
            lines.append("")
            lines.append(_("NON PLACÉS"))
            for exam, reason in failed:
                lines.append("- [%s] %s : %s" % (exam.code, exam.name, reason))
        return "\n".join(lines)
