"""Rapports QWeb de planning (étape 7B).

Chaque rapport possède son propre modèle « report.<report_name> » afin que les
contrôles côté serveur (refus d'une session non validée, restriction d'un
surveillant à ses propres surveillances) et la construction des lignes soient
appliqués dans le rapport lui-même, et pas seulement dans les boutons.
"""

from odoo import _, api, models
from odoo.exceptions import UserError


def _sorted_supervisions(env, invigilator, session=None, validated_only=False):
    """Lignes de surveillance d'un surveillant, triées par date puis heure."""
    domain = [
        ('invigilator_ids', 'in', invigilator.id),
        ('exam_id.date_start', '!=', False),
    ]
    if session is not None:
        domain.append(('exam_id.session_id', '=', session.id))
    if validated_only:
        domain.append(('exam_id.session_id.state', '=', 'validated'))
    lines = env['exam.exam.room'].search(domain)
    return lines.sorted(key=lambda line: (
        line.exam_id.date_start,
        line.exam_id.date_end or line.exam_id.date_start,
        line.exam_id.code or '',
    ))


def _general_rows(session):
    """Une ligne par examen : Date, Horaire, Examen, Groupes, Salles, Surveillants."""
    rows = []
    exams = session.exam_ids.filtered(lambda exam: exam.date_start).sorted(
        key=lambda exam: (exam.date_start, exam.date_end or exam.date_start, exam.code or ''))
    for exam in exams:
        rows.append({
            'date': exam._planning_date_label(),
            'time': exam._planning_time_label(),
            'exam': "[%s] %s" % (exam.code, exam.name),
            'groups': exam._groups_label(),
            'rooms': exam.room_names or '',
            'invigilators': exam._invigilators_label(),
        })
    return rows


def _individual_rows(env, invigilator, session=None, validated_only=False):
    """Une ligne par surveillance : Date, Horaire, Examen, Salle, Consignes."""
    rows = []
    for line in _sorted_supervisions(env, invigilator, session=session, validated_only=validated_only):
        exam = line.exam_id
        rows.append({
            'date': exam._planning_date_label(),
            'time': exam._planning_time_label(),
            'exam': "[%s] %s" % (exam.code, exam.name),
            'room': line.room_id.name or '',
            'instructions': exam.instructions or '',
        })
    return rows


def _check_sessions_validated(sessions):
    invalid = sessions.filtered(lambda session: session.state != 'validated')
    if invalid:
        raise UserError(_(
            "Impossible d'imprimer le planning : la session « %s » n'est pas validée.",
            ", ".join(invalid.mapped('name')),
        ))


class ReportPlanningGeneral(models.AbstractModel):
    _name = 'report.exam_management.report_planning_general'
    _description = "Rapport : planning général d'une session"

    @api.model
    def _get_report_values(self, docids, data=None):
        sessions = self.env['exam.session'].browse(docids)
        _check_sessions_validated(sessions)
        return {
            'doc_ids': docids,
            'doc_model': 'exam.session',
            'docs': sessions,
            'planning_rows': {session.id: _general_rows(session) for session in sessions},
        }


class ReportIndividualPlannings(models.AbstractModel):
    _name = 'report.exam_management.report_individual_plannings'
    _description = "Rapport : plannings individuels d'une session"

    @api.model
    def _get_report_values(self, docids, data=None):
        sessions = self.env['exam.session'].browse(docids)
        _check_sessions_validated(sessions)
        # Un non-responsable ne voit que ses propres surveillances (via user_id) ;
        # l'impression par le responsable reste inchangée (tous les surveillants).
        is_manager = self.env.user.has_group('exam_management.group_exam_manager')
        pages = {}
        for session in sessions:
            invigilators = session.exam_ids.room_line_ids.invigilator_ids.sorted(
                key=lambda invigilator: invigilator.display_name)
            if not is_manager:
                invigilators = invigilators.filtered(
                    lambda invigilator: invigilator.user_id == self.env.user)
            pages[session.id] = [
                {
                    'invigilator': invigilator,
                    'rows': _individual_rows(self.env, invigilator, session=session),
                }
                for invigilator in invigilators
            ]
        return {
            'doc_ids': docids,
            'doc_model': 'exam.session',
            'docs': sessions,
            'invigilator_pages': pages,
        }


class ReportMyPlanning(models.AbstractModel):
    _name = 'report.exam_management.report_my_planning'
    _description = "Rapport : mon planning d'un surveillant"

    @api.model
    def _get_report_values(self, docids, data=None):
        invigilators = self.env['exam.invigilator'].browse(docids)
        # Un non-responsable ne voit que ses propres surveillances (via user_id).
        if not self.env.user.has_group('exam_management.group_exam_manager'):
            invigilators = invigilators.filtered(
                lambda invigilator: invigilator.user_id == self.env.user)
        return {
            'doc_ids': docids,
            'doc_model': 'exam.invigilator',
            'docs': invigilators,
            'my_planning_rows': {
                invigilator.id: _individual_rows(self.env, invigilator, validated_only=True)
                for invigilator in invigilators
            },
        }


class ReportInvigilatorConvocation(models.AbstractModel):
    """Planning individuel d'un surveillant pour une session donnée (étape 8A).

    Utilisé comme pièce jointe PDF des convocations : la session est transmise
    via `data['session_id']` afin de ne générer que les surveillances de cette
    session.
    """

    _name = 'report.exam_management.report_invigilator_convocation'
    _description = "Rapport : planning individuel (convocation)"

    @api.model
    def _get_report_values(self, docids, data=None):
        data = data or {}
        invigilators = self.env['exam.invigilator'].browse(docids)
        # Un non-responsable ne voit que ses propres surveillances (via user_id) ;
        # le responsable conserve l'accès complet, ce qui permet à l'envoi des
        # convocations de générer la pièce jointe de chaque surveillant.
        if not self.env.user.has_group('exam_management.group_exam_manager'):
            invigilators = invigilators.filtered(
                lambda invigilator: invigilator.user_id == self.env.user)
        session_id = data.get('session_id')
        session = self.env['exam.session'].browse(session_id) if session_id \
            else self.env['exam.session']
        return {
            'doc_ids': docids,
            'doc_model': 'exam.invigilator',
            'docs': invigilators,
            'session': session,
            'planning_rows': {
                invigilator.id: _individual_rows(self.env, invigilator, session=session)
                for invigilator in invigilators
            },
        }
