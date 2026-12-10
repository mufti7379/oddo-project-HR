# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class CorpAssetAssignment(models.Model):
    _name = "corp.asset.assignment"
    _description = "Serah Terima / Peminjaman Aset"
    _inherit = ["mail.thread", "mail.activity.mixin", "corp.approval.mixin"]
    _order = "date_assigned desc, id desc"

    name = fields.Char(
        string="Nomor Serah Terima",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
    )
    asset_id = fields.Many2one(
        "corp.asset",
        string="Aset",
        required=True,
        tracking=True,
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Karyawan Penerima",
        required=True,
        tracking=True,
    )
    date_assigned = fields.Date(
        string="Tanggal Serah Terima",
        required=True,
        default=fields.Date.context_today,
    )
    expected_return_date = fields.Date(string="Rencana Tanggal Kembali")
    actual_return_date = fields.Date(string="Tanggal Kembali Aktual", readonly=True, copy=False)
    condition_out = fields.Selection(
        selection=[
            ("good", "Baik"),
            ("fair", "Cukup"),
            ("poor", "Kurang Baik"),
        ],
        string="Kondisi Saat Diserahkan",
        default="good",
        required=True,
    )
    condition_in = fields.Selection(
        selection=[
            ("good", "Baik"),
            ("fair", "Cukup"),
            ("poor", "Perlu Perbaikan"),
            ("damaged", "Rusak Berat"),
        ],
        string="Kondisi Saat Dikembalikan",
    )
    company_id = fields.Many2one(
        "res.company",
        related="asset_id.company_id",
        store=True,
        readonly=True,
    )
    notes = fields.Text(string="Catatan Serah Terima")
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("active", "Sedang Dipinjam"),
            ("returned", "Dikembalikan"),
            ("cancelled", "Dibatalkan"),
        ],
        string="Status",
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )

    _DRAFT_LOCKED_FIELDS = {
        "asset_id",
        "employee_id",
        "date_assigned",
        "condition_out",
    }

    @api.constrains("date_assigned", "expected_return_date")
    def _check_dates(self):
        for rec in self:
            if rec.date_assigned and rec.expected_return_date and rec.expected_return_date < rec.date_assigned:
                raise ValidationError(_("Rencana tanggal kembali tidak boleh lebih awal dari tanggal serah terima."))

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.asset.assignment") or _("New")
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and self._DRAFT_LOCKED_FIELDS.intersection(vals):
            for rec in self:
                if rec.state != "draft":
                    raise UserError(_("Data utama serah terima hanya dapat diubah saat berstatus Draft."))
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft", "cancelled"):
                raise UserError(_("Hanya dokumen serah terima berstatus Draft atau Dibatalkan yang dapat dihapus."))
        return super().unlink()

    def action_handover(self):
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk mengonfirmasi serah terima aset."),
        )
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Hanya dokumen Draft yang bisa diserahterimakan."))
            if rec.asset_id.state != "available":
                raise UserError(
                    _("Aset %s sedang tidak tersedia (status: %s).", rec.asset_id.display_name, rec.asset_id.state)
                )
            rec.write({"state": "active"})
            rec.asset_id.write(
                {
                    "state": "assigned",
                    "current_employee_id": rec.employee_id.id,
                    "condition": rec.condition_out,
                }
            )
            rec._log_corp_audit(
                "assign",
                summary=f"Serah terima {rec.asset_id.code} ke {rec.employee_id.name}",
                notes=rec.notes or "",
            )

    def action_return(self):
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk mencatat pengembalian aset."),
        )
        for rec in self:
            if rec.state != "active":
                raise UserError(_("Hanya peminjaman aktif yang bisa dikembalikan."))
            cond = rec.condition_in or "good"
            rec.write(
                {
                    "state": "returned",
                    "actual_return_date": fields.Date.context_today(rec),
                    "condition_in": cond,
                }
            )
            rec.asset_id.write(
                {
                    "state": "available",
                    "current_employee_id": False,
                    "condition": cond,
                }
            )
            rec._log_corp_audit(
                "assign",
                summary=f"Pengembalian {rec.asset_id.code} dari {rec.employee_id.name}",
                notes=f"Kondisi kembali: {cond}",
            )

    def action_cancel(self):
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk membatalkan serah terima aset."),
        )
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Hanya dokumen Draft yang bisa dibatalkan."))
            rec.write({"state": "cancelled"})
            rec._log_corp_audit("cancel", summary=f"Serah terima dibatalkan: {rec.name}")
