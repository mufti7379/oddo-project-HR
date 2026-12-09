# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError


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

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.asset.maintenance") or _("New")
        return super().create(vals_list)

    def action_start(self):
        for rec in self:
            if rec.state != "scheduled":
                raise UserError(_("Hanya jadwal maintenance yang bisa dimulai."))
            if rec.asset_id.state == "retired":
                raise UserError(_("Aset yang sudah nonaktif tidak bisa dilakukan maintenance."))
            rec.write({"state": "in_progress"})
            rec.asset_id.write({"state": "maintenance"})
            rec._log_corp_audit("maintenance", summary=f"Mulai maintenance {rec.asset_id.code}")

    def action_done(self):
        for rec in self:
            if rec.state != "in_progress":
                raise UserError(_("Mulai pekerjaan maintenance terlebih dahulu."))
            today = fields.Date.context_today(rec)
            rec.write({"state": "done", "date_completed": today})

            interval = rec.asset_id.category_id.maintenance_interval_days or 90
            next_date = today + timedelta(days=interval)
            restored_state = "assigned" if rec.asset_id.current_employee_id else "available"
            rec.asset_id.write(
                {
                    "state": restored_state,
                    "next_maintenance_date": next_date,
                    "condition": "good",
                }
            )
            rec._log_corp_audit(
                "maintenance",
                summary=f"Maintenance selesai {rec.asset_id.code}",
                notes=f"Biaya: {rec.cost}. Maintenance berikutnya: {next_date}",
            )

    def action_cancel(self):
        for rec in self:
            if rec.state == "done":
                raise UserError(_("Maintenance yang sudah selesai tidak dapat dibatalkan."))
            if rec.state == "in_progress" and rec.asset_id.state == "maintenance":
                restored_state = "assigned" if rec.asset_id.current_employee_id else "available"
                rec.asset_id.write({"state": restored_state})
            rec.write({"state": "cancelled"})
