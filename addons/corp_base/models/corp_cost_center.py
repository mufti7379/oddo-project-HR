# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CorpCostCenter(models.Model):
    _name = "corp.cost.center"
    _description = "Corporate Cost Center"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "code, name"

    name = fields.Char(string="Nama Cost Center", required=True, tracking=True)
    code = fields.Char(string="Kode", required=True, tracking=True)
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
    manager_id = fields.Many2one(
        "res.users",
        string="Penanggung Jawab",
        tracking=True,
    )
    budget_limit = fields.Monetary(
        string="Batas Anggaran Bulanan",
        currency_field="currency_id",
        default=0.0,
        tracking=True,
    )
    active = fields.Boolean(default=True)
    notes = fields.Text(string="Catatan")

    _sql_constraints = [
        (
            "code_company_uniq",
            "unique(code, company_id)",
            "Kode Cost Center harus unik per perusahaan.",
        ),
    ]

    @api.constrains("budget_limit")
    def _check_budget_limit(self):
        for rec in self:
            if rec.budget_limit < 0:
                raise ValidationError(_("Batas anggaran tidak boleh negatif."))

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"[{rec.code}] {rec.name}" if rec.code else rec.name
