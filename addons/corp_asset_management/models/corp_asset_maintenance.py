# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class CorpAssetMaintenance(models.Model):
    _name = "corp.asset.maintenance"
    _description = "Log Maintenance Aset"
    _inherit = ["mail.thread", "mail.activity.mixin", "corp.approval.mixin"]
    _order = "date_scheduled desc, id desc"

    name = fields.Char(
        string="Nomor Maintenance",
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
    maintenance_type = fields.Selection(
        selection=[
            ("preventive", "Preventif / Berkala"),
            ("corrective", "Korektif / Perbaikan"),
            ("upgrade", "Upgrade Komponen"),
        ],
        string="Tipe Maintenance",
        default="preventive",
        required=True,
        tracking=True,
    )
    date_scheduled = fields.Date(
        string="Tanggal Dijadwalkan",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    date_completed = fields.Date(string="Tanggal Selesai", readonly=True, copy=False)
    vendor_name = fields.Char(string="Teknisi / Vendor Servis")
    cost = fields.Monetary(string="Biaya Maintenance", currency_field="currency_id", default=0.0)
    company_id = fields.Many2one(
        "res.company",
        related="asset_id.company_id",
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="company_id.currency_id",
        store=True,
        readonly=True,
    )
    description = fields.Text(string="Keluhan / Pekerjaan", required=True)
    resolution_notes = fields.Text(string="Hasil Perbaikan")
    condition_after = fields.Selection(
        selection=[
            ("good", "Baik"),
            ("fair", "Cukup / Minor Wear"),
            ("poor", "Perlu Perbaikan"),
            ("damaged", "Rusak Berat"),
        ],
        string="Kondisi Setelah Maintenance",
        default="good",
    )
    state = fields.Selection(
        selection=[
            ("scheduled", "Dijadwalkan"),
            ("in_progress", "Sedang Dikerjakan"),
            ("done", "Selesai"),
            ("cancelled", "Dibatalkan"),
        ],
        string="Status",
        default="scheduled",
        required=True,
        tracking=True,
        copy=False,
    )

    _SCHEDULED_LOCKED_FIELDS = {
        "asset_id",
        "maintenance_type",
        "date_scheduled",
    }

    @api.constrains("cost")
    def _check_cost(self):
        for rec in self:
            if rec.cost < 0:
                raise ValidationError(_("Biaya maintenance tidak boleh negatif."))

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.asset.maintenance") or _("New")
        return super().create(vals_list)

    _DONE_LOCKED_FIELDS = _SCHEDULED_LOCKED_FIELDS | {
        "vendor_name",
        "cost",
        "description",
        "resolution_notes",
        "condition_after",
        "date_completed",
        "state",
    }

    def write(self, vals):
        if not self.env.su:
            for rec in self:
                if rec.state == "done" and self._DONE_LOCKED_FIELDS.intersection(vals):
                    raise UserError(_("Maintenance yang sudah selesai tidak dapat diubah."))
                if rec.state != "scheduled" and self._SCHEDULED_LOCKED_FIELDS.intersection(vals):
                    raise UserError(_("Aset, tipe, dan tanggal jadwal hanya dapat diubah saat berstatus Dijadwalkan."))
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.state not in ("scheduled", "cancelled"):
                raise UserError(_("Hanya jadwal maintenance berstatus Dijadwalkan atau Dibatalkan yang dapat dihapus."))
        return super().unlink()

    def action_start(self):
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk memulai maintenance aset."),
        )
        for rec in self:
            if rec.state != "scheduled":
                raise UserError(_("Hanya jadwal maintenance yang bisa dimulai."))
            if rec.asset_id.state == "retired":
                raise UserError(_("Aset yang sudah nonaktif tidak bisa dilakukan maintenance."))
            if rec.asset_id.state == "maintenance":
                raise UserError(_("Aset %s sudah sedang dalam proses maintenance aktif.", rec.asset_id.display_name))
            rec.write({"state": "in_progress"})
            rec.asset_id.write({"state": "maintenance"})
            rec._log_corp_audit("maintenance", summary=f"Mulai maintenance {rec.asset_id.code}")

    def action_done(self):
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk menyelesaikan maintenance aset."),
        )
        for rec in self:
            if rec.state != "in_progress":
                raise UserError(_("Mulai pekerjaan maintenance terlebih dahulu."))
            today = fields.Date.context_today(rec)
            final_cond = rec.condition_after or "good"
            rec.write({"state": "done", "date_completed": today, "condition_after": final_cond})

            interval = rec.asset_id.category_id.maintenance_interval_days or 90
            next_date = today + timedelta(days=interval)
            restored_state = "assigned" if rec.asset_id.current_employee_id else "available"
            rec.asset_id.write(
                {
                    "state": restored_state,
                    "next_maintenance_date": next_date,
                    "condition": final_cond,
                }
            )
            rec.asset_id._close_corp_activities(feedback=_("Maintenance %s selesai.", rec.name))
            rec._log_corp_audit(
                "maintenance",
                summary=f"Maintenance selesai {rec.asset_id.code}",
                notes=f"Kondisi: {final_cond}. Biaya: {rec.cost}. Maintenance berikutnya: {next_date}",
            )

    def action_cancel(self):
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk membatalkan maintenance aset."),
        )
        for rec in self:
            if rec.state == "done":
                raise UserError(_("Maintenance yang sudah selesai tidak dapat dibatalkan."))
            if rec.state == "in_progress" and rec.asset_id.state == "maintenance":
                restored_state = "assigned" if rec.asset_id.current_employee_id else "available"
                rec.asset_id.write({"state": restored_state})
            rec.write({"state": "cancelled"})
            rec._log_corp_audit("cancel", summary=f"Maintenance dibatalkan: {rec.name}")
