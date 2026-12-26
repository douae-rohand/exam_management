from odoo import _, api, Command, fields, models
from odoo.exceptions import UserError


class ExamNotification(models.Model):
    """Suivi des convocations / mises à jour envoyées aux surveillants.

    Le statut n'est pas saisi : il est déduit en direct de l'état du mail.mail
    associé (en attente, envoyé, échec). Le message d'erreur provient du
    « failure_reason » d'Odoo, ce qui permet le bouton « Renvoyer ».
    """

    _name = 'exam.notification'
    _description = "Notification de surveillance"
    _order = 'date desc, id desc'

    session_id = fields.Many2one(
        comodel_name='exam.session',
        string="Session",
        required=True,
        ondelete='cascade',
        index=True,
    )
    invigilator_id = fields.Many2one(
        comodel_name='exam.invigilator',
        string="Surveillant",
        required=True,
        ondelete='cascade',
        index=True,
    )
    email = fields.Char(string="Adresse")
    notification_type = fields.Selection(
        selection=[
            ('convocation', "Convocation"),
            ('update', "Mise à jour"),
        ],
        string="Type",
        required=True,
        default='convocation',
    )
    date = fields.Datetime(
        string="Date",
        default=fields.Datetime.now,
        readonly=True,
    )
    state = fields.Selection(
        selection=[
            ('pending', "En attente"),
            ('sent', "Envoyé"),
            ('failed', "Échec"),
        ],
        string="Statut",
        compute='_compute_state',
        store=True,
        readonly=True,
    )
    error_message = fields.Text(
        string="Message d'erreur",
        compute='_compute_state',
        store=True,
        readonly=True,
    )
    sent_content = fields.Text(string="Contenu envoyé", readonly=True)
    mail_id = fields.Many2one(
        comodel_name='mail.mail',
        string="E-mail",
        readonly=True,
        ondelete='set null',
    )

    # ------------------------------------------------------------------
    # Statut synchronisé avec mail.mail
    # ------------------------------------------------------------------

    @api.depends('mail_id', 'mail_id.state', 'mail_id.failure_reason', 'email')
    def _compute_state(self):
        for notification in self:
            mail = notification.mail_id
            if not mail:
                if notification.email:
                    # « outgoing » à venir : le mail n'est pas encore créé.
                    notification.state = 'pending'
                    notification.error_message = False
                else:
                    # Aucune adresse : l'envoi est impossible, échec explicite.
                    notification.state = 'failed'
                    notification.error_message = _(
                        "Aucune adresse e-mail : le surveillant n'a pas d'e-mail "
                        "enregistré. Renseignez son adresse puis utilisez « Renvoyer ».")
            elif mail.state == 'sent':
                notification.state = 'sent'
                notification.error_message = False
            elif mail.state in ('exception', 'cancel'):
                notification.state = 'failed'
                notification.error_message = mail.failure_reason or _(
                    "L'envoi de l'e-mail a échoué.")
            else:
                # « outgoing » : le mail est encore en file d'attente.
                notification.state = 'pending'
                notification.error_message = False

    # ------------------------------------------------------------------
    # Envoi
    # ------------------------------------------------------------------

    def _deliver(self):
        """Construit et envoie l'e-mail, puis synchronise le statut.

        Un mail.mail est créé avec le planning PDF individuel en pièce jointe,
        puis envoyé. Le passage à « envoyé » déclenche une notification interne
        Odoo si le surveillant possède un utilisateur. Si le surveillant n'a pas
        d'adresse e-mail, aucun mail n'est créé : la notification passe aussitôt
        en « Échec » avec un message explicite.
        """
        self.ensure_one()
        session = self.session_id
        invigilator = self.invigilator_id
        details = session._supervision_details(invigilator)
        subject = session._notification_subject(self.notification_type)
        body = session._notification_body(invigilator, details, self.notification_type)
        self.write({
            'email': invigilator.email or False,
            'date': fields.Datetime.now(),
            'sent_content': session._details_to_text(details),
        })
        if not invigilator.email:
            # Pas d'adresse : rien à envoyer. Le statut « Échec » et son message
            # proviennent de _compute_state (dépendance sur « email »).
            self.invalidate_recordset(['state', 'error_message'])
            return self.state
        attachment = session._individual_planning_attachment(invigilator)
        mail = self.env['mail.mail'].create({
            'subject': subject,
            'email_to': invigilator.email,
            'body_html': body,
            'model': 'exam.session',
            'res_id': session.id,
            'auto_delete': False,
            'attachment_ids': [Command.link(attachment.id)] if attachment else [Command.clear()],
        })
        self.write({'mail_id': mail.id})
        # raise_exception=False : un échec SMTP est enregistré sur le mail
        # (state « exception » + failure_reason) au lieu d'interrompre la boucle.
        mail.send(raise_exception=False)
        if self.state == 'sent' and invigilator.user_id:
            session.message_notify(
                partner_ids=invigilator.user_id.partner_id.ids,
                subject=subject,
                body=body,
            )
        return self.state

    def action_resend(self):
        """Bouton « Renvoyer » : relance l'envoi d'une notification en échec."""
        for notification in self:
            if notification.state == 'sent':
                raise UserError(_("Cette notification a déjà été envoyée."))
            notification._deliver()
        return True
