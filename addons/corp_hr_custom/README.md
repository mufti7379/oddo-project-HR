# `corp_hr_custom` — Corporate HR Custom (Cuti, Lembur & Slip)

Modul HR ringan untuk pengelolaan pengajuan cuti, perhitungan lembur otomatis, dan slip ringkasan bulanan karyawan dengan ekspor PDF.

## Dependensi
- `corp_base`
- `hr`

## Fitur Utama
1. **Pengajuan Cuti (`corp.hr.leave.request`)**
   - Penomoran otomatis `CUTI/YYYY/XXXXX`.
   - Jenis cuti: Tahunan, Sakit, Izin Khusus, dan Cuti Tanpa Gaji (*Unpaid*).
   - Perhitungan durasi hari otomatis, validasi tanggal, dan alur approval atasan.
2. **Pengajuan Lembur (`corp.hr.overtime`)**
   - Penomoran otomatis `OT/YYYY/XXXXX`.
   - Perhitungan tunjangan otomatis:
     - Hari Kerja: `jam × tarif dasar × 1.5`
     - Hari Libur / Akhir Pekan: `jam × tarif dasar × 2.0`
   - Tarif dasar default diambil dari pengaturan `corp_base.overtime_hourly_rate`.
3. **Slip Ringkasan Bulanan & PDF Report (`corp.hr.monthly.slip`)**
   - Penomoran otomatis `SLIP/YYYY/XXXXX`.
   - Tombol **Hitung Lembur & Cuti** menarik otomatis total jam/nominal lembur dan hari cuti yang telah disetujui dalam periode slip.
   - Menghitung **Take Home Pay** (`Gaji Pokok + Tunjangan Tetap + Lembur - Potongan`).
   - Dilengkapi cetak PDF QWeb (**Print -> Slip Ringkasan Karyawan**).

## Menu
- `Corporate Suite -> HR & Lembur -> Pengajuan Cuti`
- `Corporate Suite -> HR & Lembur -> Pengajuan Lembur`
- `Corporate Suite -> HR & Lembur -> Slip Ringkasan Bulanan`
