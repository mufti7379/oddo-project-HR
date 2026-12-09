# -*- coding: utf-8 -*-
from odoo import fields, models


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    corp_pr_id = fields.Many2one(
        "corp.purchase.request",
        string="Sumber Purchase Request",
        readonly=True,
        copy=False,
        index=True,
    )
    cost_center_id = fields.Many2one(
        "corp.cost.center",
        string="Cost Center",
        tracking=True,
    )
