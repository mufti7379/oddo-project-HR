# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class CorpHrLeaveRequest(models.Model):
    _name = "corp.hr.leave.request"
    _description = "Pengajuan Cuti Karyawan"
    _inherit = ["mail.thread", "mail.activity.mixin", "corp.approval.mixin"]
    _order = "date_from desc, id desc"

    def _default_employee(self):
        return self.env["hr.employee"].search([("user_id", "=", self.env.uid)], limit=1)

    name = fields.Char(
        string="Nomor Pengajuan",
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
    leave_type = fields.Selection(
        selection=[
            ("annual", "Cuti Tahunan"),
            ("sick", "Sakit"),
            ("personal", "Izin Khusus"),
            ("unpaid", "Cuti Tanpa Gaji (Unpaid)"),
        ],
        string="Jenis Cuti",
        default="annual",
        required=True,
        tracking=True,
    )
    date_from = fields.Date(string="Tanggal Mulai", required=True, tracking=True)
    date_to = fields.Date(string="Tanggal Selesai", required=True, tracking=True)
    duration_days = fields.Float(
        string="Durasi (Hari)",
        compute="_compute_duration_days",
        store=True,
    )
    reason = fields.Text(string="Alasan Cuti", required=True)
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

    @api.depends("date_from", "date_to")
    def _compute_duration_days(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_to >= rec.date_from:
                rec.duration_days = float((rec.date_to - rec.date_from).days + 1)
            else:
                rec.duration_days = 0.0

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError(_("Tanggal selesai cuti tidak boleh lebih awal dari tanggal mulai."))

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.hr.leave.request") or _("New")
        return super().create(vals_list)

    def action_submit(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Hanya pengajuan Draft yang dapat disubmit."))
            rec.write({"state": "submitted"})
            manager_user = rec.employee_id.parent_id.user_id
            if manager_user:
                rec.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=manager_user.id,
                    summary=_("Review Cuti %s (%s hari)", rec.employee_id.name, rec.duration_days),
                )
            rec._log_corp_audit("submit", notes=f"{rec.leave_type}: {rec.date_from} s/d {rec.date_to}")

    def action_approve(self):
        for rec in self:
            if rec.state != "submitted":
                raise UserError(_("Hanya pengajuan menunggu approval yang dapat disetujui."))
            rec.write(
                {
                    "state": "approved",
                    "approved_by": self.env.user.id,
                    "approved_date": fields.Datetime.now(),
                }
            )
            rec._log_corp_audit("approve_l1", notes=f"Cuti {rec.employee_id.name} disetujui.")

    def action_reject(self):
        for rec in self:
            if rec.state != "submitted":
                raise UserError(_("Hanya pengajuan menunggu approval yang dapat ditolak."))
            rec.write({"state": "rejected"})
            rec._log_corp_audit("reject", notes=f"Cuti {rec.employee_id.name} ditolak.")

    def action_cancel(self):
        for rec in self:
            rec.write({"state": "cancelled"})
            rec._log_corp_audit("cancel", notes="Pengajuan cuti dibatalkan.")

    def action_reset_draft(self):
        for rec in self:
            if rec.state not in ("rejected", "cancelled"):
                raise UserError(_("Hanya dokumen ditolak atau dibatalkan yang dapat dikembalikan ke Draft."))
            rec.write({"state": "draft", "approved_by": False, "approved_date": False})
