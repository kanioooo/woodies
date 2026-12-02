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
3. Tanpa konfigurasi database online, aplikasi memakai SQLite lokal. Penyimpanan lokal Community Cloud bisa hilang saat restart.
   Untuk penyimpanan permanen, siapkan Supabase seperti petunjuk di bawah.

## Penyimpanan permanen dengan Supabase (opsional)

1. Buat proyek Supabase, lalu jalankan SQL berikut di SQL Editor:

   ```sql
   create table public.woodies_data (
     table_name text primary key,
     data jsonb not null
   );
   ```

2. Salin Project URL dan `service_role` key dari Project Settings > API. Jangan masukkan key ke kode atau repositori.
3. Di Streamlit Community Cloud, buka App > Settings > Secrets dan tambahkan:

   ```toml
   SUPABASE_URL = "https://PROJECT_REF.supabase.co"
   SUPABASE_KEY = "service_role_key"
   ```

   Key hanya digunakan oleh server aplikasi. Jangan gunakan key ini di browser atau membagikannya.
4. Restart aplikasi. Data tabel akan dimuat dan disimpan melalui Supabase. Jika kedua secret tidak diisi,
   aplikasi otomatis memakai SQLite. Jika konfigurasi Supabase ada tetapi koneksi gagal, aplikasi menampilkan error
   dan tidak diam-diam menulis ke penyimpanan yang berbeda.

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
app.py            halaman Streamlit dan navigasi
core/db.py        penyimpanan SQLite/Supabase dan data awal
core/models.py    model LP, Goal Programming, Transportasi
core/pipeline.py  penyambung tiga metode, simulasi
core/io.py        import/export Excel, JSON, PDF, validasi
.streamlit/       tema tampilan (config.toml)
tests/            uji hasil terhadap angka Bab 3
```
