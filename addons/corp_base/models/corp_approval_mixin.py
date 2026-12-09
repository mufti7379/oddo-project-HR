# -*- coding: utf-8 -*-
from odoo import models


class CorpApprovalMixin(models.AbstractModel):
    _name = "corp.approval.mixin"
    _description = "Corporate Approval & Audit Mixin"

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
