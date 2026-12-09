# -*- coding: utf-8 -*-
from odoo import fields, models


class CorpAssetCategory(models.Model):
    _name = "corp.asset.category"
    _description = "Kategori Aset Perusahaan"
    _order = "code, name"

    name = fields.Char(string="Nama Kategori", required=True)
    code = fields.Char(string="Kode Kategori", required=True)
    depreciation_years = fields.Integer(string="Umur Ekonomis (Tahun)", default=3)
    maintenance_interval_days = fields.Integer(
        string="Interval Maintenance (Hari)",
        default=90,
        help="Digunakan untuk menghitung tanggal maintenance berikutnya secara otomatis.",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Perusahaan",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    description = fields.Text(string="Keterangan")

    _sql_constraints = [
        (
            "asset_cat_code_company_uniq",
            "unique(code, company_id)",
            "Kode kategori aset harus unik per perusahaan.",
        ),
    ]
