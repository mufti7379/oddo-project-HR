# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    corp_enable_audit_log = fields.Boolean(
        string="Aktifkan Corporate Audit Log",
        config_parameter="corp_base.enable_audit_log",
        default=True,
    )
    corp_pr_level2_threshold = fields.Float(
        string="Batas Default Approval Level 2 PR",
        config_parameter="corp_base.pr_level2_threshold",
        default=10000000.0,
        help="Ambang batas nilai PR default jika belum ada Approval Rule yang cocok.",
    )
    corp_overtime_hourly_rate = fields.Float(
        string="Tarif Default Lembur per Jam",
        config_parameter="corp_base.overtime_hourly_rate",
        default=50000.0,
        help="Tarif default per jam untuk kalkulasi lembur karyawan.",
    )
