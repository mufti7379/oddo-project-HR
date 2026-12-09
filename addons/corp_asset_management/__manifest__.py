# -*- coding: utf-8 -*-
{
    "name": "Corporate Asset Management",
    "version": "18.0.1.0.0",
    "category": "Operations/Assets",
    "summary": "Manajemen Inventaris Aset Perusahaan, Peminjaman Karyawan, dan Jadwal Maintenance",
    "description": """
Corporate Asset Management (Odoo 18)
====================================
Modul pengelolaan aset fisik dan IT internal perusahaan:
- Master Kategori Aset & Interval Maintenance berkala
- Inventaris Aset dengan Nomor Seri, Nilai Perolehan, Masa Garansi, dan Cost Center
- Serah Terima & Pengembalian Aset ke Karyawan (terintegrasi HR)
- Pencatatan Maintenance Preventif/Korektif dengan update otomatis jadwal berikutnya
- Cron otomatis pengingat jadwal maintenance aset
    """,
    "author": "Internal IT Team",
    "license": "LGPL-3",
    "depends": ["corp_base", "hr"],
    "data": [
        "security/asset_security.xml",
        "security/ir.model.access.csv",
        "data/asset_data.xml",
        "views/corp_asset_category_views.xml",
        "views/corp_asset_views.xml",
        "views/corp_asset_assignment_views.xml",
        "views/corp_asset_maintenance_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
