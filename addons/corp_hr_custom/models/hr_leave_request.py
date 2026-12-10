# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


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

    _DRAFT_LOCKED_FIELDS = {
        "employee_id",
        "company_id",
        "leave_type",
        "date_from",
        "date_to",
        "reason",
    }

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError(_("Tanggal selesai cuti tidak boleh lebih awal dari tanggal mulai."))

    @api.constrains("employee_id", "date_from", "date_to", "state")
    def _check_overlap(self):
        for rec in self:
            if rec.state in ("rejected", "cancelled") or not (rec.employee_id and rec.date_from and rec.date_to):
                continue
            overlap = self.search(
                [
                    ("id", "!=", rec.id),
                    ("employee_id", "=", rec.employee_id.id),
                    ("state", "not in", ("rejected", "cancelled")),
                    ("date_from", "<=", rec.date_to),
                    ("date_to", ">=", rec.date_from),
                ],
                limit=1,
            )
            if overlap:
                raise ValidationError(
                    _(
                        "Tanggal cuti bertabrakan dengan pengajuan %s (%s s/d %s).",
                        overlap.name,
                        overlap.date_from,
                        overlap.date_to,
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.hr.leave.request") or _("New")
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su and self._DRAFT_LOCKED_FIELDS.intersection(vals):
            for rec in self:
                if rec.state != "draft":
                    raise UserError(_("Pengajuan cuti hanya dapat diubah saat berstatus Draft."))
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft", "cancelled"):
                raise UserError(_("Hanya pengajuan cuti berstatus Draft atau Dibatalkan yang dapat dihapus."))
        return super().unlink()

    def _check_leave_approver(self):
        self.ensure_one()
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk menyetujui atau menolak pengajuan cuti."),
        )
        if (
            self.employee_id.user_id == self.env.user
            and not self.env.user.has_group("corp_base.group_corp_admin")
        ):
            raise AccessError(_("Anda tidak dapat menyetujui atau menolak pengajuan cuti milik sendiri."))

    def action_submit(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.employee_id.user_id != self.env.user and not is_manager:
                raise AccessError(_("Hanya karyawan terkait atau Manager yang dapat mengajukan cuti ini."))
            if rec.state != "draft":
                raise UserError(_("Hanya pengajuan Draft yang dapat disubmit."))
            rec.write({"state": "submitted"})
            rule = rec._get_corp_approval_rule("leave", amount=rec.duration_days)
            approver_user = (
                (rule.approver_level1_id if rule else False)
                or rec.employee_id.parent_id.user_id
            )
            if approver_user:
                rec.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=approver_user.id,
                    summary=_("Review Cuti %s (%s hari)", rec.employee_id.name, rec.duration_days),
                )
            rec._log_corp_audit("submit", notes=f"{rec.leave_type}: {rec.date_from} s/d {rec.date_to}")

    def action_approve(self):
        for rec in self:
            rec._check_leave_approver()
            if rec.state != "submitted":
                raise UserError(_("Hanya pengajuan menunggu approval yang dapat disetujui."))
            rec.write(
                {
                    "state": "approved",
                    "approved_by": self.env.user.id,
                    "approved_date": fields.Datetime.now(),
                }
            )
            rec._close_corp_activities(feedback=_("Cuti disetujui oleh %s", self.env.user.name))
            rec._log_corp_audit("approve_l1", notes=f"Cuti {rec.employee_id.name} disetujui.")

    def action_reject(self):
        for rec in self:
            rec._check_leave_approver()
            if rec.state != "submitted":
                raise UserError(_("Hanya pengajuan menunggu approval yang dapat ditolak."))
            rec.write({"state": "rejected"})
            rec._close_corp_activities(feedback=_("Cuti ditolak oleh %s", self.env.user.name))
            rec._log_corp_audit("reject", notes=f"Cuti {rec.employee_id.name} ditolak.")

    def action_cancel(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.state == "approved" and not is_manager:
                raise AccessError(_("Hanya Manager/HR yang dapat membatalkan cuti yang sudah disetujui."))
            if rec.employee_id.user_id != self.env.user and not is_manager:
                raise AccessError(_("Anda tidak memiliki hak akses untuk membatalkan pengajuan cuti ini."))
            rec.write({"state": "cancelled"})
            rec._close_corp_activities(feedback=_("Pengajuan cuti dibatalkan oleh %s", self.env.user.name))
            rec._log_corp_audit("cancel", notes="Pengajuan cuti dibatalkan.")

    def action_reset_draft(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.employee_id.user_id != self.env.user and not is_manager:
                raise AccessError(_("Hanya karyawan terkait atau Manager yang dapat mengembalikan cuti ke Draft."))
            if rec.state not in ("rejected", "cancelled"):
                raise UserError(_("Hanya dokumen ditolak atau dibatalkan yang dapat dikembalikan ke Draft."))
            rec.write({"state": "draft", "approved_by": False, "approved_date": False})
            rec._log_corp_audit("other", summary=f"Cuti dikembalikan ke Draft: {rec.name}")
