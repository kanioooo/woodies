"""Penyimpanan data (SQLite) dan data awal dari Bab 3 laporan.

Setiap tabel disimpan utuh dengan pandas (to_sql / read_sql). Antarmuka CRUD
di aplikasi memakai st.data_editor lalu memanggil simpan() untuk menulis ulang tabel.
"""
from __future__ import annotations

import os
import sqlite3

import pandas as pd

DB_PATH = os.environ.get("WOODIES_DB", os.path.join(os.path.dirname(os.path.dirname(__file__)), "woodies.db"))

TABEL = ["pengaturan", "sumber_daya", "produk", "biaya", "sasaran", "workshop", "pasar", "ongkos", "laporan"]


# --------------------------------------------------------------------------
# Data awal (Tabel 1, 3, 10 pada Bab 3)
# --------------------------------------------------------------------------
def data_awal() -> dict[str, pd.DataFrame]:
    sumber = pd.DataFrame({
        "kode": ["kayu", "cat", "vernis", "upah", "listrik"],
        "nama": ["Kayu", "Cat", "Vernis", "Upah tukang", "Listrik"],
        "anggaran": [1_200_000, 150_000, 150_000, 500_000, 100_000],
    })
    produk = pd.DataFrame({
        "kode": ["x1", "x2", "x3", "x4", "x5"],
        "nama": ["Nampan hotel", "Tatakan gelas", "Nampan saji", "Wadah sushi", "Tempat perhiasan"],
        "keuntungan": [80_000, 45_000, 90_000, 102_500, 115_000],
    })
    biaya = pd.DataFrame({
        "kode_produk": ["x1", "x2", "x3", "x4", "x5"],
        "kayu": [36_000, 3_500, 9_000, 22_500, 18_000],
        "cat": [2_000, 1_000, 3_000, 5_000, 1_000],
        "vernis": [3_000, 1_000, 5_000, 1_000, 2_500],
        "upah": [9_500, 12_000, 6_500, 9_500, 5_500],
        "listrik": [1_000, 1_000, 2_000, 1_000, 5_000],
    })
    sasaran = pd.DataFrame({
        "prioritas": [1, 2, 3, 4],
        "nama": ["Keuntungan mingguan", "Biaya kayu", "Biaya listrik", "Upah tukang (lembur)"],
        "jenis": ["keuntungan", "sumber_daya", "sumber_daya", "sumber_daya"],
        "sumber_kode": ["", "kayu", "listrik", "upah"],
        "arah": [">=", "<=", "<=", "<="],
        "target": [5_500_000, 1_200_000, 100_000, 500_000],
    })
    workshop = pd.DataFrame({"nama": ["Jepara", "Klaten", "Sukoharjo"], "kapasitas": [36, 30, 22]})
    pasar = pd.DataFrame({"nama": ["Probolinggo", "Bali", "Jakarta", "Bekasi"], "permintaan": [20, 15, 32, 21]})
    ongkos = pd.DataFrame(
        [[18_000, 27_000, 20_000, 22_000],
         [16_000, 26_000, 24_000, 23_000],
         [17_000, 25_000, 26_000, 28_000]],
        columns=pasar["nama"], index=workshop["nama"],
    ).rename_axis("workshop").reset_index()
    laporan = pd.DataFrame({
        "mulai": ["2026-11-02"], "biaya_lain": [300_000], "catatan": ["Pesanan normal"],
        "x1": [20], "x2": [60], "x3": [0], "x4": [7], "x5": [0],
    })
    pengaturan = pd.DataFrame({
        "kunci": ["nama_usaha", "target_laba_pembanding"],
        "nilai": ["Usaha Mebel Kayu", "5000000"],
    })
    return {"pengaturan": pengaturan, "sumber_daya": sumber, "produk": produk, "biaya": biaya,
            "sasaran": sasaran, "workshop": workshop, "pasar": pasar, "ongkos": ongkos, "laporan": laporan}


# --------------------------------------------------------------------------
# Akses database
# --------------------------------------------------------------------------
def _conn() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def simpan(nama: str, df: pd.DataFrame) -> None:
    with _conn() as c:
        df.to_sql(nama, c, if_exists="replace", index=False)


def simpan_semua(data: dict[str, pd.DataFrame]) -> None:
    for k, v in data.items():
        simpan(k, v)


def muat_semua() -> dict[str, pd.DataFrame]:
    """Baca semua tabel; bila database belum ada atau tidak lengkap, isi dengan data awal."""
    awal = data_awal()
    ada = os.path.exists(DB_PATH)
    hasil = {}
    if ada:
        try:
            with _conn() as c:
                tabel = {r[0] for r in c.execute("select name from sqlite_master where type='table'")}
                for k in TABEL:
                    hasil[k] = pd.read_sql(f"select * from {k}", c) if k in tabel else None
        except sqlite3.DatabaseError:
            os.replace(DB_PATH, DB_PATH + ".rusak")
            hasil = {}
    for k in TABEL:
        if hasil.get(k) is None:
            hasil[k] = awal[k]
            simpan(k, awal[k])
    return rapikan(hasil)


def reset_ke_awal() -> dict[str, pd.DataFrame]:
    awal = data_awal()
    simpan_semua(awal)
    return awal


def rapikan(d: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Selaraskan kolom antar tabel (mis. kolom biaya mengikuti daftar sumber daya)."""
    d = {k: v.copy() for k, v in d.items()}
    kode_sd = d["sumber_daya"]["kode"].astype(str).tolist()
    kode_pr = d["produk"]["kode"].astype(str).tolist()
    b = d["biaya"].set_index("kode_produk").reindex(index=kode_pr, columns=kode_sd).fillna(0.0)
    d["biaya"] = b.rename_axis("kode_produk").reset_index()
    lap = d["laporan"].copy()
    for k in kode_pr:
        if k not in lap.columns:
            lap[k] = 0
    tetap = ["mulai", "biaya_lain", "catatan"]
    d["laporan"] = lap[[c for c in tetap if c in lap.columns] + kode_pr]
    nm_ws, nm_ps = d["workshop"]["nama"].astype(str).tolist(), d["pasar"]["nama"].astype(str).tolist()
    o = d["ongkos"].set_index("workshop").reindex(index=nm_ws, columns=nm_ps).fillna(0.0)
    d["ongkos"] = o.rename_axis("workshop").reset_index()
    return d


def pengaturan_dict(df: pd.DataFrame) -> dict:
    return dict(zip(df["kunci"], df["nilai"]))
