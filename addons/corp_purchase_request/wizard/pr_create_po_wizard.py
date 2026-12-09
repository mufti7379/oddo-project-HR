# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import UserError


class CorpPrCreatePoWizard(models.TransientModel):
    _name = "corp.pr.create.po.wizard"
    _description = "Wizard Konversi PR ke Purchase Order"

    request_id = fields.Many2one(
        "corp.purchase.request",
        string="Purchase Request",
        required=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Vendor / Supplier",
        required=True,
        domain=[("supplier_rank", ">=", 0)],
    )
    date_order = fields.Datetime(
        string="Tanggal Order",
        required=True,
        default=fields.Datetime.now,
    )

    def action_create_po(self):
        self.ensure_one()
        pr = self.request_id
        if pr.state != "approved":
            raise UserError(_("Hanya PR yang sudah disetujui yang bisa dikonversi menjadi PO."))

        po_lines = []
        for line in pr.line_ids:
            po_lines.append(
                (
                    0,
                    0,
                    {
                        "product_id": line.product_id.id,
                        "name": line.name,
                        "product_qty": line.quantity,
                        "product_uom": line.uom_id.id,
                        "price_unit": line.estimated_unit_price,
                        "date_planned": fields.Datetime.to_datetime(pr.date_required) if pr.date_required else fields.Datetime.now(),
                    },
                )
            )

        po = self.env["purchase.order"].create(
            {
                "partner_id": self.partner_id.id,
                "date_order": self.date_order,
                "origin": pr.name,
                "company_id": pr.company_id.id,
                "corp_pr_id": pr.id,
                "cost_center_id": pr.cost_center_id.id,
                "order_line": po_lines,
            }
        )

        pr.write({"state": "po_created"})
        pr.message_post(body=_("Purchase Order %s berhasil dibuat untuk vendor %s.", po.name, self.partner_id.name))
        pr._log_corp_audit("convert", notes=f"Dikonversi ke PO {po.name} (Vendor: {self.partner_id.name})")

        return {
            "name": _("Purchase Order"),
            "type": "ir.actions.act_window",
            "res_model": "purchase.order",
            "view_mode": "form",
            "res_id": po.id,
        }
