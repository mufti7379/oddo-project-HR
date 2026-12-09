# `corp_base` — Corporate Base Suite

Modul fondasi bersama (*core module*) untuk seluruh modul internal perusahaan pada Odoo 18 Community.

## Dependensi
- `base`
- `mail`

## Fitur Utama
1. **Struktur Hak Akses (`Corporate Suite`)**
   - `corp_base.group_corp_user`: Akses dasar karyawan.
   - `corp_base.group_corp_approver`: Supervisor / Approver Level 1.
   - `corp_base.group_corp_manager`: Manager / Head of Department / Approver Level 2.
   - `corp_base.group_corp_admin`: Administrator penuh konfigurasi suite.
2. **Cost Center (`corp.cost.center`)**
   - Master unit/departemen dengan kode unik per perusahaan, penanggung jawab, dan batas anggaran bulanan.
   - Data bawaan: `CC-IT`, `CC-OPS`, `CC-HR`, `CC-FIN`.
3. **Approval Matrix (`corp.approval.rule`)**
   - Aturan approval dinamis berdasarkan `document_type` dan rentang nominal (`min_amount` – `max_amount`), mendukung 1 atau 2 level approval.
4. **Audit Log Terpusat (`corp.audit.log`)**
   - Mencatat aksi penting (`submit`, `approve_l1`, `approve_l2`, `reject`, `cancel`, `convert`, `assign`, `maintenance`) beserta pengguna, waktu, model, dan nomor dokumen.
5. **Reusable Mixin (`corp.approval.mixin`)**
   - Menyediakan helper `_log_corp_audit()` dan `_get_corp_approval_rule()` untuk seluruh modul turunan.
6. **Pengaturan Global (`Settings -> Corporate Suite`)**
   - Aktif/nonaktifkan Audit Log, ambang batas default Approval L2 PR, dan tarif lembur default per jam.

## Menu
- `Corporate Suite -> Konfigurasi -> Cost Center`
- `Corporate Suite -> Konfigurasi -> Approval Matrix`
- `Corporate Suite -> Konfigurasi -> Audit Log`
- `Settings -> Corporate Suite`
