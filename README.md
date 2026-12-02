# Sistem Pendukung Keputusan Usaha Mebel

Aplikasi web (Streamlit) yang menyambungkan tiga metode riset operasi dalam satu alur:

1. **Linear Programming**: keuntungan maksimum dan harga bayangan sumber daya.
2. **Goal Programming (preemptive)**: produksi yang menyeimbangkan sasaran menurut prioritas.
3. **Transportasi**: NWC, Least Cost, VAM, dan solusi optimum. Total unit hasil Goal Programming menjadi total pasokan.

Fitur: CRUD data master (SQLite), import/export Excel dan JSON (format `db_mebel.json`), unduh PDF/Excel/CSV,
ringkasan keuntungan bersih, perbandingan dengan laporan mingguan, dan simulasi "bagaimana jika".
Data awal berasal dari Bab 3 laporan.

## Menjalankan di laptop

```
pip install -r requirements.txt
streamlit run app.py
```

Database `woodies.db` dibuat otomatis saat pertama kali dijalankan.

## Menayangkan online (Streamlit Community Cloud)

1. Push folder ini ke GitHub.
2. Buka share.streamlit.io, login dengan GitHub, pilih repo ini, file utama `app.py`, lalu Deploy.
3. Catatan: penyimpanan file di Streamlit Cloud bersifat sementara. Data hasil edit bisa hilang saat aplikasi restart.
   Gunakan menu **Import & Export** untuk menyimpan cadangan, atau ganti SQLite dengan database online (mis. Supabase).

## Membatasi pengubahan data (opsional)

Agar pengunjung publik hanya bisa melihat dan mengunduh, atur kode admin.
Di Streamlit Cloud: App > Settings > Secrets, lalu isi:

```
ADMIN_PIN = "kode-rahasia-kalian"
```

Tanpa pengaturan ini, semua orang dapat mengubah data. Dengan pengaturan ini, menu Data Master dan
Import hanya bisa diubah setelah kode admin dimasukkan di sidebar.

## Struktur

```
app.py            halaman Streamlit
core/db.py        database SQLite dan data awal
core/models.py    model LP, Goal Programming, Transportasi
core/pipeline.py  penyambung tiga metode, simulasi
core/io.py        import/export Excel, JSON, PDF, validasi
.streamlit/       tema tampilan (config.toml)
tests/            uji hasil terhadap angka Bab 3
```
