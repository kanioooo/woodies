"""Menyambungkan tiga metode: LP -> Goal Programming -> Transportasi."""
from __future__ import annotations

import pandas as pd

from . import models as m


def rupiah(x) -> str:
    try:
        return "Rp" + f"{float(x):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return str(x)


def hitung_semua(d: dict, gp_bulat: bool = True, lp_bulat: bool = False) -> dict:
    """Jalankan seluruh rantai perhitungan dari data master.

    Total unit hasil goal programming menjadi total pasokan model transportasi,
    sehingga jumlah yang diproduksi sama dengan jumlah yang dikirim.
    """
    lp = m.solve_lp(d["produk"], d["biaya"], d["sumber_daya"], bulat=lp_bulat)
    gp = m.solve_gp(d["produk"], d["biaya"], d["sumber_daya"], d["sasaran"], bulat=gp_bulat)
    tr = None
    if gp["status"] == "optimum":
        tr = m.solve_transport(d["workshop"], d["pasar"], d["ongkos"].set_index("workshop"),
                               total_unit=gp["total_unit"])
    ring = None
    if gp["status"] == "optimum" and tr and tr["status"] == "optimum":
        untung, kirim = gp["keuntungan"], tr["optimum"]["biaya"]
        ring = {"keuntungan_produksi": untung, "biaya_kirim": kirim, "keuntungan_bersih": untung - kirim,
                "total_unit": gp["total_unit"]}
    return {"lp": lp, "gp": gp, "tr": tr, "ringkasan": ring}


def tabel_transport(X, nama_s, nama_d, pasokan=None, permintaan=None) -> pd.DataFrame:
    df = pd.DataFrame(X, index=nama_s, columns=nama_d).astype(float)
    df = df.apply(lambda col: col.map(lambda v: int(v) if abs(v - round(v)) < 1e-9 else round(v, 2)))
    if pasokan is not None:
        df["Penawaran"] = [int(v) if abs(v - round(v)) < 1e-9 else v for v in pasokan]
    if permintaan is not None:
        df.loc["Permintaan"] = [int(v) if abs(v - round(v)) < 1e-9 else v for v in permintaan] + \
                               ([int(sum(permintaan))] if pasokan is not None else [])
    return df


def rute_optimum(tr: dict) -> pd.DataFrame:
    X, c = tr["optimum"]["X"], tr["biaya_satuan"]
    baris = []
    for i, s in enumerate(tr["nama_s"]):
        for j, dn in enumerate(tr["nama_d"]):
            if X[i, j] > 1e-9:
                baris.append({"Rute": f"{s} -> {dn}", "Jumlah (unit)": int(round(X[i, j])),
                              "Biaya per unit (Rp)": c[i, j], "Biaya (Rp)": X[i, j] * c[i, j]})
    df = pd.DataFrame(baris)
    if len(df):
        df.loc[len(df)] = ["Total", df["Jumlah (unit)"].sum(), None, df["Biaya (Rp)"].sum()]
    return df


def sweep_target(d: dict, targets, gp_bulat: bool = True) -> pd.DataFrame:
    """Simulasi: pengaruh target keuntungan terhadap lembur (deviasi sasaran upah)."""
    baris = []
    for t in targets:
        s = d["sasaran"].copy()
        s.loc[s["jenis"] == "keuntungan", "target"] = t
        gp = m.solve_gp(d["produk"], d["biaya"], d["sumber_daya"], s, bulat=gp_bulat)
        if gp["status"] != "optimum":
            continue
        ts = gp["tabel_sasaran"]
        lembur = ts.loc[ts["Sasaran"].str.contains("upah|Upah|lembur", regex=True), "d+ (lebih)"]
        kurang = ts.loc[ts["Prioritas"] == "P1", "d- (kurang)"]
        baris.append({"Target keuntungan (Rp)": t, "Keuntungan tercapai (Rp)": gp["keuntungan"],
                      "Lembur / kelebihan upah (Rp)": float(lembur.sum()),
                      "Kekurangan dari target (Rp)": float(kurang.sum()), "Total unit": gp["total_unit"]})
    return pd.DataFrame(baris)
