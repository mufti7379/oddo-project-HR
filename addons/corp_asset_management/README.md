# `corp_asset_management` — Corporate Asset Management

Modul pengelolaan inventaris aset perusahaan, serah terima/peminjaman ke karyawan, serta pencatatan dan jadwal maintenance berkala.

## Dependensi
- `corp_base`
- `hr`

## Fitur Utama
1. **Kategori Aset (`corp.asset.category`)**
   - Mengatur umur ekonomis (tahun) dan interval maintenance otomatis (hari).
   - Data bawaan: `IT-LPT`, `IT-NET`, `OFF-EQP`, `VEH-OPS`.
2. **Inventaris Aset (`corp.asset`)**
   - Penomoran otomatis `AST/YYYY/XXXXX`.
   - Tampilan **List**, **Kanban** (format Odoo 18 `<t t-name="card">`), dan **Form** dengan smart button Peminjaman & Maintenance.
   - Pelacakan nomor seri, lokasi, Cost Center, nilai perolehan, akhir garansi, kondisi, dan pemegang aktif.
3. **Serah Terima / Peminjaman (`corp.asset.assignment`)**
   - Penomoran otomatis `ASN/YYYY/XXXXX`.
   - Alur `Draft -> Sedang Dipinjam -> Dikembalikan`: otomatis memperbarui status aset, pemegang saat ini (`hr.employee`), dan kondisi aset saat dikembalikan.
4. **Maintenance & Cron Pengingat (`corp.asset.maintenance`)**
   - Penomoran otomatis `MNT/YYYY/XXXXX`.
   - Tipe: Preventif, Korektif, Upgrade. Saat selesai, otomatis menghitung `next_maintenance_date` berdasarkan interval kategori.
   - Scheduled Action harian (`_cron_check_maintenance_due`) untuk membuat aktivitas pengingat 7 hari sebelum jatuh tempo maintenance.

## Menu
- `Corporate Suite -> Manajemen Aset -> Daftar Aset`
- `Corporate Suite -> Manajemen Aset -> Peminjaman / Serah Terima`
- `Corporate Suite -> Manajemen Aset -> Maintenance & Perbaikan`
- `Corporate Suite -> Manajemen Aset -> Kategori Aset`
