# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import date_utils


class CorpPurchaseRequest(models.Model):
    _name = "corp.purchase.request"
    _description = "Corporate Purchase Request"
    _inherit = ["mail.thread", "mail.activity.mixin", "corp.approval.mixin"]
    _order = "date_request desc, id desc"

    name = fields.Char(
        string="Nomor PR",
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
        tracking=True,
    )
    requester_id = fields.Many2one(
        "res.users",
        string="Pemohon",
        required=True,
        default=lambda self: self.env.user,
        tracking=True,
    )
    cost_center_id = fields.Many2one(
        "corp.cost.center",
        string="Cost Center",
        required=True,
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
    date_request = fields.Date(
        string="Tanggal Pengajuan",
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    date_required = fields.Date(
        string="Tanggal Dibutuhkan",
        tracking=True,
    )
    priority = fields.Selection(
        selection=[
            ("normal", "Normal"),
            ("urgent", "Urgent"),
        ],
        string="Prioritas",
        default="normal",
        required=True,
        tracking=True,
    )
    justification = fields.Text(
        string="Alasan / Kebutuhan Bisnis",
        required=True,
    )
    rejection_reason = fields.Text(
        string="Alasan Penolakan",
        readonly=True,
        copy=False,
    )
    line_ids = fields.One2many(
        "corp.purchase.request.line",
        "request_id",
        string="Daftar Barang / Jasa",
        copy=True,
    )
    amount_total = fields.Monetary(
        string="Estimasi Total",
        currency_field="currency_id",
        compute="_compute_amount_total",
        store=True,
        tracking=True,
    )
    approval_rule_id = fields.Many2one(
        "corp.approval.rule",
        string="Aturan Approval",
        readonly=True,
        copy=False,
    )
    approver_level1_id = fields.Many2one(
        "res.users",
        string="Approver Level 1",
        readonly=True,
        copy=False,
        tracking=True,
    )
    require_level2 = fields.Boolean(
        string="Butuh Approval Level 2",
        readonly=True,
        copy=False,
    )
    approver_level2_id = fields.Many2one(
        "res.users",
        string="Approver Level 2",
        readonly=True,
        copy=False,
        tracking=True,
    )
    approved_l1_by = fields.Many2one("res.users", string="Disetujui L1 Oleh", readonly=True, copy=False)
    approved_l1_date = fields.Datetime(string="Waktu Approval L1", readonly=True, copy=False)
    approved_l2_by = fields.Many2one("res.users", string="Disetujui L2 Oleh", readonly=True, copy=False)
    approved_l2_date = fields.Datetime(string="Waktu Approval L2", readonly=True, copy=False)

    purchase_order_ids = fields.One2many(
        "purchase.order",
        "corp_pr_id",
        string="Purchase Orders",
        readonly=True,
    )
    purchase_order_count = fields.Integer(
        string="Jumlah PO",
        compute="_compute_purchase_order_count",
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("to_approve_l1", "Menunggu Approval L1"),
            ("to_approve_l2", "Menunggu Approval L2"),
            ("approved", "Disetujui"),
            ("po_created", "PO Dibuat"),
            ("rejected", "Ditolak"),
            ("cancelled", "Dibatalkan"),
        ],
        string="Status",
        default="draft",
        required=True,
        tracking=True,
        copy=False,
    )

    @api.depends("line_ids.subtotal")
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = sum(rec.line_ids.mapped("subtotal"))

    @api.depends("purchase_order_ids")
    def _compute_purchase_order_count(self):
        for rec in self:
            rec.purchase_order_count = len(rec.purchase_order_ids)

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = seq.next_by_code("corp.purchase.request") or _("New")
        return super().create(vals_list)

    _DRAFT_LOCKED_FIELDS = {
        "requester_id",
        "cost_center_id",
        "company_id",
        "date_request",
        "date_required",
        "priority",
        "justification",
        "line_ids",
    }

    def write(self, vals):
        if not self.env.su and self._DRAFT_LOCKED_FIELDS.intersection(vals):
            for rec in self:
                if rec.state != "draft":
                    raise UserError(_("Dokumen PR hanya dapat diubah saat berstatus Draft."))
        return super().write(vals)

    def unlink(self):
        for rec in self:
            if rec.state not in ("draft", "cancelled"):
                raise UserError(_("Hanya PR berstatus Draft atau Dibatalkan yang dapat dihapus."))
        return super().unlink()

    def _check_cost_center_budget(self):
        self.ensure_one()
        cc = self.cost_center_id
        if not cc or cc.budget_limit <= 0:
            return False, 0.0
        ref_date = self.date_request or fields.Date.context_today(self)
        month_start = date_utils.start_of(ref_date, "month")
        month_end = date_utils.end_of(ref_date, "month")
        other_prs = self.search(
            [
                ("id", "!=", self.id),
                ("cost_center_id", "=", cc.id),
                ("company_id", "=", self.company_id.id),
                ("date_request", ">=", month_start),
                ("date_request", "<=", month_end),
                ("state", "in", ("to_approve_l1", "to_approve_l2", "approved", "po_created")),
            ]
        )
        projected = sum(other_prs.mapped("amount_total")) + self.amount_total
        return projected > cc.budget_limit, projected

    def action_submit(self):
        threshold = float(
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("corp_base.pr_level2_threshold", default="10000000")
        )
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.requester_id != self.env.user and not is_manager:
                raise AccessError(_("Hanya pemohon atau Manager yang dapat mengajukan PR ini."))
            if rec.state != "draft":
                raise UserError(_("Hanya dokumen Draft yang bisa diajukan."))
            if not rec.line_ids:
                raise UserError(_("Harap isi minimal satu baris barang/jasa sebelum mengajukan PR."))

            rule = rec._get_corp_approval_rule("purchase_request", amount=rec.amount_total)
            vals = {"state": "to_approve_l1", "rejection_reason": False}
            if rule:
                vals.update(
                    {
                        "approval_rule_id": rule.id,
                        "approver_level1_id": rule.approver_level1_id.id,
                        "require_level2": rule.require_level2,
                        "approver_level2_id": rule.approver_level2_id.id if rule.require_level2 else False,
                    }
                )
            else:
                vals.update(
                    {
                        "approval_rule_id": False,
                        "approver_level1_id": rec.cost_center_id.manager_id.id or False,
                        "require_level2": rec.amount_total > threshold,
                        "approver_level2_id": False,
                    }
                )
            rec.write(vals)
            budget_exceeded, projected = rec._check_cost_center_budget()
            audit_notes = f"Estimasi total: {rec.amount_total}"
            if budget_exceeded:
                warning_msg = _(
                    "Peringatan Anggaran: Proyeksi pengeluaran bulan ini untuk Cost Center %s "
                    "(%s) melebihi batas anggaran bulanan (%s).",
                    rec.cost_center_id.display_name,
                    projected,
                    rec.cost_center_id.budget_limit,
                )
                rec.message_post(body=warning_msg)
                audit_notes += f" | MELEBIHI ANGGARAN ({projected} > {rec.cost_center_id.budget_limit})"
            if rec.approver_level1_id:
                rec.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=rec.approver_level1_id.id,
                    summary=_("Review Approval Level 1: %s", rec.name),
                )
            rec._log_corp_audit("submit", notes=audit_notes)

    def _check_approver_access(self, level):
        self.ensure_one()
        user = self.env.user
        is_admin = user.has_group("corp_base.group_corp_admin")
        if is_admin:
            return
        if level == 1:
            if self.approver_level1_id and self.approver_level1_id != user:
                if not user.has_group("corp_base.group_corp_manager"):
                    raise AccessError(_("Anda bukan Approver Level 1 yang ditunjuk untuk dokumen ini."))
            elif not user.has_group("corp_base.group_corp_approver"):
                raise AccessError(_("Anda tidak memiliki hak akses Approval Level 1."))
        elif level == 2:
            if self.approver_level2_id and self.approver_level2_id != user:
                raise AccessError(_("Anda bukan Approver Level 2 yang ditunjuk untuk dokumen ini."))
            if not user.has_group("corp_base.group_corp_manager"):
                raise AccessError(_("Anda tidak memiliki hak akses Approval Level 2."))

    def action_approve_l1(self):
        for rec in self:
            if rec.state != "to_approve_l1":
                raise UserError(_("Dokumen tidak berada pada tahap Approval Level 1."))
            rec._check_approver_access(level=1)
            next_state = "to_approve_l2" if rec.require_level2 else "approved"
            rec.write(
                {
                    "state": next_state,
                    "approved_l1_by": self.env.user.id,
                    "approved_l1_date": fields.Datetime.now(),
                }
            )
            rec._close_corp_activities(feedback=_("Disetujui Level 1 oleh %s", self.env.user.name))
            if next_state == "to_approve_l2" and rec.approver_level2_id:
                rec.activity_schedule(
                    "mail.mail_activity_data_todo",
                    user_id=rec.approver_level2_id.id,
                    summary=_("Review Approval Level 2: %s", rec.name),
                )
            rec._log_corp_audit("approve_l1", notes=f"Lanjut ke status: {next_state}")

    def action_approve_l2(self):
        for rec in self:
            if rec.state != "to_approve_l2":
                raise UserError(_("Dokumen tidak berada pada tahap Approval Level 2."))
            rec._check_approver_access(level=2)
            rec.write(
                {
                    "state": "approved",
                    "approved_l2_by": self.env.user.id,
                    "approved_l2_date": fields.Datetime.now(),
                }
            )
            rec._close_corp_activities(feedback=_("Disetujui final Level 2 oleh %s", self.env.user.name))
            rec._log_corp_audit("approve_l2", notes="Disetujui final oleh Level 2.")

    def action_open_reject_wizard(self):
        self.ensure_one()
        if self.state not in ("to_approve_l1", "to_approve_l2"):
            raise UserError(_("Hanya PR yang menunggu approval yang dapat ditolak."))
        level = 1 if self.state == "to_approve_l1" else 2
        self._check_approver_access(level=level)
        return {
            "name": _("Tolak Purchase Request"),
            "type": "ir.actions.act_window",
            "res_model": "corp.pr.reject.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_request_id": self.id},
        }

    def action_open_create_po_wizard(self):
        self.ensure_one()
        self._check_corp_group(
            "corp_base.group_corp_approver",
            _("Anda tidak memiliki hak akses untuk mengonversi PR menjadi Purchase Order."),
        )
        if self.state != "approved":
            raise UserError(_("Hanya PR yang sudah disetujui yang dapat dikonversi menjadi PO."))
        return {
            "name": _("Buat Purchase Order (RFQ)"),
            "type": "ir.actions.act_window",
            "res_model": "corp.pr.create.po.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_request_id": self.id},
        }

    def action_cancel(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.state == "po_created":
                raise UserError(_("PR yang sudah dibuatkan PO tidak dapat dibatalkan langsung."))
            if rec.state == "approved" and not is_manager:
                raise AccessError(_("Hanya Manager/Admin yang dapat membatalkan PR yang sudah disetujui."))
            if rec.requester_id != self.env.user and not is_manager:
                raise AccessError(_("Anda tidak memiliki hak akses untuk membatalkan PR ini."))
            rec.write({"state": "cancelled"})
            rec._close_corp_activities(feedback=_("PR dibatalkan oleh %s", self.env.user.name))
            rec._log_corp_audit("cancel", notes="Purchase Request dibatalkan.")

    def action_reset_draft(self):
        is_manager = self.env.user.has_group("corp_base.group_corp_manager")
        for rec in self:
            if rec.requester_id != self.env.user and not is_manager:
                raise AccessError(_("Hanya pemohon atau Manager yang dapat mengembalikan PR ke Draft."))
            if rec.state not in ("rejected", "cancelled"):
                raise UserError(_("Hanya PR yang ditolak atau dibatalkan yang bisa dikembalikan ke Draft."))
            rec.write(
                {
                    "state": "draft",
                    "approval_rule_id": False,
                    "approver_level1_id": False,
                    "require_level2": False,
                    "approver_level2_id": False,
                    "rejection_reason": False,
                    "approved_l1_by": False,
                    "approved_l1_date": False,
                    "approved_l2_by": False,
                    "approved_l2_date": False,
                }
            )
            rec._log_corp_audit("other", summary=f"PR dikembalikan ke Draft: {rec.name}")

    def action_view_purchase_orders(self):
        self.ensure_one()
        return {
            "name": _("Purchase Orders"),
            "type": "ir.actions.act_window",
            "res_model": "purchase.order",
            "view_mode": "list,form",
            "domain": [("corp_pr_id", "=", self.id)],
            "context": {"default_corp_pr_id": self.id},
        }


class CorpPurchaseRequestLine(models.Model):
    _name = "corp.purchase.request.line"
    _description = "Corporate Purchase Request Line"

    request_id = fields.Many2one(
        "corp.purchase.request",
        string="Purchase Request",
        required=True,
        ondelete="cascade",
        index=True,
    )
    product_id = fields.Many2one(
        "product.product",
        string="Produk / Jasa",
        required=True,
        domain=[("purchase_ok", "=", True)],
    )
    name = fields.Char(string="Deskripsi", required=True)
    quantity = fields.Float(string="Qty", default=1.0, required=True)
    uom_id = fields.Many2one("uom.uom", string="Satuan", required=True)
    estimated_unit_price = fields.Monetary(
        string="Estimasi Harga Satuan",
        currency_field="currency_id",
        default=0.0,
    )
    subtotal = fields.Monetary(
        string="Subtotal",
        currency_field="currency_id",
        compute="_compute_subtotal",
        store=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="request_id.currency_id",
        store=True,
        readonly=True,
    )

    @api.onchange("product_id")
    def _onchange_product_id(self):
        for line in self:
            if line.product_id:
                line.name = line.product_id.display_name
                line.uom_id = line.product_id.uom_po_id or line.product_id.uom_id
                line.estimated_unit_price = line.product_id.standard_price

    @api.depends("quantity", "estimated_unit_price")
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.quantity * line.estimated_unit_price

    @api.constrains("quantity", "estimated_unit_price")
    def _check_positive_values(self):
        for line in self:
            if line.quantity <= 0:
                raise ValidationError(_("Quantity harus lebih besar dari 0."))
            if line.estimated_unit_price < 0:
                raise ValidationError(_("Estimasi harga tidak boleh negatif."))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            pr_model = self.env["corp.purchase.request"]
            for vals in vals_list:
                req_id = vals.get("request_id")
                if req_id and pr_model.browse(req_id).state != "draft":
                    raise UserError(_("Baris barang hanya dapat ditambahkan saat PR berstatus Draft."))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            for line in self:
                if line.request_id.state != "draft":
                    raise UserError(_("Baris barang hanya dapat diubah saat PR berstatus Draft."))
        return super().write(vals)

    def unlink(self):
        if not self.env.su:
            for line in self:
                if line.request_id.state != "draft":
                    raise UserError(_("Baris barang hanya dapat dihapus saat PR berstatus Draft."))
        return super().unlink()
