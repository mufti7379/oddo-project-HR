# `corp_purchase_request` — Corporate Purchase Request

Modul pengajuan pembelian internal (PR) dengan alur approval bertingkat dan konversi otomatis menjadi Purchase Order (RFQ).

## Dependensi
- `corp_base`
- `purchase`
- `product`

## Fitur Utama
1. **Dokumen Purchase Request (`corp.purchase.request`)**
   - Penomoran otomatis `PR/YYYY/XXXXX`.
   - Terhubung ke `corp.cost.center`, daftar item produk (`corp.purchase.request.line`), prioritas, dan alasan bisnis.
2. **Approval Bertingkat**
   - Status: `Draft -> Menunggu Approval L1 -> Menunggu Approval L2 -> Disetujui -> PO Dibuat` (serta `Ditolak` & `Dibatalkan`).
   - Penentuan approver otomatis membaca **Approval Matrix** (`corp.approval.rule`) atau fallback ke parameter ambang batas di `corp_base`.
   - Penjadwalan otomatis `mail.activity` ke approver terkait.
3. **Wizard Penolakan (`corp.pr.reject.wizard`)**
   - Wajib mengisi alasan penolakan yang tercatat di form PR, Chatter, dan `corp.audit.log`.
4. **Wizard Konversi ke PO (`corp.pr.create.po.wizard`)**
   - Memilih Vendor dan tanggal order untuk langsung membuat `purchase.order` (RFQ) yang tertaut ke PR (`corp_pr_id`) beserta Cost Center-nya.
   - Smart button **Purchase Orders** di form PR untuk melihat seluruh PO hasil konversi.

## Menu
- `Corporate Suite -> Pengadaan (PR) -> Purchase Request`
- `Corporate Suite -> Pengadaan (PR) -> Antrean Approval PR`
