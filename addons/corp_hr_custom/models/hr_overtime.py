# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class CorpHrOvertime(models.Model):
    _name = "corp.hr.overtime"
    _description = "Pengajuan Lembur Karyawan"
    _inherit = ["mail.thread", "mail.activity.mixin", "corp.approval.mixin"]
    _order = "date_overtime desc, id desc"

    def _default_employee(self):
        return self.env["hr.employee"].search([("user_id", "=", self.env.uid)], limit=1)

    def _default_hourly_rate(self):
        return float(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("corp_base.overtime_hourly_rate", default="50000")
        )

    name = fields.Char(
        string="Nomor Lembur",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Karyawan",
        required=True,
        default=_default_employee,
        tracking=True,
    )
    cost_center_id = fields.Many2one(
        "corp.cost.center",
        string="Cost Center",
        tracking=True,
    )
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
    date_overtime = fields.Date(
        string="Tanggal Lembur",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    day_type = fields.Selection(
        selection=[
            ("weekday", "Hari Kerja (1.5x)"),
            ("weekend", "Hari Libur / Akhir Pekan (2.0x)"),
        ],
        string="Tipe Hari",
        default="weekday",
        required=True,
        tracking=True,
    )
    hours = fields.Float(string="Durasi Lembur (Jam)", required=True, default=1.0, tracking=True)
    hourly_rate = fields.Monetary(
        string="Tarif Dasar / Jam",
        currency_field="currency_id",
        default=_default_hourly_rate,
        required=True,
    )
    multiplier = fields.Float(
        string="Pengali",
        compute="_compute_allowance",
        store=True,
    )
    total_allowance = fields.Monetary(
        string="Total Tunjangan Lembur",
        currency_field="currency_id",
        compute="_compute_allowance",
        store=True,
        tracking=True,
    )
    work_description = fields.Text(string="Uraian Pekerjaan Lembur", required=True)
    approved_by = fields.Many2one("res.users", string="Disetujui Oleh", readonly=True, copy=False)
    approved_date = fields.Datetime(string="Tanggal Persetujuan", readonly=True, copy=False)
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("submitted", "Menunggu Approval"),
            ("approved", "Disetujui"),
            ("rejected", "Ditolak"),
            ("cancelled", "Dibatalkan"),
        ],
        string="Status",
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )

    @api.depends("day_type", "hours", "hourly_rate")
    def _compute_allowance(self):
        for rec in self:
            mult = 2.0 if rec.day_type == "weekend" else 1.5
            rec.multiplier = mult
            rec.total_allowance = rec.hours * rec.hourly_rate * mult

    @api.constrains("hours", "hourly_rate")
    def _check_values(self):
        for rec in self:
            if rec.hours <= 0 or rec.hours > 24:
                raise ValidationError(_("Durasi lembur harus antara 0.1 hingga 24 jam."))
            if rec.hourly_rate < 0:
                raise ValidationError(_("Tarif dasar lembur tidak boleh negatif."))

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.hr.overtime") or _("New")
        return super().create(vals_list)

    def action_submit(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Hanya dokumen Draft yang dapat disubmit."))
            rec.write({"state": "submitted"})
            rec._log_corp_audit("submit", notes=f"Lembur {rec.hours} jam ({rec.total_allowance})")

    def action_approve(self):
        for rec in self:
            if rec.state != "submitted":
                raise UserError(_("Hanya pengajuan lembur menunggu approval yang dapat disetujui."))
            rec.write(
                {
                    "state": "approved",
                    "approved_by": self.env.user.id,
                    "approved_date": fields.Datetime.now(),
                }
            )
            rec._log_corp_audit("approve_l1", notes=f"Lembur {rec.employee_id.name} disetujui.")

    def action_reject(self):
        for rec in self:
            if rec.state != "submitted":
                raise UserError(_("Hanya pengajuan lembur menunggu approval yang dapat ditolak."))
            rec.write({"state": "rejected"})
            rec._log_corp_audit("reject", notes=f"Lembur {rec.employee_id.name} ditolak.")

    def action_cancel(self):
        for rec in self:
            rec.write({"state": "cancelled"})

    def action_reset_draft(self):
        for rec in self:
            if rec.state not in ("rejected", "cancelled"):
                raise UserError(_("Hanya dokumen ditolak atau dibatalkan yang bisa dikembalikan ke Draft."))
            rec.write({"state": "draft", "approved_by": False, "approved_date": False})
