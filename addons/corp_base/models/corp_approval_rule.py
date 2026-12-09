# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CorpApprovalRule(models.Model):
    _name = "corp.approval.rule"
    _description = "Corporate Approval Rule"
    _order = "document_type, sequence, min_amount"

    name = fields.Char(string="Nama Aturan", required=True)
    sequence = fields.Integer(string="Urutan", default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company",
        string="Perusahaan",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="company_id.currency_id",
        store=True,
        readonly=True,
    )
    document_type = fields.Selection(
        selection=[
            ("purchase_request", "Purchase Request"),
            ("leave", "Pengajuan Cuti"),
            ("overtime", "Pengajuan Lembur"),
            ("asset_assignment", "Peminjaman Aset"),
        ],
        string="Jenis Dokumen",
        required=True,
        index=True,
    )
    min_amount = fields.Monetary(
        string="Nilai Minimum",
        currency_field="currency_id",
        default=0.0,
    )
    max_amount = fields.Monetary(
        string="Nilai Maksimum (0 = Tanpa Batas)",
        currency_field="currency_id",
        default=0.0,
    )
    approver_level1_id = fields.Many2one(
        "res.users",
        string="Approver Level 1 (Manager)",
        required=True,
    )
    require_level2 = fields.Boolean(
        string="Wajib Approval Level 2 (Direksi/Finance)",
        default=False,
    )
    approver_level2_id = fields.Many2one(
        "res.users",
        string="Approver Level 2",
    )

    @api.constrains("min_amount", "max_amount", "require_level2", "approver_level2_id")
    def _check_rule_validity(self):
        for rec in self:
            if rec.min_amount < 0 or rec.max_amount < 0:
                raise ValidationError(_("Nilai minimum dan maksimum tidak boleh negatif."))
            if rec.max_amount and rec.max_amount < rec.min_amount:
                raise ValidationError(_("Nilai maksimum harus lebih besar atau sama dengan nilai minimum."))
            if rec.require_level2 and not rec.approver_level2_id:
                raise ValidationError(_("Approver Level 2 wajib diisi jika Approval Level 2 diaktifkan."))

    @api.model
    def get_matching_rule(self, document_type, amount=0.0, company_id=None):
        company = company_id or self.env.company.id
        rules = self.search(
            [
                ("document_type", "=", document_type),
                ("company_id", "=", company),
                ("active", "=", True),
            ],
            order="sequence asc, min_amount asc",
        )
        for rule in rules:
            if amount >= rule.min_amount and (rule.max_amount == 0 or amount <= rule.max_amount):
                return rule
        return self.browse()
