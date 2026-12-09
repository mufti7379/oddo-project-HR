# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class CorpHrMonthlySlip(models.Model):
    _name = "corp.hr.monthly.slip"
    _description = "Slip Ringkasan Bulanan Karyawan"
    _inherit = ["mail.thread", "mail.activity.mixin", "corp.approval.mixin"]
    _order = "period_start desc, id desc"

    name = fields.Char(
        string="Nomor Slip",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
    )
    employee_id = fields.Many2one(
        "hr.employee",
        string="Karyawan",
        required=True,
        tracking=True,
    )
    department_id = fields.Many2one(
        "hr.department",
        related="employee_id.department_id",
        string="Departemen",
        store=True,
        readonly=True,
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
    period_start = fields.Date(string="Periode Mulai", required=True)
    period_end = fields.Date(string="Periode Selesai", required=True)

    base_salary = fields.Monetary(string="Gaji Pokok", currency_field="currency_id", default=0.0)
    fixed_allowance = fields.Monetary(string="Tunjangan Tetap", currency_field="currency_id", default=0.0)
    overtime_hours = fields.Float(string="Total Jam Lembur Disetujui", readonly=True, default=0.0)
    overtime_amount = fields.Monetary(
        string="Total Tunjangan Lembur",
        currency_field="currency_id",
        readonly=True,
        default=0.0,
    )
    leave_days = fields.Float(string="Total Hari Cuti Disetujui", readonly=True, default=0.0)
    unpaid_leave_days = fields.Float(string="Hari Cuti Tanpa Gaji", readonly=True, default=0.0)
    deductions = fields.Monetary(string="Potongan (BPJS / Lainnya)", currency_field="currency_id", default=0.0)
    net_salary = fields.Monetary(
        string="Total Diterima (Take Home Pay)",
        currency_field="currency_id",
        compute="_compute_net_salary",
        store=True,
        tracking=True,
    )
    notes = fields.Text(string="Catatan Slip")
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("confirmed", "Dikonfirmasi"),
            ("paid", "Dibayarkan"),
            ("cancelled", "Dibatalkan"),
        ],
        string="Status",
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )

    @api.depends("base_salary", "fixed_allowance", "overtime_amount", "deductions")
    def _compute_net_salary(self):
        for rec in self:
            rec.net_salary = rec.base_salary + rec.fixed_allowance + rec.overtime_amount - rec.deductions

    @api.constrains("period_start", "period_end")
    def _check_period(self):
        for rec in self:
            if rec.period_start and rec.period_end and rec.period_end < rec.period_start:
                raise ValidationError(_("Periode selesai harus lebih besar atau sama dengan periode mulai."))

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.hr.monthly.slip") or _("New")
        return super().create(vals_list)

    def action_compute_sheet(self):
        """Hitung ulang total lembur & cuti yang sudah disetujui dalam periode slip."""
        overtime_model = self.env["corp.hr.overtime"]
        leave_model = self.env["corp.hr.leave.request"]
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Hanya slip berstatus Draft yang dapat dihitung ulang."))

            overtimes = overtime_model.search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("state", "=", "approved"),
                    ("date_overtime", ">=", rec.period_start),
                    ("date_overtime", "<=", rec.period_end),
                ]
            )
            leaves = leave_model.search(
                [
                    ("employee_id", "=", rec.employee_id.id),
                    ("state", "=", "approved"),
                    ("date_from", ">=", rec.period_start),
                    ("date_to", "<=", rec.period_end),
                ]
            )
            unpaid = leaves.filtered(lambda l: l.leave_type == "unpaid")
            rec.write(
                {
                    "overtime_hours": sum(overtimes.mapped("hours")),
                    "overtime_amount": sum(overtimes.mapped("total_allowance")),
                    "leave_days": sum(leaves.mapped("duration_days")),
                    "unpaid_leave_days": sum(unpaid.mapped("duration_days")),
                }
            )

    def action_confirm(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Hanya slip Draft yang dapat dikonfirmasi."))
            rec.action_compute_sheet()
            rec.write({"state": "confirmed"})
            rec._log_corp_audit("approve_l1", summary=f"Konfirmasi slip {rec.name}", notes=f"THP: {rec.net_salary}")

    def action_mark_paid(self):
        for rec in self:
            if rec.state != "confirmed":
                raise UserError(_("Konfirmasi slip terlebih dahulu sebelum menandai dibayarkan."))
            rec.write({"state": "paid"})
            rec._log_corp_audit("other", summary=f"Slip dibayarkan: {rec.name}")

    def action_cancel(self):
        for rec in self:
            if rec.state == "paid":
                raise UserError(_("Slip yang sudah dibayarkan tidak dapat dibatalkan."))
            rec.write({"state": "cancelled"})
