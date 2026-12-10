# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class CorpAsset(models.Model):
    _name = "corp.asset"
    _description = "Aset Perusahaan"
    _inherit = ["mail.thread", "mail.activity.mixin", "corp.approval.mixin"]
    _order = "code desc, id desc"

    code = fields.Char(
        string="Kode Aset",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    name = fields.Char(string="Nama Aset", required=True, tracking=True)
    category_id = fields.Many2one(
        "corp.asset.category",
        string="Kategori",
        required=True,
        tracking=True,
    )
    serial_number = fields.Char(string="Nomor Seri / Tag", tracking=True)
    cost_center_id = fields.Many2one(
        "corp.cost.center",
        string="Cost Center",
        tracking=True,
    )
    location = fields.Char(string="Lokasi / Ruangan", tracking=True)
    purchase_date = fields.Date(string="Tanggal Perolehan")
    purchase_value = fields.Monetary(
        string="Nilai Perolehan",
        currency_field="currency_id",
        default=0.0,
    )
    warranty_end_date = fields.Date(string="Akhir Garansi")
    current_employee_id = fields.Many2one(
        "hr.employee",
        string="Pemegang Saat Ini",
        readonly=True,
        tracking=True,
    )
    next_maintenance_date = fields.Date(string="Jadwal Maintenance Berikutnya", tracking=True)
    condition = fields.Selection(
        selection=[
            ("good", "Baik"),
            ("fair", "Cukup / Minor Wear"),
            ("poor", "Perlu Perbaikan"),
            ("damaged", "Rusak Berat"),
        ],
        string="Kondisi",
        default="good",
        required=True,
        tracking=True,
    )
    state = fields.Selection(
        selection=[
            ("available", "Tersedia"),
            ("assigned", "Dipinjam / Digunakan"),
            ("maintenance", "Dalam Maintenance"),
            ("retired", "Nonaktif / Afkir"),
        ],
        string="Status",
        default="available",
        required=True,
        tracking=True,
    )
    assignment_ids = fields.One2many("corp.asset.assignment", "asset_id", string="Riwayat Peminjaman")
    maintenance_ids = fields.One2many("corp.asset.maintenance", "asset_id", string="Riwayat Maintenance")
    assignment_count = fields.Integer(compute="_compute_counts")
    maintenance_count = fields.Integer(compute="_compute_counts")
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
    notes = fields.Text(string="Spesifikasi & Catatan")
    active = fields.Boolean(default=True)

    @api.depends("assignment_ids", "maintenance_ids")
    def _compute_counts(self):
        for rec in self:
            rec.assignment_count = len(rec.assignment_ids)
            rec.maintenance_count = len(rec.maintenance_ids)

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("code", _("New")) == _("New"):
                vals["code"] = seq.next_by_code("corp.asset") or _("New")
        return super().create(vals_list)

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"[{rec.code}] {rec.name}" if rec.code else rec.name

    def unlink(self):
        for rec in self:
            if rec.state in ("assigned", "maintenance"):
                raise UserError(
                    _("Aset yang sedang dipinjam atau dalam maintenance tidak dapat dihapus.")
                )
        return super().unlink()

    def action_set_retired(self):
        self._check_corp_group(
            "corp_base.group_corp_manager",
            _("Hanya Manager/Admin yang dapat menonaktifkan aset."),
        )
        for rec in self:
            if rec.state == "assigned":
                raise UserError(_("Kembalikan aset dari karyawan terlebih dahulu sebelum menonaktifkan aset."))
            if rec.state == "maintenance":
                raise UserError(_("Selesaikan atau batalkan maintenance aset terlebih dahulu sebelum menonaktifkan aset."))
            rec.write({"state": "retired"})
            rec._log_corp_audit("other", summary=f"Aset dinonaktifkan: {rec.code}")

    def action_set_available(self):
        self._check_corp_group(
            "corp_base.group_corp_manager",
            _("Hanya Manager/Admin yang dapat mengaktifkan kembali aset."),
        )
        for rec in self:
            if rec.state != "retired":
                raise UserError(_("Hanya aset berstatus Nonaktif / Afkir yang dapat diaktifkan kembali."))
            if rec.current_employee_id:
                raise UserError(_("Aset masih tercatat dipinjam oleh %s.", rec.current_employee_id.name))
            rec.write({"state": "available"})
            rec._log_corp_audit("other", summary=f"Aset diaktifkan kembali: {rec.code}")

    def action_view_assignments(self):
        self.ensure_one()
        return {
            "name": _("Riwayat Peminjaman"),
            "type": "ir.actions.act_window",
            "res_model": "corp.asset.assignment",
            "view_mode": "list,form",
            "domain": [("asset_id", "=", self.id)],
            "context": {"default_asset_id": self.id},
        }

    def action_view_maintenances(self):
        self.ensure_one()
        return {
            "name": _("Riwayat Maintenance"),
            "type": "ir.actions.act_window",
            "res_model": "corp.asset.maintenance",
            "view_mode": "list,form",
            "domain": [("asset_id", "=", self.id)],
            "context": {"default_asset_id": self.id},
        }

    @api.model
    def _cron_check_maintenance_due(self):
        """Buat aktivitas pengingat untuk aset yang jadwal maintenancenya <= 7 hari lagi."""
        horizon = fields.Date.today() + timedelta(days=7)
        due_assets = self.search(
            [
                ("state", "in", ("available", "assigned")),
                ("next_maintenance_date", "!=", False),
                ("next_maintenance_date", "<=", horizon),
            ]
        )
        for asset in due_assets:
            existing = self.env["mail.activity"].search_count(
                [
                    ("res_model", "=", "corp.asset"),
                    ("res_id", "=", asset.id),
                    ("summary", "ilike", "Jadwal Maintenance"),
                ]
            )
            if not existing:
                responsible = (
                    asset.cost_center_id.manager_id
                    or self.env.ref("base.user_admin", raise_if_not_found=False)
                )
                if responsible:
                    asset.activity_schedule(
                        "mail.mail_activity_data_todo",
                        user_id=responsible.id,
                        date_deadline=asset.next_maintenance_date,
                        summary=_("Jadwal Maintenance Aset: %s", asset.display_name),
                    )
