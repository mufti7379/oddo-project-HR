# -*- coding: utf-8 -*-
{
    "name": "Corporate Base Suite",
    "version": "18.0.1.0.0",
    "category": "Administration",
    "summary": "Fondasi multi-modul perusahaan: Cost Center, Approval Matrix, Audit Log, dan Konfigurasi",
    "description": """
Corporate Base Suite (Odoo 18)
==============================
Modul inti yang menyediakan fondasi bersama untuk seluruh modul perusahaan:
- Grup keamanan terstruktur (User, Approver, Manager, Admin)
- Master Cost Center / Departemen dengan batas anggaran
- Approval Matrix bertingkat yang dapat dikonfigurasi
- Audit Log terpusat untuk aksi bisnis penting
- Mixin reusable (corp.approval.mixin) untuk modul turunan
    """,
    "author": "Internal IT Team",
    "license": "LGPL-3",
    "depends": ["base", "mail"],
    "data": [
        "security/corp_security.xml",
        "security/ir.model.access.csv",
        "data/corp_base_data.xml",
        "views/corp_menus.xml",
        "views/corp_cost_center_views.xml",
        "views/corp_approval_rule_views.xml",
        "views/corp_audit_log_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
