# -*- coding: utf-8 -*-
{
    "name": "Corporate HR Custom (Cuti, Lembur & Slip)",
    "version": "18.0.1.0.0",
    "category": "Human Resources",
    "summary": "Pengajuan Cuti, Lembur dengan kalkulasi tunjangan otomatis, dan Slip Ringkasan Bulanan PDF",
    "description": """
Corporate HR Custom (Odoo 18)
=============================
Modul HR ringan khusus kebutuhan perusahaan internal:
- Pengajuan Cuti (Tahunan, Sakit, Izin Khusus, Unpaid) dengan approval manager
- Pengajuan Lembur dengan kalkulasi otomatis multiplier Hari Kerja (1.5x) / Libur (2.0x)
- Slip / Ringkasan Gaji & Lembur Bulanan sederhana dengan auto-hitung lembur & cuti disetujui
- Cetak PDF Slip Ringkasan Karyawan (QWeb Report)
    """,
    "author": "Internal IT Team",
    "license": "LGPL-3",
    "depends": ["corp_base", "hr"],
    "data": [
        "security/hr_custom_security.xml",
        "security/ir.model.access.csv",
        "data/hr_sequence_data.xml",
        "report/hr_monthly_slip_report.xml",
        "views/hr_leave_request_views.xml",
        "views/hr_overtime_views.xml",
        "views/hr_monthly_slip_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
