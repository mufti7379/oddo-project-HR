# -*- coding: utf-8 -*-
{
    "name": "Corporate Purchase Request",
    "version": "18.0.1.0.0",
    "category": "Inventory/Purchase",
    "summary": "Pengajuan Pembelian (PR) dengan approval bertingkat dan konversi otomatis ke Purchase Order (RFQ)",
    "description": """
Corporate Purchase Request (Odoo 18)
====================================
Modul pengajuan pembelian internal perusahaan:
- Penomoran dokumen otomatis (PR/YYYY/XXXXX)
- Integrasi Cost Center & Approval Matrix dari corp_base
- Approval bertingkat (Level 1 Supervisor/Manager & Level 2 Direksi/Finance)
- Wizard Penolakan dengan alasan wajib tercatat di Chatter & Audit Log
- Wizard Konversi PR menjadi Purchase Order (RFQ) terintegrasi modul Purchase
    """,
    "author": "Internal IT Team",
    "license": "LGPL-3",
    "depends": ["corp_base", "purchase", "product"],
    "data": [
        "security/pr_security.xml",
        "security/ir.model.access.csv",
        "data/ir_sequence_data.xml",
        "wizard/pr_reject_wizard_views.xml",
        "wizard/pr_create_po_wizard_views.xml",
        "views/purchase_request_views.xml",
        "views/purchase_order_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
