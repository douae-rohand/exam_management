/** @odoo-module **/

import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { FormController } from "@web/views/form/form_controller";

/**
 * Sessions validées : sur exam.session et exam.exam, le clic sur « Supprimer »
 * affiche directement une alerte (un seul bouton « Ok ») au lieu de la
 * confirmation de suppression standard. En brouillon, rien ne change.
 */
patch(FormController.prototype, {
    async deleteRecord() {
        const record = this.model.root;
        const sessionValidated =
            (this.props.resModel === "exam.session" && record.data.state === "validated") ||
            (this.props.resModel === "exam.exam" && record.data.session_state === "validated");
        if (sessionValidated) {
            this.dialogService.add(AlertDialog, {
                body: _t(
                    "Suppression impossible : la session est validée. Remettez-la en brouillon."
                ),
            });
            return;
        }
        return super.deleteRecord(...arguments);
    },
});
