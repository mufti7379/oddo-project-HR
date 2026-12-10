# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError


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
    can_edit_hourly_rate = fields.Boolean(
        compute="_compute_can_edit_hourly_rate",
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

    _DRAFT_LOCKED_FIELDS = {
        "employee_id",
        "cost_center_id",
        "company_id",
        "date_overtime",
        "day_type",
        "hours",
        "hourly_rate",
        "work_description",
    }

    @api.depends_context("uid")
    def _compute_can_edit_hourly_rate(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            rec.can_edit_hourly_rate = is_manager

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
        is_manager = self.env.su or self.env.user.has_group("corp_base.group_corp_manager")
        default_rate = self._default_hourly_rate()
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.hr.overtime") or _("New")
            if not is_manager:
                vals["hourly_rate"] = default_rate
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if "hourly_rate" in vals and not self.env.user.has_group("corp_base.group_corp_manager"):
                for rec in self:
                    if vals["hourly_rate"] != rec.hourly_rate:
                        raise AccessError(_("Hanya Manager/HR yang dapat mengubah tarif dasar lembur."))
            if self._DRAFT_LOCKED_FIELDS.intersection(vals):
                for rec in self:
                    if rec.state != "draft":
                        raise UserError(_("Pengajuan lembur hanya dapat diubah saat berstatus Draft."))
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft", "cancelled"):
                raise UserError(_("Hanya pengajuan lembur berstatus Draft atau Dibatalkan yang dapat dihapus."))
        return super().unlink()

    def _check_overtime_approver(self):
        self.ensure_one()
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk menyetujui atau menolak pengajuan lembur."),
        )
        if (
            self.employee_id.user_id == self.env.user
            and not self.env.user.has_group("corp_base.group_corp_admin")
        ):
            raise AccessError(_("Anda tidak dapat menyetujui atau menolak pengajuan lembur milik sendiri."))

    def action_submit(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.employee_id.user_id != self.env.user and not is_manager:
                raise AccessError(_("Hanya karyawan terkait atau Manager yang dapat mengajukan lembur ini."))
            if rec.state != "draft":
                raise UserError(_("Hanya dokumen Draft yang dapat disubmit."))
            rec.write({"state": "submitted"})
            rule = rec._get_corp_approval_rule("overtime", amount=rec.total_allowance)
            approver_user = (
                (rule.approver_level1_id if rule else False)
                or rec.employee_id.parent_id.user_id
            )
            if approver_user:
                rec.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=approver_user.id,
                    summary=_("Review Lembur %s (%s jam)", rec.employee_id.name, rec.hours),
                )
            rec._log_corp_audit("submit", notes=f"Lembur {rec.hours} jam ({rec.total_allowance})")

    def action_approve(self):
        for rec in self:
            rec._check_overtime_approver()
            if rec.state != "submitted":
                raise UserError(_("Hanya pengajuan lembur menunggu approval yang dapat disetujui."))
            rec.write(
                {
                    "state": "approved",
                    "approved_by": self.env.user.id,
                    "approved_date": fields.Datetime.now(),
                }
            )
            rec._close_corp_activities(feedback=_("Lembur disetujui oleh %s", self.env.user.name))
            rec._log_corp_audit("approve_l1", notes=f"Lembur {rec.employee_id.name} disetujui.")

    def action_reject(self):
        for rec in self:
            rec._check_overtime_approver()
            if rec.state != "submitted":
                raise UserError(_("Hanya pengajuan lembur menunggu approval yang dapat ditolak."))
            rec.write({"state": "rejected"})
            rec._close_corp_activities(feedback=_("Lembur ditolak oleh %s", self.env.user.name))
            rec._log_corp_audit("reject", notes=f"Lembur {rec.employee_id.name} ditolak.")

    def action_cancel(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.state == "approved" and not is_manager:
                raise AccessError(_("Hanya Manager/HR yang dapat membatalkan lembur yang sudah disetujui."))
            if rec.employee_id.user_id != self.env.user and not is_manager:
                raise AccessError(_("Anda tidak memiliki hak akses untuk membatalkan pengajuan lembur ini."))
            rec.write({"state": "cancelled"})
            rec._close_corp_activities(feedback=_("Pengajuan lembur dibatalkan oleh %s", self.env.user.name))
            rec._log_corp_audit("cancel", notes="Pengajuan lembur dibatalkan.")

    def action_reset_draft(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.employee_id.user_id != self.env.user and not is_manager:
                raise AccessError(_("Hanya karyawan terkait atau Manager yang dapat mengembalikan lembur ke Draft."))
            if rec.state not in ("rejected", "cancelled"):
                raise UserError(_("Hanya dokumen ditolak atau dibatalkan yang bisa dikembalikan ke Draft."))
            rec.write({"state": "draft", "approved_by": False, "approved_date": False})
            rec._log_corp_audit("other", summary=f"Lembur dikembalikan ke Draft: {rec.name}")
