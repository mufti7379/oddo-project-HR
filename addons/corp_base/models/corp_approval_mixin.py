# -*- coding: utf-8 -*-
from odoo import _, models
from odoo.exceptions import AccessError


class CorpApprovalMixin(models.AbstractModel):
    _name = "corp.approval.mixin"
    _description = "Corporate Approval & Audit Mixin"

    def _check_corp_group(self, group_xmlid, message=None):
        if not self.env.user.has_group(group_xmlid):
            raise AccessError(message or _("Anda tidak memiliki hak akses untuk melakukan aksi ini."))

    def _log_corp_audit(self, action, summary="", notes=""):
        audit_model = self.env["corp.audit.log"]
        for rec in self:
            audit_model.log_action(rec, action=action, summary=summary, notes=notes)

    def _get_corp_approval_rule(self, document_type, amount=0.0):
        self.ensure_one()
        company = getattr(self, "company_id", False) or self.env.company
        return self.env["corp.approval.rule"].get_matching_rule(
            document_type=document_type,
            amount=amount,
            company_id=company.id,
        )

    def _close_corp_activities(self, feedback=None):
        for rec in self:
            if hasattr(rec, "activity_feedback"):
                rec.activity_feedback(["mail.mail_activity_data_todo"], feedback=feedback)
