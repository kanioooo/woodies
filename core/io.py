"""Import dan export: Excel, JSON (format db_mebel.json), CSV, PDF."""
from __future__ import annotations

import io
import json

import pandas as pd
from fpdf import FPDF

from . import db
from .pipeline import rupiah, rute_optimum, tabel_transport


# --------------------------------------------------------------------------
# Validasi
# --------------------------------------------------------------------------
def validasi(d: dict) -> list[str]:
    err = []
    for nama in ("produk", "sumber_daya", "sasaran", "workshop", "pasar"):
        if nama in d and d[nama].empty:
            err.append(f"Tabel {nama} belum memiliki data. Tambahkan sedikitnya satu baris.")
    numerik = {
        "sumber_daya": ["anggaran"], "produk": ["keuntungan"], "sasaran": ["prioritas", "target"],
        "workshop": ["kapasitas"], "pasar": ["permintaan"], "laporan": ["biaya_lain"],
        "biaya": [c for c in d["biaya"].columns if c != "kode_produk"],
        "ongkos": [c for c in d["ongkos"].columns if c != "workshop"],
    }
    numerik["laporan"].extend(c for c in d["produk"]["kode"] if c in d["laporan"].columns)
    for tabel, kolom in numerik.items():
        for kol in kolom:
            nilai = pd.to_numeric(d[tabel][kol], errors="coerce")
            if nilai.isna().any() or nilai.isin([float("inf"), float("-inf")]).any():
                err.append(f"Tabel {tabel}: kolom {kol} harus berisi angka yang valid.")
    for nama, kol in (("sumber_daya", "kode"), ("produk", "kode")):
        s = d[nama][kol].astype(str).str.strip()
        if (s == "").any() or s.isna().any():
            err.append(f"Tabel {nama}: kolom kode tidak boleh kosong.")
        if s.duplicated().any():
            err.append(f"Tabel {nama}: kode harus unik ({', '.join(s[s.duplicated()].unique())}).")
    for nama, kol in (("workshop", "nama"), ("pasar", "nama")):
        s = d[nama][kol].astype(str).str.strip()
        if (s == "").any() or s.duplicated().any():
            err.append(f"Tabel {nama}: nama tidak boleh kosong atau kembar.")
    if (pd.to_numeric(d["sumber_daya"]["anggaran"], errors="coerce") < 0).any():
        err.append("Anggaran sumber daya tidak boleh negatif.")
    if (pd.to_numeric(d["pasar"]["permintaan"], errors="coerce") < 0).any():
        err.append("Permintaan pasar tidak boleh negatif.")
    if (pd.to_numeric(d["workshop"]["kapasitas"], errors="coerce") < 0).any():
        err.append("Kapasitas workshop tidak boleh negatif.")
    kode_sd = set(d["sumber_daya"]["kode"].astype(str))
    s = d["sasaran"]
    salah = s[(s["jenis"] == "sumber_daya") & (~s["sumber_kode"].astype(str).isin(kode_sd))]
    if len(salah):
        err.append("Sasaran memakai kode sumber daya yang tidak ada: " + ", ".join(salah["nama"].astype(str)))
    if len(s) and not s["jenis"].isin(["keuntungan", "sumber_daya"]).all():
        err.append("Kolom jenis pada sasaran harus 'keuntungan' atau 'sumber_daya'.")
    if len(s) and not s["arah"].isin([">=", "<="]).all():
        err.append("Kolom arah pada sasaran harus '>=' atau '<='.")
    return err


# --------------------------------------------------------------------------
# JSON (kompatibel dengan struktur db_mebel.json pada Bab 3.5)
# --------------------------------------------------------------------------
def export_json(d: dict) -> str:
    sd, pr = d["sumber_daya"], d["produk"]
    biaya = d["biaya"].set_index("kode_produk")
    produk = []
    for _, r in pr.iterrows():
        b = {k: float(biaya.loc[r["kode"], k]) for k in sd["kode"] if r["kode"] in biaya.index}
        produk.append({"kode": r["kode"], "nama": r["nama"], "keuntungan": float(r["keuntungan"]),
                       "biaya": b, "harga_jual": float(r["keuntungan"]) + sum(b.values())})
    laporan = []
    for _, r in d["laporan"].iterrows():
        laporan.append({"mulai": str(r["mulai"]), "unit": {k: int(r[k]) for k in pr["kode"] if k in r.index},
                        "biaya_lain": float(r["biaya_lain"]), "catatan": str(r["catatan"])})
    peng = db.pengaturan_dict(d["pengaturan"])
    out = {
        "pengaturan": {"nama_usaha": peng.get("nama_usaha", ""),
                       "target_laba": float(peng.get("target_laba_pembanding", 0) or 0)},
        "sumber_daya": sd.to_dict("records"),
        "produk": produk,
        "laporan": laporan,
        "sasaran": d["sasaran"].to_dict("records"),
        "workshop": d["workshop"].to_dict("records"),
        "pasar": d["pasar"].to_dict("records"),
        "ongkos": d["ongkos"].to_dict("records"),
    }
    return json.dumps(out, indent=2, ensure_ascii=False, default=float)


def import_json(teks: str, saat_ini: dict) -> dict:
    """Baca JSON berstruktur db_mebel.json. Kunci yang tidak ada dipertahankan dari data saat ini."""
    j = json.loads(teks)
    for kunci in ("sumber_daya", "produk"):
        if kunci not in j:
            raise ValueError(f"Berkas JSON tidak memiliki kunci '{kunci}'.")
    d = {k: v.copy() for k, v in saat_ini.items()}
    d["sumber_daya"] = pd.DataFrame(j["sumber_daya"])[["kode", "nama", "anggaran"]]
    kode_sd = d["sumber_daya"]["kode"].tolist()
    prod, biaya = [], []
    for p in j["produk"]:
        b = p.get("biaya", {})
        untung = p.get("keuntungan")
        if untung is None:
            untung = float(p.get("harga_jual", 0)) - sum(float(b.get(k, 0)) for k in kode_sd)
        prod.append({"kode": p["kode"], "nama": p["nama"], "keuntungan": untung})
        biaya.append({"kode_produk": p["kode"], **{k: float(b.get(k, 0)) for k in kode_sd}})
    d["produk"], d["biaya"] = pd.DataFrame(prod), pd.DataFrame(biaya)
    if "laporan" in j:
        rows = [{"mulai": r.get("mulai", ""), "biaya_lain": r.get("biaya_lain", 0), "catatan": r.get("catatan", ""),
                 **{k: r.get("unit", {}).get(k, 0) for k in d["produk"]["kode"]}} for r in j["laporan"]]
        d["laporan"] = pd.DataFrame(rows) if rows else d["laporan"].iloc[0:0]
    if "pengaturan" in j:
        d["pengaturan"] = pd.DataFrame({"kunci": ["nama_usaha", "target_laba_pembanding"],
                                        "nilai": [str(j["pengaturan"].get("nama_usaha", "")),
                                                  str(int(float(j["pengaturan"].get("target_laba", 0))))]})
    for k in ("sasaran", "workshop", "pasar", "ongkos"):
        if k in j and j[k]:
            d[k] = pd.DataFrame(j[k])
    return db.rapikan(d)


# --------------------------------------------------------------------------
# Excel
# --------------------------------------------------------------------------
def export_excel(d: dict, hasil: dict | None = None) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for k in db.TABEL:
            d[k].to_excel(w, sheet_name=k, index=False)
        if hasil:
            lp, gp, tr, ring = hasil["lp"], hasil["gp"], hasil["tr"], hasil["ringkasan"]
            if lp["status"] == "optimum":
                x = lp["x"].rename("Jumlah (unit)").reset_index().rename(columns={"index": "Produk"})
                x.to_excel(w, sheet_name="Hasil_LP", index=False)
                lp["tabel_sd"].to_excel(w, sheet_name="Hasil_LP", index=False, startrow=len(x) + 3)
            if gp["status"] == "optimum":
                x = pd.DataFrame({"Kontinu": gp["x_kontinu"], "Dibulatkan": gp["x"]}).reset_index().rename(columns={"index": "Produk"})
                x.to_excel(w, sheet_name="Hasil_GP", index=False)
                gp["tabel_sasaran"].to_excel(w, sheet_name="Hasil_GP", index=False, startrow=len(x) + 3)
                gp["tabel_kendala"].to_excel(w, sheet_name="Hasil_GP", index=False, startrow=len(x) + len(gp["tabel_sasaran"]) + 6)
            if tr and tr["status"] == "optimum":
                tabel_transport(tr["optimum"]["X"], tr["nama_s"], tr["nama_d"]).to_excel(w, sheet_name="Hasil_Transportasi")
                rute_optimum(tr).to_excel(w, sheet_name="Hasil_Transportasi", index=False, startrow=len(tr["nama_s"]) + 4)
            if ring:
                pd.DataFrame({"Komponen": ["Keuntungan produksi (Rp/minggu)", "Biaya kirim (Rp/minggu)",
                                           "Keuntungan bersih (Rp/minggu)", "Total unit"],
                              "Nilai": [ring["keuntungan_produksi"], ring["biaya_kirim"],
                                        ring["keuntungan_bersih"], ring["total_unit"]]}).to_excel(
                    w, sheet_name="Ringkasan", index=False)
        for ws in w.book.worksheets:
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(
                    max(len(str(c.value)) if c.value is not None else 0 for c in col) + 2, 40)
    return buf.getvalue()


def import_excel(isi: bytes, saat_ini: dict) -> dict:
    """Baca berkas Excel hasil export (nama sheet = nama tabel)."""
    x = pd.read_excel(io.BytesIO(isi), sheet_name=None)
    d = {k: v.copy() for k, v in saat_ini.items()}
    ada = [k for k in db.TABEL if k in x]
    if not ada:
        raise ValueError("Tidak ada sheet yang cocok. Gunakan templat dari tombol 'Unduh Excel'.")
    for k in ada:
        df = x[k].dropna(how="all")
        if k in ("sumber_daya", "produk", "biaya", "workshop", "pasar", "ongkos", "sasaran", "laporan", "pengaturan"):
            d[k] = df
    for k in ("kode", "nama"):
        for t in ("sumber_daya", "produk"):
            if k in d[t].columns:
                d[t][k] = d[t][k].astype(str)
    if "sumber_kode" in d["sasaran"].columns:
        d["sasaran"]["sumber_kode"] = d["sasaran"]["sumber_kode"].fillna("").astype(str)
    if "pengaturan" in d:
        d["pengaturan"] = d["pengaturan"].astype(str)
    return db.rapikan(d)


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------
def _l1(t) -> str:
    return str(t).replace("≤", "<=").replace("≥", ">=").replace("→", "->").replace("–", "-")\
        .encode("latin-1", "replace").decode("latin-1")


class _Pdf(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 8, f"Halaman {self.page_no()}", align="C")


def _tabel(pdf: _Pdf, df: pd.DataFrame, lebar=None, fmt=None):
    pdf.set_font("Helvetica", "B", 8)
    n = len(df.columns)
    area = pdf.w - pdf.l_margin - pdf.r_margin
    lebar = lebar or [area / n] * n
    for c, w in zip(df.columns, lebar):
        pdf.cell(w, 6, _l1(c)[:28], border=1, align="C", fill=False)
    pdf.ln()
    pdf.set_font("Helvetica", "", 8)
    for _, r in df.iterrows():
        for c, w in zip(df.columns, lebar):
            v = r[c]
            if isinstance(v, float):
                v = f"{v:,.0f}".replace(",", ".") if abs(v) >= 100 or v == int(v) else f"{v:.2f}"
            elif v is None or (isinstance(v, float) and pd.isna(v)):
                v = "-"
            pdf.cell(w, 6, _l1(v)[:34], border=1)
        pdf.ln()
    pdf.ln(2)


def export_pdf(d: dict, hasil: dict) -> bytes:
    lp, gp, tr, ring = hasil["lp"], hasil["gp"], hasil["tr"], hasil["ringkasan"]
    nama = db.pengaturan_dict(d["pengaturan"]).get("nama_usaha", "Usaha Mebel")
    pdf = _Pdf(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 9, _l1(f"Laporan Perencanaan Produksi dan Distribusi - {nama}"), ln=1)
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(0, 5, "Rantai keputusan: Linear Programming (potensi maksimum), Goal Programming (keseimbangan sasaran), "
                         "dan Transportasi (distribusi). Total unit hasil goal programming menjadi total pasokan transportasi.")
    pdf.ln(2)
    if ring:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, "Ringkasan", ln=1)
        _tabel(pdf, pd.DataFrame({
            "Komponen": ["Total unit per minggu", "Keuntungan produksi", "Biaya kirim", "Keuntungan bersih (estimasi)"],
            "Nilai": [str(ring["total_unit"]), rupiah(ring["keuntungan_produksi"]), rupiah(ring["biaya_kirim"]),
                      rupiah(ring["keuntungan_bersih"])]}), [90, 60])
    if gp["status"] == "optimum" and len(gp["x"]):
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        nama_produk = d["produk"].set_index("kode")["nama"]
        fig, ax = plt.subplots(figsize=(8, 3.5))
        ax.bar([nama_produk.get(k, k) for k in gp["x"].index], gp["x"].values, color="#8A5A2B")
        ax.set_title("Rencana produksi per produk")
        ax.set_ylabel("Jumlah unit")
        ax.tick_params(axis="x", labelrotation=20)
        fig.tight_layout()
        gambar = io.BytesIO()
        fig.savefig(gambar, format="png", dpi=150)
        plt.close(fig)
        gambar.seek(0)
        pdf.image(gambar, w=170)
    if lp["status"] == "optimum":
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, f"1. Linear Programming (Z = {rupiah(lp['Z'])})", ln=1)
        p = d["produk"].set_index("kode")["nama"]
        _tabel(pdf, pd.DataFrame({"Produk": [p[k] for k in lp["x"].index], "Jumlah (unit)": lp["x"].round(2).values}), [90, 40])
        t = lp["tabel_sd"].copy()
        t["Harga bayangan"] = t["Harga bayangan"].round(4)
        _tabel(pdf, t[["Sumber daya", "Anggaran (Rp)", "Terpakai (Rp)", "Harga bayangan", "Status"]], [35, 32, 32, 30, 40])
    if gp["status"] == "optimum":
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, f"2. Goal Programming (total {gp['total_unit']} unit)", ln=1)
        p = d["produk"].set_index("kode")["nama"]
        _tabel(pdf, pd.DataFrame({"Produk": [p[k] for k in gp["x"].index], "Kontinu": gp["x_kontinu"].round(2).values,
                                  "Dibulatkan": gp["x"].values}), [70, 35, 35])
        ts = gp["tabel_sasaran"]
        _tabel(pdf, ts, [14, 45, 27, 27, 24, 24, 29])
    if tr and tr["status"] == "optimum":
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, f"3. Transportasi (biaya optimum {rupiah(tr['optimum']['biaya'])})", ln=1)
        pdf.set_font("Helvetica", "", 8)
        pdf.cell(0, 5, _l1("Solusi awal: " + ", ".join(f"{k} {rupiah(v[1])}" for k, v in tr["awal"].items())), ln=1)
        pdf.cell(0, 5, _l1(f"Penghematan dibanding NWC: {rupiah(tr['penghematan'])} ({tr['penghematan_persen']:.1f}%)"), ln=1)
        pdf.ln(1)
        _tabel(pdf, rute_optimum(tr).fillna("-"), [70, 30, 40, 40])
    return bytes(pdf.output())


def df_ke_csv(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")
