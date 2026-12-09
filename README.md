# Odoo 18 Corporate Suite — Multi-Module Enterprise Project

Project **Odoo 18 Community** berarsitektur **multi-modul** untuk kebutuhan internal perusahaan, dioptimalkan khusus untuk lingkungan development menggunakan **Docker di MX Linux** dengan spesifikasi **Intel Core i5-4300U (2C/4T) dan RAM 8GB**.

---

## Arsitektur Multi-Modul

```text
corp_base (depends: base, mail)
├── corp_purchase_request (depends: corp_base, purchase, product)
├── corp_asset_management (depends: corp_base, hr)
└── corp_hr_custom        (depends: corp_base, hr)
```

| Modul | Deskripsi Singkat | Dokumentasi |
|---|---|---|
| `corp_base` | Fondasi perusahaan: Role/Security, Cost Center, Approval Matrix, Audit Log, Settings | [addons/corp_base/README.md](addons/corp_base/README.md) |
| `corp_purchase_request` | Pengajuan Pembelian (PR) dengan approval bertingkat & konversi ke Purchase Order (RFQ) | [addons/corp_purchase_request/README.md](addons/corp_purchase_request/README.md) |
| `corp_asset_management` | Inventaris aset, Kanban/List, peminjaman karyawan, maintenance & cron pengingat | [addons/corp_asset_management/README.md](addons/corp_asset_management/README.md) |
| `corp_hr_custom` | Pengajuan cuti, lembur otomatis (1.5x/2.0x), slip ringkasan bulanan & cetak PDF | [addons/corp_hr_custom/README.md](addons/corp_hr_custom/README.md) |

---

## Optimasi Khusus MX Linux (i5-4300U & RAM 8GB)

| Komponen | Konfigurasi Hemat Resource | Estimasi RAM Aktif |
|---|---|---|
| **Odoo 18 (`odoo`)** | `workers = 0` (threaded dev mode), `max_cron_threads = 1`, `mem_limit: 2048m`, `cpus: 2.5` | ~450 – 650 MB |
| **PostgreSQL 16 Alpine (`db`)** | `shared_buffers=256MB`, `effective_cache_size=768MB`, `work_mem=8MB`, `mem_limit: 1024m` | ~150 – 250 MB |
| **Adminer (`adminer`)** | Menggunakan Docker Compose `profiles: ["tools"]` (mati secara default) | 0 MB (saat off) / ~40 MB (saat on) |
| **Cloudflare Tunnel (`cloudflared`)** | Menggunakan Docker Compose `profiles: ["tunnel"]` (mati secara default) | 0 MB (saat off) / ~30 MB (saat on) |

Total penggunaan RAM normal sekitar **600 – 900 MB**, sehingga tersisa ruang luas untuk MX Linux (XFCE/Fluxbox), browser, dan code editor (VS Code / Neovim).

---

## Persiapan di MX Linux

### 1. Instalasi & Menjalankan Docker di MX Linux
Jika Docker belum terpasang di MX Linux (berbasis Debian):
```bash
sudo apt update
sudo apt install -y docker.io docker-compose-plugin make
```

MX Linux secara default menggunakan **SysVinit** (bukan `systemd`):
```bash
# Cek status & jalankan Docker di MX Linux (SysVinit)
sudo service docker status
sudo service docker start

# Tambahkan user ke grup docker agar tidak perlu sudo terus-menerus
sudo usermod -aG docker $USER
# Lalu logout dan login kembali
```
*(Jika Anda boot MX Linux menggunakan mode systemd, gunakan `sudo systemctl enable --now docker`.)*

### 2. Naikkan `inotify` Watch Limit (Untuk `--dev=reload`)
Agar auto-reload file Python/XML berjalan lancar saat development:
```bash
echo "fs.inotify.max_user_watches=524288" | sudo tee -a /etc/sysctl.conf
sudo sysctl -p
```

### 3. (Disarankan untuk RAM 8GB) Aktifkan ZRAM
Di MX Linux, paket `zram-tools` sangat membantu mencegah lag saat membuka browser + editor + Docker bersamaan:
```bash
sudo apt update && sudo apt install -y zram-tools
```

---

## Cara Menjalankan Project

### 1. Setup awal & jalankan container
```bash
chmod +x scripts/dev.sh
make setup        # atau: ./scripts/dev.sh setup
make up           # atau: ./scripts/dev.sh up
```

### 2. Inisialisasi Database & Install 4 Modul Custom Sekaligus
```bash
make init-db      # atau: ./scripts/dev.sh init-db
```
Setelah selesai, buka browser ke:
- **Odoo 18**: `http://localhost:8069`
  - Database default: `corp_dev`
  - Login awal: email `admin`, password `admin` *(segera ubah setelah login pertama)*.

### 3. Menjalankan Adminer (Saat Perlu Inspeksi DB Saja)
```bash
make tools-up     # Buka http://localhost:8080 (Server: db, User: odoo)
make tools-down   # Matikan kembali untuk menghemat RAM
```

### 4. Akses Publik via Cloudflare Tunnel
Project ini sudah menyediakan service `cloudflared` (profile `tunnel`) dan konfigurasi khusus publik `config/odoo.tunnel.conf` (`proxy_mode = True`, `list_db = False`).

1. **Buat Tunnel di Cloudflare Zero Trust Dashboard**:
   - Masuk ke **Networks -> Tunnels -> Create a tunnel (Cloudflared)**.
   - Salin **Tunnel Token** ke file `.env` pada variabel `CLOUDFLARE_TUNNEL_TOKEN`.
   - Pada tab **Public Hostname**, tambahkan domain Anda (misal `erp.domainanda.com`) dengan target:
     - **Service Type**: `HTTP`
     - **URL**: `odoo:8069`
   - *(Opsional jika nanti mengubah `workers > 0`: tambahkan 1 route lagi dengan Path `websocket` -> `http://odoo:8072`.)*
2. **Checklist Keamanan Wajib Sebelum Publik**:
   - Ubah password login user `admin` di dalam Odoo.
   - Ganti `admin_passwd` di `config/odoo.tunnel.conf` dan `POSTGRES_PASSWORD` di `.env`.
   - *(Disarankan)* Aktifkan **Cloudflare Access** (misal login OTP email kantor) jika hanya untuk akses internal/demo.
3. **Nyalakan / Matikan Tunnel**:
   ```bash
   make tunnel-up      # atau: ./scripts/dev.sh tunnel-up
   make tunnel-logs    # cek status koneksi tunnel
   make tunnel-down    # matikan tunnel & kembali ke config/odoo.conf lokal
   ```

---

## Skenario Uji Cepat Setelah Install

1. **Konfigurasi Dasar**: Buka `Corporate Suite -> Konfigurasi -> Cost Center` & `Approval Matrix` (data awal sudah terisi otomatis).
2. **Alur Purchase Request**: Buat produk di modul Purchase/Inventory, buat PR baru di `Corporate Suite -> Pengadaan (PR) -> Purchase Request`, klik **Ajukan (Submit)** -> **Approve** -> **Buat Purchase Order**.
3. **Alur Manajemen Aset**: Buka `Corporate Suite -> Manajemen Aset -> Daftar Aset`, buat 1 aset baru, lalu lakukan **Peminjaman / Serah Terima** ke karyawan dan catat **Maintenance**.
4. **Alur HR & Slip PDF**: Buat data karyawan di modul `Employees` (`hr`), ajukan **Cuti** & **Lembur** lalu setujui, kemudian buat **Slip Ringkasan Bulanan**, klik **Hitung Lembur & Cuti**, dan cetak PDF lewat tombol **Print**.
5. **Cek Audit Log**: Buka `Corporate Suite -> Konfigurasi -> Audit Log` untuk melihat seluruh rekam jejak transaksi di atas.

---

## Referensi Perintah Development

| Perintah (`make`) | Alternatif (`./scripts/dev.sh`) | Fungsi |
|---|---|---|
| `make setup` | `./scripts/dev.sh setup` | Salin `.env.example` ke `.env` & buat folder `backups/` |
| `make up` | `./scripts/dev.sh up` | Jalankan container Odoo 18 + PostgreSQL 16 |
| `make down` | `./scripts/dev.sh down` | Hentikan seluruh container |
| `make init-db` | `./scripts/dev.sh init-db` | Buat DB `corp_dev` & install seluruh 4 modul custom |
| `make upgrade MODULE=<nama>` | `./scripts/dev.sh upgrade <nama>` | Upgrade 1 modul setelah mengubah field/XML/CSV |
| `make upgrade-all` | `./scripts/dev.sh upgrade` | Upgrade seluruh 4 modul custom |
| `make tools-up` / `tools-down` | `./scripts/dev.sh tools-up` / `tools-down` | Nyalakan / matikan Adminer (port 8080) |
| `make tunnel-up` / `tunnel-down` | `./scripts/dev.sh tunnel-up` / `tunnel-down` | Nyalakan / matikan Cloudflare Tunnel (mode publik aman) |
| `make tunnel-logs` | `./scripts/dev.sh tunnel-logs` | Pantau log koneksi Cloudflare Tunnel |
| `make logs` | `./scripts/dev.sh logs` | Pantau log Odoo realtime |
| `make stats` | `./scripts/dev.sh stats` | Pantau konsumsi RAM & CPU container |
| `make shell` | — | Buka Odoo Python shell (`odoo shell`) |
| `make psql` | — | Masuk ke PostgreSQL CLI |
| `make backup-db` | — | Backup database ke `./backups/` |

---

## Troubleshooting Umum

- **Permission denied pada Docker socket**: Jalankan `sudo usermod -aG docker $USER`, lalu logout & login ulang.
- **Perubahan XML/field belum muncul**: Jalankan `make upgrade MODULE=<nama_modul>` lalu hard refresh browser (`Ctrl+Shift+R`).
- **Port `8069` atau `8080` bentrok**: Ubah nilai `ODOO_PORT` atau `ADMINER_PORT` di file `.env`, lalu jalankan `make down && make up`.
- **Simulasi mode staging (multi-worker)**: Ubah `workers = 2` di `config/odoo.conf` dan hapus argumen `--dev=...` di `docker-compose.yml`.

---

## Struktur Direktori

```text
oddo-project1/
├── .env.example
├── .gitignore
├── Dockerfile
├── Makefile
├── README.md
├── docker-compose.yml
├── config/
│   ├── odoo.conf.example
│   └── odoo.tunnel.conf.example
├── scripts/
│   └── dev.sh
└── addons/
    ├── corp_base/
    │   └── README.md
    ├── corp_purchase_request/
    │   └── README.md
    ├── corp_asset_management/
    │   └── README.md
    └── corp_hr_custom/
        └── README.md
```
