# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import UserError


class CorpPrRejectWizard(models.TransientModel):
    _name = "corp.pr.reject.wizard"
    _description = "Wizard Penolakan Purchase Request"

    request_id = fields.Many2one(
        "corp.purchase.request",
        string="Purchase Request",
        required=True,
    )
    reason = fields.Text(string="Alasan Penolakan", required=True)

    def action_confirm_reject(self):
        self.ensure_one()
        pr = self.request_id
        if pr.state not in ("to_approve_l1", "to_approve_l2"):
            raise UserError(_("Dokumen ini tidak sedang menunggu approval."))
        level = 1 if pr.state == "to_approve_l1" else 2
        pr._check_approver_access(level=level)
        pr.write(
            {
                "state": "rejected",
                "rejection_reason": self.reason,
            }
        )
        pr._close_corp_activities(feedback=_("PR ditolak: %s", self.reason))
        pr.message_post(body=_("PR ditolak oleh %s. Alasan: %s", self.env.user.name, self.reason))
        pr._log_corp_audit("reject", notes=self.reason)
        return {"type": "ir.actions.act_window_close"}
