# -*- coding: utf-8 -*-
from odoo import api, fields, models


class CorpAuditLog(models.Model):
    _name = "corp.audit.log"
    _description = "Corporate Audit Log"
    _order = "timestamp desc, id desc"

    name = fields.Char(string="Ringkasan", required=True, readonly=True)
    model_name = fields.Char(string="Model", required=True, readonly=True, index=True)
    res_id = fields.Integer(string="Record ID", readonly=True, index=True)
    res_ref = fields.Char(string="Nomor Dokumen", readonly=True, index=True)
    action = fields.Selection(
        selection=[
            ("submit", "Submit"),
            ("approve_l1", "Approve Level 1"),
            ("approve_l2", "Approve Level 2"),
            ("reject", "Reject"),
            ("cancel", "Cancel"),
            ("convert", "Convert"),
            ("assign", "Assign / Return"),
            ("maintenance", "Maintenance"),
            ("other", "Lainnya"),
        ],
        string="Aksi",
        required=True,
        readonly=True,
        default="other",
    )
    user_id = fields.Many2one(
        "res.users",
        string="Pengguna",
        required=True,
        readonly=True,
        default=lambda self: self.env.user,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Perusahaan",
        required=True,
        readonly=True,
        default=lambda self: self.env.company,
    )
    timestamp = fields.Datetime(
        string="Waktu",
        required=True,
        readonly=True,
        default=fields.Datetime.now,
    )
    notes = fields.Text(string="Detail Catatan", readonly=True)

    @api.model
    def log_action(self, record, action, summary="", notes=""):
        """Catat aktivitas bisnis penting ke tabel audit log jika fitur aktif."""
        enabled = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("corp_base.enable_audit_log", default="True")
        )
        if str(enabled).lower() not in ("true", "1", "yes"):
            return self.browse()

        res_ref = getattr(record, "name", "") or str(record.id)
        company = getattr(record, "company_id", False) or self.env.company
        return self.sudo().create(
            {
                "name": summary or f"{action.upper()} - {res_ref}",
                "model_name": record._name,
                "res_id": record.id,
                "res_ref": res_ref,
                "action": action,
                "user_id": self.env.user.id,
                "company_id": company.id,
                "notes": notes or "",
            }
        )
