"""Sistem Pendukung Keputusan Produksi dan Distribusi Usaha Mebel.

Menyambungkan tiga metode (Linear Programming, Goal Programming, Transportasi)
dengan data master yang bisa diubah (CRUD), import/export data, dan laporan unduhan.
Jalankan:  streamlit run app.py
"""
import uuid

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from core import db, io as cio, models as m
from core.pipeline import hitung_semua, rupiah, rute_optimum, sweep_target, tabel_transport
from halaman_kalkulator import halaman_kalkulator

st.set_page_config(page_title="Sistem Optimasi Mebel", page_icon="🪵", layout="wide",
                   initial_sidebar_state="expanded")


# --------------------------------------------------------------------------
# Tema dan komponen tampilan
# --------------------------------------------------------------------------
WARNA = "#8A5A2B"
EMAS = "#C8963E"
HIJAU = "#4F7942"
MERAH = "#B5473A"

st.markdown("""
<style>
.block-container{padding-top:1.6rem;max-width:1200px}
footer{visibility:hidden}
.hero{background:linear-gradient(120deg,#3B2A1A 0%,#6B4423 55%,#A9753A 100%);color:#fff;
 padding:1.4rem 1.7rem;border-radius:16px;margin-bottom:1.3rem;box-shadow:0 6px 18px rgba(59,42,26,.18)}
.hero-t{font-size:1.75rem;font-weight:700;letter-spacing:.2px;line-height:1.25}
.hero-s{opacity:.9;margin-top:.3rem;font-size:.98rem}
[data-testid="stMetric"]{background:#fff;border:1px solid #E7DDCC;border-left:5px solid #A9753A;
 border-radius:12px;padding:.8rem 1rem;box-shadow:0 2px 8px rgba(59,42,26,.06)}
[data-testid="stMetricLabel"]{color:#7a6650}
[data-testid="stMetricValue"]{font-size:1.45rem;color:#3B2A1A}
h2,h3{color:#3B2A1A}
.flow{display:flex;gap:.7rem;align-items:stretch;flex-wrap:wrap;margin:.4rem 0 1rem}
.step{flex:1;min-width:210px;background:#fff;border:1px solid #E7DDCC;border-radius:14px;padding:1rem 1.1rem;
 box-shadow:0 2px 8px rgba(59,42,26,.06)}
.step .no{display:inline-block;background:#6B4423;color:#fff;border-radius:999px;width:1.7rem;height:1.7rem;
 text-align:center;line-height:1.7rem;font-weight:700;margin-bottom:.4rem}
.step b{color:#6B4423;font-size:1.02rem}
.step p{margin:.3rem 0 0;color:#5a4a38;font-size:.92rem}
.arrow{align-self:center;font-size:1.7rem;color:#A9753A}
.brand{padding:.4rem .2rem 1rem;border-bottom:1px solid #5b4630;margin-bottom:.8rem}
.brand .n{font-size:1.35rem;font-weight:800;letter-spacing:1px;color:#F3E9DA}
.brand .s{font-size:.78rem;color:#d9c6a8}
.note{background:#F1E9DC;border-left:4px solid #C8963E;border-radius:8px;padding:.7rem .9rem;color:#4a3a28;margin:.4rem 0 .8rem}
.foot{text-align:center;color:#9a8a76;font-size:.8rem;margin-top:2.2rem}
[data-testid="stSidebarNav"] a{min-height:48px;border-radius:10px;margin:.2rem 0;padding:.6rem .75rem;
 transition:background-color .15s ease,color .15s ease}
[data-testid="stSidebarNav"] a:hover{background:#5b432b;color:#fff}
[data-testid="stSidebarNav"] a[aria-current="page"]{background:#C8963E;color:#2B2118;font-weight:700}
[data-testid="stSidebarCollapsedControl"]{display:flex!important;visibility:visible!important;opacity:1!important;
 position:fixed;top:.65rem;left:.65rem;z-index:100001;background:#3B2A1A!important;border:2px solid #E0B36A;
 border-radius:10px;box-shadow:0 2px 8px #0004}
[data-testid="stSidebarCollapsedControl"] button{min-width:44px;min-height:44px;color:#F3E9DA!important}
[data-testid="stSidebar"] button[data-testid*="Collapse"],[data-testid="stSidebar"] button[kind="header"]{
 min-width:44px;min-height:44px;color:#F3E9DA}
@media(max-width:768px){
 .block-container{padding-top:4.2rem;padding-left:1rem;padding-right:1rem}
 [data-testid="stSidebar"]{z-index:100000}
 [data-testid="stSidebarNav"] a{min-height:52px}
}
</style>
""", unsafe_allow_html=True)


def hero(judul, sub=""):
    st.markdown(f'<div class="hero"><div class="hero-t">{judul}</div><div class="hero-s">{sub}</div></div>',
                unsafe_allow_html=True)


def catatan(teks):
    st.markdown(f'<div class="note">{teks}</div>', unsafe_allow_html=True)


def _gaya_grafik(ch):
    return ch.configure_axis(gridColor="#E7DDCC", labelColor="#5a4a38", titleColor="#5a4a38",
                             domainColor="#cdbfa8").configure_view(strokeWidth=0).configure(background="transparent")


def grafik_batang(df, x, y, horizontal=False, warna=WARNA, fmt=",.0f", tinggi=300, warna_kol=None):
    """Grafik batang dengan label nilai. warna_kol: kolom kategori untuk pewarnaan manual."""
    kat, nilai = (f"{x}:N", f"{y}:Q")
    sb = alt.Axis(labelAngle=0, labelLimit=140) if not horizontal else alt.Axis(labelLimit=220)
    ax_kat = alt.X(kat, sort=None, title=None, axis=sb) if not horizontal else alt.Y(kat, sort=None, title=None, axis=sb)
    ax_val = alt.Y(nilai, title=None) if not horizontal else alt.X(nilai, title=None)
    enc = {("x" if not horizontal else "y"): ax_kat, ("y" if not horizontal else "x"): ax_val}
    if warna_kol:
        enc["color"] = alt.Color(f"{warna_kol}:N", legend=None, scale=alt.Scale(
            domain=["Tercapai", "Hampir tercapai", "Tidak tercapai"], range=[HIJAU, EMAS, MERAH]))
        batang = alt.Chart(df).mark_bar(cornerRadiusEnd=5).encode(**enc)
    else:
        batang = alt.Chart(df).mark_bar(cornerRadiusEnd=5, color=warna).encode(**enc)
    teks = alt.Chart(df).mark_text(color="#3B2A1A", fontWeight="bold",
                                   align="left" if horizontal else "center", dx=5 if horizontal else 0,
                                   dy=0 if horizontal else -8).encode(
        **{("y" if horizontal else "x"): ax_kat, ("x" if horizontal else "y"): ax_val},
        text=alt.Text(nilai, format=fmt))
    return _gaya_grafik((batang + teks).properties(height=tinggi, width="container"))


def grafik_garis(df, x, y, judul_y, warna=WARNA, tinggi=260):
    ch = alt.Chart(df).mark_line(point=alt.OverlayMarkDef(filled=True, size=60, color=warna), color=warna, strokeWidth=3).encode(
        x=alt.X(f"{x}:Q", title=x, scale=alt.Scale(zero=False)), y=alt.Y(f"{y}:Q", title=judul_y, scale=alt.Scale(zero=False)),
        tooltip=[x, y]).properties(height=tinggi, width="container")
    return _gaya_grafik(ch)


def tampilkan(ch):
    st.altair_chart(ch)

# --------------------------------------------------------------------------
# Utilitas tampilan
# --------------------------------------------------------------------------
def titik(v, desimal=0):
    try:
        return f"{float(v):,.{desimal}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return v


def tampil(df: pd.DataFrame, desimal=0, **kw):
    """Tampilkan DataFrame dengan pemisah ribuan bergaya Indonesia."""
    fmt = {c: (lambda v, d=desimal: titik(v, d) if pd.notna(v) else "-")
           for c in df.columns if pd.api.types.is_numeric_dtype(df[c])}
    st.dataframe(df.style.format(fmt), hide_index=kw.pop("hide_index", True), **kw)


def pesan_flash():
    if "pesan" in st.session_state:
        st.success(st.session_state.pop("pesan"))


def cara_baca(teks):
    st.info("**Cara membaca hasil ini**\n\n" + teks)


def ringkasan_teks(ring, gp=None):
    teks = (
        f"Produksi: {ring['total_unit']} unit per minggu\n"
        f"Keuntungan produksi: {rupiah(ring['keuntungan_produksi'])}\n"
        f"Biaya kirim: {rupiah(ring['biaya_kirim'])}\n"
        f"Keuntungan bersih: {rupiah(ring['keuntungan_bersih'])}"
    )
    if gp is not None and len(gp["x"]):
        utama = gp["x"].idxmax()
        teks += f"\nProduksi terbanyak: {nama_pr.get(utama, utama)} {gp['x'].loc[utama]:g} unit"
    return teks


def simpan_skenario(nama, ring, gp):
    items = st.session_state.setdefault("riwayat_skenario", [])
    items.append({
        "id": uuid.uuid4().hex,
        "nama": nama,
        "ringkasan": dict(ring),
        "produksi": gp["x"].to_dict(),
    })


# --------------------------------------------------------------------------
# Data dan navigasi
# --------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="brand"><div class="n">🪵 WOODIES</div>'
                '<div class="s">Sistem Pendukung Keputusan<br>Produksi dan Distribusi Mebel</div></div>',
                unsafe_allow_html=True)

try:
    d = db.muat_semua()
except (RuntimeError, ValueError) as ex:
    st.error(f"Data tidak dapat dimuat. Periksa konfigurasi penyimpanan Supabase: {ex}")
    st.stop()

kode_pr = d["produk"]["kode"].astype(str).tolist()
nama_pr = dict(zip(d["produk"]["kode"], d["produk"]["nama"]))

with st.expander("Pengaturan", expanded=False):
    gp_bulat = st.checkbox(
        "Bulatkan solusi goal programming", value=True,
        help="Produk berupa unit utuh, sehingga solusi pecahan dibulatkan lalu diuji ulang seperti pada laporan.",
    )


def admin_ok() -> bool:
    """Kode admin bersifat opsional. Atur ADMIN_PIN di Secrets untuk membatasi pengubahan data."""
    try:
        pin = str(st.secrets.get("ADMIN_PIN", "") or "")
    except Exception:  # noqa: BLE001
        pin = ""
    if not pin:
        return True
    return st.session_state.get("kode_admin", "") == pin


try:
    _pin_aktif = bool(st.secrets.get("ADMIN_PIN", ""))
except Exception:  # noqa: BLE001
    _pin_aktif = False
galat = cio.validasi(d)
if galat:
    st.error("Data tidak valid, perbaiki di menu Data Master:\n\n" + "\n".join(f"- {g}" for g in galat))
    hasil = None
else:
    hasil = hitung_semua(d, gp_bulat=gp_bulat)

NUM = {
    "sumber_daya": ["anggaran"], "produk": ["keuntungan"], "sasaran": ["prioritas", "target"],
    "workshop": ["kapasitas"], "pasar": ["permintaan"], "laporan": ["biaya_lain"] + kode_pr,
}
STR = {
    "sumber_daya": ["kode", "nama"], "produk": ["kode", "nama"], "sasaran": ["nama", "jenis", "sumber_kode", "arah"],
    "workshop": ["nama"], "pasar": ["nama"], "laporan": ["mulai", "catatan"],
}


def bersihkan(nama, df):
    df = df.copy().dropna(how="all")
    for c in STR.get(nama, []):
        if c in df.columns:
            df[c] = df[c].fillna("").astype(str).str.strip()
    for c in NUM.get(nama, []):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    if nama in ("sumber_daya", "produk"):
        df = df[df["kode"] != ""]
    if nama in ("workshop", "pasar"):
        df = df[df["nama"] != ""]
    if nama == "sasaran":
        df["prioritas"] = df["prioritas"].astype(int)
    if nama == "laporan":
        for k in kode_pr:
            df[k] = df[k].astype(int)
    if nama in ("biaya", "ongkos"):
        for c in df.columns:
            if c not in ("kode_produk", "workshop"):
                df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    return df.reset_index(drop=True)


def simpan_tabel(nama, df):
    baru = db.rapikan({**d, nama: bersihkan(nama, df)})
    if nama == "sumber_daya":
        kode_tersedia = set(baru["sumber_daya"]["kode"].astype(str))
        sasaran = baru["sasaran"]
        baru["sasaran"] = sasaran[
            ~((sasaran["jenis"] == "sumber_daya") & ~sasaran["sumber_kode"].astype(str).isin(kode_tersedia))
        ].reset_index(drop=True)
    err = cio.validasi(baru)
    if err:
        st.error("Perubahan belum disimpan:\n\n" + "\n".join(f"- {e}" for e in err))
        return
    db.simpan_semua(baru)
    pesan = f"Tabel '{nama}' berhasil disimpan."
    if nama == "sumber_daya" and len(baru["sasaran"]) < len(d["sasaran"]):
        pesan += " Sasaran GP untuk sumber daya yang dihapus ikut dihapus."
    st.session_state["pesan"] = pesan
    st.rerun()


# --------------------------------------------------------------------------
# Halaman
# --------------------------------------------------------------------------
def halaman_beranda():
    peng = db.pengaturan_dict(d["pengaturan"])
    hero("Sistem Pendukung Keputusan Usaha Mebel Kayu",
         f"{peng.get('nama_usaha', '')}: dari rencana produksi sampai pengiriman ke pasar dalam satu alur keputusan")
    st.subheader("Mulai Cepat")
    st.markdown(
        '<div class="flow">'
        '<div class="step"><span class="no">1</span><br><b>🗂️ Lihat data</b>'
        '<p>Pastikan produk, anggaran, kapasitas, dan permintaan sudah sesuai.</p></div>'
        '<div class="arrow">›</div>'
        '<div class="step"><span class="no">2</span><br><b>📊 Baca hasil</b>'
        '<p>Lihat rencana produksi dan biaya pengiriman yang disarankan.</p></div>'
        '<div class="arrow">›</div>'
        '<div class="step"><span class="no">3</span><br><b>🧪 Coba simulasi</b>'
        '<p>Ubah target atau anggaran untuk memahami dampak keputusan.</p></div>'
        '</div>', unsafe_allow_html=True)
    cepat = st.columns(3)
    cepat[0].page_link(PAGES["Data Master"], label="Buka Data Master", icon=":material/table_view:")
    cepat[1].page_link(PAGES["Ringkasan"], label="Baca Ringkasan", icon=":material/assessment:")
    cepat[2].page_link(PAGES["Simulasi"], label="Coba Simulasi", icon=":material/science:")
    if admin_ok():
        if st.button("Muat data contoh Bab 3", type="primary",
                     help="Mengganti seluruh data saat ini dengan contoh laporan Bab 3."):
            try:
                db.reset_ke_awal()
                st.session_state["pesan"] = "Data contoh Bab 3 berhasil dimuat."
                st.rerun()
            except (RuntimeError, ValueError) as ex:
                st.error(f"Data contoh gagal dimuat: {ex}")
    else:
        st.caption("Masuk sebagai admin di sidebar untuk memuat ulang data contoh Bab 3.")
    st.caption("Koefisien Goal Programming sama dengan Linear Programming, dan total unit hasil Goal Programming menjadi total pasokan Transportasi.")
    if hasil and hasil["ringkasan"]:
        r = hasil["ringkasan"]
        st.subheader("Hasil terkini")
        c = st.columns(4)
        c[0].metric("Total produksi", f"{r['total_unit']} unit/mgg")
        c[1].metric("Keuntungan produksi", rupiah(r["keuntungan_produksi"]))
        c[2].metric("Biaya kirim", rupiah(r["biaya_kirim"]))
        c[3].metric("Keuntungan bersih", rupiah(r["keuntungan_bersih"]))
    st.subheader("Data yang dipakai")
    c = st.columns(5)
    c[0].metric("Produk", len(d["produk"]))
    c[1].metric("Sumber daya", len(d["sumber_daya"]))
    c[2].metric("Sasaran", len(d["sasaran"]))
    c[3].metric("Workshop", len(d["workshop"]))
    c[4].metric("Pasar", len(d["pasar"]))
    catatan("<b>Cara memakai:</b> (1) cek atau ubah data di <i>Data Master</i> atau muat dari file di <i>Import &amp; Export</i>; "
            "(2) baca hasil tiap metode; (3) coba skenario di <i>Simulasi</i>; (4) unduh laporan di <i>Ringkasan</i>. "
            "Rumus dan asumsi ada di <i>Panduan &amp; Metodologi</i>.")


def halaman_data():
    hero("Data Master", "Kelola seluruh data masukan model (tambah, ubah, hapus) yang tersimpan di database")
    pesan_flash()
    tab = st.tabs(["Pengaturan", "Sumber daya", "Produk", "Biaya per unit", "Sasaran GP",
                   "Workshop", "Pasar", "Biaya kirim", "Laporan mingguan"])
    peng = db.pengaturan_dict(d["pengaturan"])
    judul = ["pengaturan", "sumber_daya", "produk", "biaya", "sasaran", "workshop", "pasar", "ongkos", "laporan"]

    if not admin_ok():
        catatan("Mode lihat saja. Masukkan kode admin di sidebar untuk mengubah data.")
        for tb, nama in zip(tab, judul):
            with tb:
                tampil(d[nama])
        return

    st.caption("Ubah isi tabel langsung, tambah baris lewat baris kosong di bagian bawah, atau hapus baris "
               "(pilih baris lalu tekan Delete). Klik **Simpan** agar perubahan masuk ke database.")

    with tab[0]:
        with st.form("f_peng"):
            nama = st.text_input("Nama usaha", peng.get("nama_usaha", ""))
            tgt = st.number_input("Perkiraan keuntungan mingguan sebagai pembanding (Rp)", min_value=0,
                                  value=int(float(peng.get("target_laba_pembanding", 0) or 0)), step=100000)
            if st.form_submit_button("Simpan"):
                db.simpan("pengaturan", pd.DataFrame({"kunci": ["nama_usaha", "target_laba_pembanding"],
                                                      "nilai": [nama, str(tgt)]}))
                st.session_state["pesan"] = "Pengaturan disimpan."
                st.rerun()

    with tab[1]:
        st.caption("Kode dipakai sebagai kunci. Mengubah kode akan mengosongkan koefisien terkait pada tab Biaya per unit.")
        e = st.data_editor(d["sumber_daya"], num_rows="dynamic", key="e_sd", hide_index=True,
                           column_config={"anggaran": st.column_config.NumberColumn("anggaran (Rp/minggu)", min_value=0, step=10000)})
        if st.button("Simpan sumber daya"):
            simpan_tabel("sumber_daya", e)

    with tab[2]:
        e = st.data_editor(d["produk"], num_rows="dynamic", key="e_pr", hide_index=True,
                           column_config={"keuntungan": st.column_config.NumberColumn("keuntungan (Rp/unit)", step=1000)})
        if st.button("Simpan produk"):
            simpan_tabel("produk", e)

    with tab[3]:
        st.caption("Baris mengikuti daftar produk, kolom mengikuti daftar sumber daya. Isi biaya (Rp) tiap sumber daya untuk satu unit produk.")
        e = st.data_editor(d["biaya"], num_rows="fixed", key="e_bi", hide_index=True, disabled=["kode_produk"])
        if st.button("Simpan biaya per unit"):
            simpan_tabel("biaya", e)

    with tab[4]:
        st.caption("Jenis `keuntungan` mengejar target keuntungan. Jenis `sumber_daya` membatasi biaya satu sumber daya. "
                   "Sumber daya yang tidak menjadi sasaran dianggap kendala keras. Arah `>=` meminimalkan kekurangan, `<=` meminimalkan kelebihan.")
        e = st.data_editor(d["sasaran"], num_rows="dynamic", key="e_sa", hide_index=True, column_config={
            "prioritas": st.column_config.NumberColumn("prioritas", min_value=1, step=1),
            "jenis": st.column_config.SelectboxColumn("jenis", options=["keuntungan", "sumber_daya"], required=True),
            "sumber_kode": st.column_config.SelectboxColumn("sumber_kode", options=[""] + d["sumber_daya"]["kode"].astype(str).tolist()),
            "arah": st.column_config.SelectboxColumn("arah", options=[">=", "<="], required=True),
            "target": st.column_config.NumberColumn("target (Rp/minggu)", step=10000)})
        if st.button("Simpan sasaran"):
            simpan_tabel("sasaran", e)

    with tab[5]:
        e = st.data_editor(d["workshop"], num_rows="dynamic", key="e_ws", hide_index=True,
                           column_config={"kapasitas": st.column_config.NumberColumn("kapasitas (unit/minggu)", min_value=0, step=1)})
        if st.button("Simpan workshop"):
            simpan_tabel("workshop", e)

    with tab[6]:
        e = st.data_editor(d["pasar"], num_rows="dynamic", key="e_ps", hide_index=True,
                           column_config={"permintaan": st.column_config.NumberColumn("permintaan (unit/minggu)", min_value=0, step=1)})
        if st.button("Simpan pasar"):
            simpan_tabel("pasar", e)

    with tab[7]:
        st.caption("Biaya kirim per unit (Rp) dari tiap workshop (baris) ke tiap pasar (kolom).")
        e = st.data_editor(d["ongkos"], num_rows="fixed", key="e_on", hide_index=True, disabled=["workshop"])
        if st.button("Simpan biaya kirim"):
            simpan_tabel("ongkos", e)

    with tab[8]:
        st.caption("Catatan realisasi produksi tiap minggu. Dibandingkan dengan hasil optimasi pada halaman Ringkasan.")
        e = st.data_editor(d["laporan"], num_rows="dynamic", key="e_lp", hide_index=True, column_config={
            "mulai": st.column_config.TextColumn("mulai (YYYY-MM-DD)"),
            "biaya_lain": st.column_config.NumberColumn("biaya lain (Rp)", step=10000)})
        if st.button("Simpan laporan"):
            simpan_tabel("laporan", e)


def halaman_io():
    hero("Import & Export Data", "Pindahkan data masuk dan keluar dalam format Excel, JSON, CSV, dan PDF")
    pesan_flash()
    st.subheader("Unduh")
    c = st.columns(4)
    if hasil:
        c[0].download_button("📗 Excel lengkap", cio.export_excel(d, hasil), "mebel_lengkap.xlsx",
                             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        c[2].download_button("📕 Laporan PDF", cio.export_pdf(d, hasil), "laporan_mebel.pdf", "application/pdf")
    c[1].download_button("📄 JSON (db_mebel.json)", cio.export_json(d), "db_mebel.json", "application/json")
    tabel = c[3].selectbox("CSV per tabel", db.TABEL)
    c[3].download_button("⬇️ Unduh CSV", cio.df_ke_csv(d[tabel]), f"{tabel}.csv", "text/csv")

    if not admin_ok():
        catatan("Import dan reset data hanya untuk admin. Masukkan kode admin di sidebar.")
        return

    st.subheader("Import")
    st.caption("Gunakan berkas hasil unduhan di atas sebagai templat. Excel: nama sheet sama dengan nama tabel. "
               "JSON: struktur db_mebel.json (pengaturan, sumber_daya, produk, laporan, opsional sasaran, workshop, pasar, ongkos).")
    f = st.file_uploader("Pilih berkas .xlsx atau .json", type=["xlsx", "json"],
                         help="Gunakan berkas yang diunduh dari aplikasi agar nama kolom dan tabel sesuai.")
    if f is not None:
        try:
            baru = cio.import_json(f.getvalue().decode("utf-8"), d) if f.name.lower().endswith(".json") \
                else cio.import_excel(f.getvalue(), d)
            err = cio.validasi(baru)
            if err:
                st.error("Berkas terbaca tetapi datanya tidak valid:\n\n" + "\n".join(f"- {e}" for e in err))
            else:
                st.success(f"Berkas valid: {len(baru['produk'])} produk, {len(baru['sumber_daya'])} sumber daya, "
                           f"{len(baru['workshop'])} workshop, {len(baru['pasar'])} pasar, {len(baru['laporan'])} laporan.")
                tampil(baru["produk"])
                if st.button("Terapkan ke database (menimpa data saat ini)"):
                    try:
                        db.simpan_semua(baru)
                    except (RuntimeError, ValueError) as ex:
                        st.error(f"Gagal menyimpan perubahan ke database: {ex}")
                        return
                    st.session_state["pesan"] = "Data berhasil diimpor."
                    st.rerun()
        except Exception as ex:  # noqa: BLE001
            st.error(f"Berkas tidak dapat dibaca: {ex}")

    st.subheader("Kembalikan data awal")
    if st.checkbox("Saya mengerti semua data saat ini akan diganti dengan data awal dari Bab 3"):
        if st.button("Reset ke data awal"):
            try:
                db.reset_ke_awal()
                st.session_state["pesan"] = "Data dikembalikan ke data awal."
                st.rerun()
            except (RuntimeError, ValueError) as ex:
                st.error(f"Data awal gagal dimuat: {ex}")


def halaman_lp():
    hero("Metode 1: Linear Programming", "Maksimasi keuntungan mingguan dengan kendala anggaran sumber daya")
    if not hasil:
        st.warning("Hasil belum tersedia. Lengkapi data produk, sumber daya, dan koefisien biaya di Data Master.")
        return
    bulat = st.checkbox(
        "Cari solusi bilangan bulat optimal (Integer Programming)", value=False,
        help="Gunakan opsi ini jika jumlah produk wajib berupa unit utuh. Perhitungan dapat lebih lama.",
    )
    lp = hasil["lp"] if not bulat else m.solve_lp(d["produk"], d["biaya"], d["sumber_daya"], bulat=True)
    if lp["status"] != "optimum":
        st.error("Model Linear Programming belum dapat diselesaikan. Periksa anggaran, koefisien biaya, "
                 "dan keuntungan produk di Data Master. " + lp.get("pesan", ""))
        return
    with st.expander("Rumusan model"):
        pr, sd = d["produk"], d["sumber_daya"]
        b = d["biaya"].set_index("kode_produk")
        st.code("Maksimumkan Z = " + " + ".join(f"{titik(r.keuntungan)}{r.kode}" for r in pr.itertuples()), language="text")
        for r in sd.itertuples():
            st.code(" + ".join(f"{titik(b.loc[k, r.kode])}{k}" for k in pr["kode"]) + f"  <=  {titik(r.anggaran)}   ({r.nama})", language="text")
    pembanding = float(db.pengaturan_dict(d["pengaturan"]).get("target_laba_pembanding", 0) or 0)
    c = st.columns(3)
    c[0].metric("Keuntungan maksimum (Z)", rupiah(lp["Z"]))
    c[1].metric("Pembanding perusahaan", rupiah(pembanding))
    c[2].metric("Selisih terhadap pembanding", rupiah(lp["Z"] - pembanding))
    st.subheader("Komposisi produksi")
    x = pd.DataFrame({"Produk": [nama_pr.get(k, k) for k in lp["x"].index], "Kode": lp["x"].index,
                      "Jumlah (unit)": lp["x"].values})
    a, b2 = st.columns([1, 1.3])
    with a:
        tampil(x, desimal=0 if bulat else 2)
    with b2:
        tampilkan(grafik_batang(x, "Produk", "Jumlah (unit)", fmt=".1f" if not bulat else ".0f", tinggi=260))
    if len(lp["x"]):
        utama = lp["x"].idxmax()
        jumlah = lp["x"].loc[utama]
        cara_baca(f"Keuntungan maksimum yang diperkirakan adalah {rupiah(lp['Z'])} per minggu. "
                  f"Jumlah terbanyak diproduksi adalah {nama_pr.get(utama, utama)} sebanyak {jumlah:.2f} unit.")
    st.subheader("Pemakaian sumber daya dan harga bayangan")
    t = lp["tabel_sd"].copy()
    tampil(t, desimal=2)
    if not bulat:
        top = t.sort_values("Harga bayangan", ascending=False).iloc[0]
        catatan(f"Sumber daya yang paling membatasi adalah <b>{top['Sumber daya']}</b> dengan harga bayangan "
                f"{titik(top['Harga bayangan'], 2)}. Setiap tambahan Rp1 anggaran {top['Sumber daya'].lower()} "
                f"menaikkan keuntungan maksimum sekitar Rp{titik(top['Harga bayangan'], 2)}.")
    else:
        st.caption("Harga bayangan hanya tersedia pada solusi kontinu.")
    if not bulat and st.button("Hitung analisis sensitivitas", help="Cari rentang perubahan satu per satu yang mempertahankan kombinasi produk optimal.",
                               key="hitung_sensitivitas_lp"):
        def batas_komposisi(nilai, pemecah, minimum=0):
            referensi = pemecah(nilai)
            if referensi["status"] != "optimum":
                return minimum, nilai
            aktif = set(referensi["x"].index[referensi["x"].abs() > 1e-6])

            def stabil(uji):
                hasil_uji = pemecah(uji)
                return hasil_uji["status"] == "optimum" and set(
                    hasil_uji["x"].index[hasil_uji["x"].abs() > 1e-6]
                ) == aktif

            if stabil(minimum):
                bawah = minimum
            else:
                luar, dalam = minimum, nilai
                for _ in range(12):
                    tengah = (luar + dalam) / 2
                    if stabil(tengah):
                        dalam = tengah
                    else:
                        luar = tengah
                bawah = dalam

            langkah = max(abs(nilai) * .1, 1)
            aman, luar = nilai, nilai + langkah
            for _ in range(8):
                if not stabil(luar):
                    break
                aman, langkah, luar = luar, langkah * 2, luar + langkah * 2
            else:
                    return bawah, f"sekurangnya Rp{titik(aman)} (batas belum ditemukan)"
            dalam = aman
            for _ in range(12):
                tengah = (dalam + luar) / 2
                if stabil(tengah):
                    dalam = tengah
                else:
                    luar = tengah
            return bawah, dalam

        sensitivitas = []
        for i, baris in d["sumber_daya"].reset_index(drop=True).iterrows():
            nilai = float(baris["anggaran"])

            def pecah_anggaran(uji, idx=i):
                sumber_uji = d["sumber_daya"].copy()
                sumber_uji.iloc[idx, sumber_uji.columns.get_loc("anggaran")] = uji
                return m.solve_lp(d["produk"], d["biaya"], sumber_uji)

            rendah, tinggi = batas_komposisi(nilai, pecah_anggaran)
            sensitivitas.append({"Parameter": f"Anggaran {baris['nama']} (Rp)",
                                 "Batas bawah": f"Rp{titik(rendah)}",
                                 "Batas atas": (tinggi if isinstance(tinggi, str) else f"Rp{titik(tinggi)}")})
        for i, baris in d["produk"].reset_index(drop=True).iterrows():
            nilai = float(baris["keuntungan"])

            def pecah_keuntungan(uji, idx=i):
                produk_uji = d["produk"].copy()
                produk_uji.iloc[idx, produk_uji.columns.get_loc("keuntungan")] = uji
                return m.solve_lp(produk_uji, d["biaya"], d["sumber_daya"])

            rendah, tinggi = batas_komposisi(nilai, pecah_keuntungan)
            sensitivitas.append({"Parameter": f"Keuntungan {baris['nama']} (Rp/unit)",
                                 "Batas bawah": f"Rp{titik(rendah)}",
                                 "Batas atas": (tinggi if isinstance(tinggi, str) else f"Rp{titik(tinggi)}")})
        st.session_state["hasil_sensitivitas_lp"] = {
            "tabel": pd.DataFrame(sensitivitas),
            "masukan": {k: d[k].copy() for k in ("produk", "biaya", "sumber_daya")},
        }
    hasil_sensitivitas = st.session_state.get("hasil_sensitivitas_lp")
    sensitivitas_sesuai = hasil_sensitivitas and all(
        hasil_sensitivitas["masukan"][k].equals(d[k]) for k in ("produk", "biaya", "sumber_daya")
    )
    if not bulat and sensitivitas_sesuai:
        st.caption("Rentang dihitung dengan perubahan satu parameter pada satu waktu. Kombinasi produk optimal tidak berubah di dalam rentang; angka ditaksir secara numerik.")
        st.dataframe(hasil_sensitivitas["tabel"], hide_index=True)


def halaman_gp():
    hero("Metode 2: Goal Programming", "Pemrograman sasaran berprioritas (preemptive) untuk keputusan produksi yang seimbang")
    if not hasil:
        st.warning("Hasil belum tersedia. Lengkapi data sasaran dan sumber daya di Data Master.")
        return
    gp = hasil["gp"]
    if gp["status"] != "optimum":
        st.error("Model sasaran belum memiliki solusi. Periksa target dan anggaran kendala keras di Data Master. "
                 + gp.get("pesan", ""))
        return
    c = st.columns(3)
    c[0].metric("Total produksi", f"{gp['total_unit']} unit/mgg")
    c[1].metric("Keuntungan", rupiah(gp["keuntungan"]))
    c[2].metric("Jumlah sasaran", len(gp["tabel_sasaran"]))
    st.subheader("Solusi produksi")
    x = pd.DataFrame({"Produk": [nama_pr.get(k, k) for k in gp["x"].index], "Solusi kontinu": gp["x_kontinu"].values,
                      "Dipakai (unit)": gp["x"].values})
    a, b = st.columns([1, 1.3])
    with a:
        tampil(x, desimal=2)
    with b:
        tampilkan(grafik_batang(x, "Produk", "Dipakai (unit)", fmt=".0f", tinggi=250))
    if len(gp["x"]):
        utama = gp["x"].idxmax()
        cara_baca(f"Rencana ini menghasilkan {gp['total_unit']} unit dengan keuntungan "
                  f"{rupiah(gp['keuntungan'])}. Produksi terbanyak adalah {nama_pr.get(utama, utama)} "
                  f"sebanyak {gp['x'].loc[utama]:g} unit.")
    st.subheader("Pencapaian sasaran")
    ts = gp["tabel_sasaran"]
    tampil(ts)
    pc = pd.DataFrame({"Sasaran": ts["Prioritas"] + "  " + ts["Sasaran"],
                       "Realisasi terhadap target (%)": (ts["Realisasi (Rp)"] / ts["Target (Rp)"].replace(0, np.nan) * 100).round(1),
                       "Status": ts["Status"]})
    st.caption("Realisasi terhadap target (%). Hijau tercapai, kuning hampir tercapai, merah tidak tercapai.")
    tampilkan(grafik_batang(pc, "Sasaran", "Realisasi terhadap target (%)", horizontal=True, fmt=".1f",
                            warna_kol="Status", tinggi=210))
    st.subheader("Kendala keras")
    tampil(gp["tabel_kendala"])
    with st.expander("Langkah penyelesaian berdasarkan prioritas"):
        st.write("Deviasi prioritas tertinggi diminimalkan lebih dahulu, nilainya dikunci, lalu dilanjutkan ke prioritas berikutnya.")
        tampil(pd.DataFrame(gp["langkah"]).rename(columns={"prioritas": "Prioritas", "deviasi_min": "Deviasi minimum (Rp)"}))
    lembur = ts[ts["d+ (lebih)"] > 0.5]
    if len(lembur):
        r = lembur.iloc[-1]
        catatan(f"Sasaran <b>{r['Sasaran']}</b> terlampaui sebesar {rupiah(r['d+ (lebih)'])}. "
                "Itulah biaya yang harus diterima agar sasaran berprioritas lebih tinggi tercapai.")


def halaman_transport():
    hero("Metode 3: Transportasi", "Distribusi produk jadi dari workshop ke pasar dengan biaya kirim minimum")
    if not hasil:
        st.warning("Hasil belum tersedia. Periksa data produksi di Data Master.")
        return
    if not hasil["tr"]:
        st.warning("Rencana pengiriman belum tersedia karena Goal Programming belum menghasilkan solusi.")
        return
    tr = hasil["tr"]
    if tr["status"] != "optimum":
        st.error("Pengiriman belum dapat dihitung. Pastikan kapasitas workshop, permintaan pasar, dan biaya kirim terisi dengan benar. "
                 + tr.get("pesan", ""))
        return
    st.caption(f"Total pasokan {int(tr['pasokan'].sum())} unit berasal dari hasil goal programming, dan total permintaan {int(tr['permintaan'].sum())} unit.")
    for ct in tr["catatan"]:
        st.warning(ct)
    st.subheader("Tabel masukan (biaya kirim per unit, Rp)")
    masuk = pd.DataFrame(tr["biaya_satuan"], index=tr["nama_s"], columns=tr["nama_d"])
    masuk["Penawaran"] = tr["pasokan"]
    masuk.loc["Permintaan"] = list(tr["permintaan"]) + [tr["pasokan"].sum()]
    tampil(masuk.reset_index().rename(columns={"index": "Dari \\ Ke"}))

    st.subheader("Tahap 1: solusi awal")
    tabs = st.tabs([f"{k}  (Rp{titik(v[1])})" for k, v in tr["awal"].items()])
    for tb, (k, (X, cost)) in zip(tabs, tr["awal"].items()):
        with tb:
            tampil(tabel_transport(X, tr["nama_s"], tr["nama_d"], tr["pasokan"], tr["permintaan"]).reset_index().rename(columns={"index": "Dari \\ Ke"}))
            st.write(f"Total biaya: **{rupiah(cost)}**")
            if k == "VAM":
                baris = []
                for n, it in enumerate(tr["iterasi_vam"], 1):
                    i, j, q = it["alokasi"]
                    baris.append({"Iterasi": n,
                                  "Penalti baris": ", ".join(f"{tr['nama_s'][a]}={titik(b)}" for a, b in it["baris"].items()) or "-",
                                  "Penalti kolom": ", ".join(f"{tr['nama_d'][a]}={titik(b)}" for a, b in it["kolom"].items()) or "-",
                                  "Alokasi": f"{tr['nama_s'][i]} -> {tr['nama_d'][j]} = {q:g}"})
                st.dataframe(pd.DataFrame(baris), hide_index=True)
    st.caption(f"Solusi awal terbaik: **{tr['terbaik_awal']}** dengan biaya {rupiah(tr['awal'][tr['terbaik_awal']][1])}.")

    st.subheader("Tahap 2: solusi optimum dan uji optimalitas")
    opt = tr["optimum"]
    tampil(tabel_transport(opt["X"], tr["nama_s"], tr["nama_d"], tr["pasokan"], tr["permintaan"]).reset_index().rename(columns={"index": "Dari \\ Ke"}))
    awal_vam = tr["awal"]["VAM"][0]
    perubahan = opt["X"] - awal_vam
    pindah = []
    for i, j in zip(*np.where(np.abs(perubahan) > 1e-6)):
        pindah.append({"Rute": f"{tr['nama_s'][i]} -> {tr['nama_d'][j]}",
                       "Perubahan alokasi (unit)": perubahan[i, j]})
    st.subheader("Perbaikan dari VAM dengan stepping stone / MODI")
    biaya_vam = tr["awal"]["VAM"][1]
    penghematan_vam = biaya_vam - opt["biaya"]
    st.write(f"Biaya awal VAM **{rupiah(biaya_vam)}** menjadi **{rupiah(opt['biaya'])}**, "
             f"lebih hemat **{rupiah(penghematan_vam)}** setelah uji indeks perbaikan.")
    if pindah:
        st.caption("Tabel menunjukkan sel yang berubah. Angka positif berarti alokasi bertambah, angka negatif berarti berkurang.")
        tampil(pd.DataFrame(pindah))
        if "Klaten" in tr["nama_s"] and "Probolinggo" in tr["nama_d"]:
            ki, pj = tr["nama_s"].index("Klaten"), tr["nama_d"].index("Probolinggo")
            if abs(perubahan[ki, pj]) > 1e-6:
                if (len(pindah) == 4 and np.isclose(biaya_vam, 1_847_000)
                        and np.isclose(opt["biaya"], 1_821_000)):
                    arah = "bertambah" if perubahan[ki, pj] > 0 else "berkurang"
                    st.info(f"Iterasi 1: alokasi Klaten ke Probolinggo {arah} "
                            f"{abs(perubahan[ki, pj]):g} unit. Biaya turun dari Rp1.847.000 menjadi Rp1.821.000.")
                else:
                    st.info(f"Salah satu sel yang berubah adalah Klaten ke Probolinggo: "
                            f"{perubahan[ki, pj]:+g} unit.")
    else:
        st.success("Solusi awal VAM sudah sama dengan solusi optimum.")
    cara_baca(f"Biaya pengiriman terendah adalah {rupiah(opt['biaya'])}. "
              "Perhatikan perubahan alokasi dari VAM: pemindahan unit ke rute yang lebih murah menurunkan total biaya.")
    c = st.columns(3)
    c[0].metric("Biaya kirim optimum", rupiah(opt["biaya"]))
    c[1].metric("Penghematan dibanding NWC", rupiah(tr["penghematan"]))
    c[2].metric("Persentase penghematan", f"{tr['penghematan_persen']:.1f}%")
    a, b = st.columns(2)
    with a:
        tampil(pd.DataFrame({"Baris": tr["nama_s"], "u": opt["u"]}))
    with b:
        tampil(pd.DataFrame({"Kolom": tr["nama_d"], "v": opt["v"]}))
    idx = pd.DataFrame(opt["indeks"], index=tr["nama_s"], columns=tr["nama_d"])
    st.write("Indeks perbaikan c - (u + v). Semua nilai >= 0 menandakan solusi sudah optimum.")
    tampil(idx.reset_index().rename(columns={"index": "Dari \\ Ke"}))
    st.subheader("Rute pengiriman optimum")
    r = rute_optimum(tr)
    a, b = st.columns([1.1, 1])
    with a:
        tampil(r)
    with b:
        tampilkan(grafik_batang(r[r["Rute"] != "Total"], "Rute", "Jumlah (unit)", horizontal=True, warna=EMAS,
                                fmt=".0f", tinggi=max(200, 38 * (len(r) - 1))))


def halaman_ringkasan():
    hero("Ringkasan Keputusan Terpadu", "Gabungan hasil produksi dan distribusi dalam satu tampilan")
    if not hasil or not hasil["ringkasan"]:
        st.warning("Hasil belum tersedia. Periksa data dan model.")
        return
    r, gp, tr = hasil["ringkasan"], hasil["gp"], hasil["tr"]
    c = st.columns(4)
    c[0].metric("Total produksi", f"{r['total_unit']} unit/mgg")
    c[1].metric("Keuntungan produksi", rupiah(r["keuntungan_produksi"]))
    c[2].metric("Biaya kirim", rupiah(r["biaya_kirim"]))
    c[3].metric("Keuntungan bersih (estimasi)", rupiah(r["keuntungan_bersih"]))
    utama = gp["x"].idxmax() if len(gp["x"]) else None
    paling_banyak = (f" Produksi terbanyak adalah {nama_pr.get(utama, utama)} sebanyak {gp['x'].loc[utama]:g} unit."
                     if utama is not None else "")
    cara_baca(f"Produksi berjumlah {r['total_unit']} unit per minggu dengan keuntungan "
              f"{rupiah(r['keuntungan_produksi'])}. Setelah biaya kirim, keuntungan bersih diperkirakan "
              f"{rupiah(r['keuntungan_bersih'])}.{paling_banyak}")
    st.caption("Keuntungan bersih = keuntungan produksi (goal programming) dikurangi biaya kirim optimum (transportasi). "
               "Keuntungan per unit pada data sudah memperhitungkan biaya sumber daya, sedangkan biaya kirim belum.")
    st.subheader("Alur keputusan")
    st.markdown(
        f"1. **Linear Programming:** keuntungan maksimum teoritis {rupiah(hasil['lp']['Z'])} per minggu.\n"
        f"2. **Goal Programming:** produksi seimbang {gp['total_unit']} unit dengan keuntungan {rupiah(gp['keuntungan'])}.\n"
        f"3. **Transportasi:** {gp['total_unit']} unit dikirim dengan biaya {rupiah(tr['optimum']['biaya'])}.")
    a, b = st.columns(2)
    with a:
        st.subheader("Rencana produksi (unit)")
        x = pd.DataFrame({"Produk": [nama_pr.get(k, k) for k in gp["x"].index], "Unit": gp["x"].values})
        tampilkan(grafik_batang(x, "Produk", "Unit", fmt=".0f", tinggi=280))
    with b:
        st.subheader("Komposisi nilai (Rp juta)")
        v = pd.DataFrame({"Komponen": ["Keuntungan produksi", "Biaya kirim", "Keuntungan bersih"],
                          "Rp juta": [r["keuntungan_produksi"] / 1e6, r["biaya_kirim"] / 1e6, r["keuntungan_bersih"] / 1e6]})
        tampilkan(grafik_batang(v, "Komponen", "Rp juta", fmt=".2f", tinggi=280, warna=EMAS))
    st.subheader("Realisasi mingguan dibanding hasil optimasi")
    lap = d["laporan"].copy()
    if len(lap):
        un = lap[kode_pr].apply(pd.to_numeric, errors="coerce").fillna(0)
        untung = un.to_numpy() @ d["produk"].set_index("kode").loc[kode_pr, "keuntungan"].to_numpy(float)
        tampil(pd.DataFrame({"Mulai": lap["mulai"], "Total unit": un.sum(axis=1).astype(int),
                             "Keuntungan produksi (Rp)": untung, "Biaya lain (Rp)": lap["biaya_lain"],
                             "Keuntungan setelah biaya lain (Rp)": untung - lap["biaya_lain"].astype(float),
                             "Selisih terhadap optimasi (Rp)": gp["keuntungan"] - untung}))
    else:
        st.write("Belum ada laporan mingguan. Tambahkan di Data Master.")
    st.subheader("Unduh laporan")
    c = st.columns(2)
    c[0].download_button("📕 Laporan PDF", cio.export_pdf(d, hasil), "laporan_mebel.pdf", "application/pdf")
    c[1].download_button("📗 Excel lengkap", cio.export_excel(d, hasil), "mebel_lengkap.xlsx",
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if st.button("Salin ringkasan", help="Tampilkan teks ringkas. Gunakan ikon salin pada kotak teks di bawah."):
        st.session_state["tampilkan_ringkasan_salin"] = True
    if st.session_state.get("tampilkan_ringkasan_salin"):
        st.code(ringkasan_teks(r, gp), language=None)
        st.caption("Pilih ikon salin pada kotak untuk menyalin teks ke laporan.")


def halaman_simulasi():
    hero("Simulasi: Bagaimana Jika?", "Ubah target dan anggaran, lihat dampaknya tanpa mengubah data master")
    if not hasil:
        st.warning("Simulasi belum dapat dijalankan. Periksa data dan hasil model terlebih dahulu.")
        return
    base_t = float(d["sasaran"].loc[d["sasaran"]["jenis"] == "keuntungan", "target"].iloc[0]) if (d["sasaran"]["jenis"] == "keuntungan").any() else 5_500_000
    sim = {k: v.copy() for k, v in d.items()}
    col_a, col_b = st.columns([1.2, 1])
    with col_a:
        target = st.number_input("Target keuntungan mingguan (Rp)", value=base_t, step=100_000.0,
                                 help="Ubah target laba. Tidak ada batas tetap agar nilai target besar tetap dapat disimulasikan.")
        sim["sasaran"].loc[sim["sasaran"]["jenis"] == "keuntungan", "target"] = target
    with col_b:
        with st.expander("Anggaran sumber daya", expanded=False):
            for r in d["sumber_daya"].itertuples():
                nilai = st.number_input(f"{r.nama} (Rp)", min_value=0, value=int(r.anggaran), step=10_000,
                                        key=f"sim_{r.kode}", help="Anggaran simulasi untuk satu sumber daya.")
                sim["sumber_daya"].loc[sim["sumber_daya"]["kode"] == r.kode, "anggaran"] = nilai
                sim["sasaran"].loc[(sim["sasaran"]["jenis"] == "sumber_daya") & (sim["sasaran"]["sumber_kode"] == r.kode), "target"] = nilai
    h = hitung_semua(sim, gp_bulat=gp_bulat)
    if not h["ringkasan"]:
        pesan = h["gp"].get("pesan", "") if h.get("gp") else ""
        st.error("Skenario belum menghasilkan solusi. Coba turunkan target keuntungan atau naikkan anggaran "
                 "sumber daya yang menjadi kendala keras. " + pesan)
        return
    a, b = hasil["ringkasan"], h["ringkasan"]
    cols = st.columns(4)
    for col, (judul, kunci, fmt) in zip(cols, [("Total produksi", "total_unit", lambda v: f"{v} unit"),
                                              ("Keuntungan produksi", "keuntungan_produksi", rupiah),
                                              ("Biaya kirim", "biaya_kirim", rupiah),
                                              ("Keuntungan bersih", "keuntungan_bersih", rupiah)]):
        col.metric(judul, fmt(b[kunci]), delta=(f"{b[kunci] - a[kunci]:+,.0f}".replace(",", ".") if b[kunci] != a[kunci] else None))
    for ct in (h["tr"]["catatan"] if h["tr"] else []):
        st.caption(f"Catatan transportasi: {ct}")
    tampil(h["gp"]["tabel_sasaran"])
    nama_skenario = st.text_input("Nama skenario untuk disimpan", key="nama_skenario",
                                  help="Riwayat tersimpan selama sesi aplikasi ini berlangsung.")
    if st.button("Simpan skenario", disabled=not nama_skenario.strip()):
        simpan_skenario(nama_skenario.strip(), b, h["gp"])
        st.success(f"Skenario '{nama_skenario.strip()}' disimpan.")
    riwayat = st.session_state.get("riwayat_skenario", [])
    if riwayat:
        st.subheader("Riwayat skenario")
        tampil(pd.DataFrame([{
            "Nama": item["nama"],
            "Total unit": item["ringkasan"]["total_unit"],
            "Keuntungan (Rp)": item["ringkasan"]["keuntungan_produksi"],
            "Biaya kirim (Rp)": item["ringkasan"]["biaya_kirim"],
            "Keuntungan bersih (Rp)": item["ringkasan"]["keuntungan_bersih"],
        } for item in riwayat]))
        id_ke = [item["id"] for item in riwayat]
        nama_per_id = {item["id"]: f"{index + 1}. {item['nama']}" for index, item in enumerate(riwayat)}
        kiri, kanan = st.columns(2)
        with kiri:
            hapus_id = st.selectbox("Pilih skenario untuk dihapus", id_ke,
                                    format_func=lambda k: nama_per_id[k], key="hapus_skenario")
            if st.button("Hapus skenario terpilih"):
                st.session_state["riwayat_skenario"] = [item for item in riwayat if item["id"] != hapus_id]
                st.rerun()
        if len(riwayat) >= 2:
            with kanan:
                id_a = st.selectbox("Skenario pertama", id_ke, format_func=lambda k: nama_per_id[k], key="banding_a")
                id_b = st.selectbox("Skenario kedua", id_ke, index=1,
                                    format_func=lambda k: nama_per_id[k], key="banding_b")
            if id_a != id_b:
                a_item = next(item for item in riwayat if item["id"] == id_a)
                b_item = next(item for item in riwayat if item["id"] == id_b)
                st.subheader("Perbandingan skenario")
                kolom_a, kolom_b = st.columns(2)
                for kolom, item in ((kolom_a, a_item), (kolom_b, b_item)):
                    kolom.markdown(f"**{item['nama']}**")
                    kolom.metric("Total produksi", f"{item['ringkasan']['total_unit']} unit")
                    kolom.metric("Keuntungan bersih", rupiah(item["ringkasan"]["keuntungan_bersih"]))
                    kolom.write("Produksi per produk")
                    kolom.dataframe(pd.DataFrame({
                        "Kode produk": list(item["produksi"].keys()),
                        "Unit": list(item["produksi"].values()),
                    }), hide_index=True)
    st.subheader("Pengaruh target keuntungan terhadap lembur")
    lo, hi = st.slider("Rentang target (Rp)", 3_000_000, 8_000_000, (4_000_000, 7_000_000), 500_000)
    sw = sweep_target(sim, list(np.arange(lo, hi + 1, 250_000)), gp_bulat=gp_bulat)
    if len(sw):
        sw2 = pd.DataFrame({"Target (Rp juta)": sw["Target keuntungan (Rp)"] / 1e6,
                            "Keuntungan tercapai (Rp juta)": sw["Keuntungan tercapai (Rp)"] / 1e6,
                            "Lembur (Rp ribu)": sw["Lembur / kelebihan upah (Rp)"] / 1e3})
        g1, g2 = st.columns(2)
        with g1:
            st.caption("Keuntungan yang tercapai")
            tampilkan(grafik_garis(sw2, "Target (Rp juta)", "Keuntungan tercapai (Rp juta)", "Rp juta", WARNA))
        with g2:
            st.caption("Kelebihan upah tukang (lembur)")
            tampilkan(grafik_garis(sw2, "Target (Rp juta)", "Lembur (Rp ribu)", "Rp ribu", MERAH))
        tampil(sw)
        st.caption("Semakin tinggi target keuntungan, semakin besar kelebihan upah tukang (lembur) yang harus diterima.")


def halaman_panduan():
    hero("Panduan & Metodologi", "Rumus, asumsi, dan cara membaca hasil ketiga metode")
    st.subheader("Cara memakai aplikasi")
    st.markdown(
        "1. **Data Master:** periksa atau ubah data. Data awal berasal dari Bab 3 laporan.\n"
        "2. **Linear Programming, Goal Programming, Transportasi:** baca hasil tiap metode. Ketiganya dihitung ulang otomatis.\n"
        "3. **Simulasi:** coba target dan anggaran lain tanpa mengubah data master.\n"
        "4. **Ringkasan dan Import & Export:** lihat keputusan terpadu dan unduh laporan (PDF, Excel, JSON, CSV).")
    st.subheader("Keterkaitan ketiga metode")
    catatan("Koefisien goal programming sama dengan linear programming. Total unit hasil goal programming menjadi total "
            "pasokan model transportasi, sehingga jumlah yang diproduksi sama dengan jumlah yang dikirim.")
    with st.expander("1. Linear Programming (maksimasi)", expanded=True):
        st.latex(r"\max Z=\sum_{j} c_j x_j \quad \text{dengan} \quad \sum_{j} a_{ij}x_j \le b_i,\; x_j \ge 0")
        st.markdown("`c_j` keuntungan per unit produk j, `a_ij` biaya sumber daya i per unit produk j, `b_i` anggaran mingguan sumber daya i. "
                    "**Harga bayangan** menunjukkan tambahan keuntungan maksimum untuk setiap tambahan Rp1 anggaran suatu sumber daya. "
                    "Sumber daya dengan harga bayangan terbesar adalah yang paling membatasi produksi.")
    with st.expander("2. Goal Programming (preemptive)"):
        st.latex(r"\min Z=\sum_{k} P_k\,(d_k^{-}\ \text{atau}\ d_k^{+}) \quad \text{dengan} \quad \sum_{j} a_{kj}x_j + d_k^{-} - d_k^{+} = g_k")
        st.markdown("`d-` adalah kekurangan terhadap sasaran dan `d+` adalah kelebihan. Sasaran bertanda `>=` meminimalkan `d-`, "
                    "sasaran bertanda `<=` meminimalkan `d+`. Penyelesaian berurutan menurut prioritas: deviasi prioritas tertinggi "
                    "diminimalkan lebih dahulu, nilainya dikunci, baru lanjut ke prioritas berikutnya. Sumber daya yang bukan sasaran menjadi kendala keras.")
    with st.expander("3. Transportasi"):
        st.latex(r"\min Z=\sum_{i}\sum_{j} c_{ij}x_{ij} \quad \text{dengan} \quad \sum_{j}x_{ij}=s_i,\; \sum_{i}x_{ij}=d_j,\; x_{ij}\ge 0")
        st.markdown("Solusi awal dicari dengan **North-West Corner**, **Least Cost**, dan **VAM**. Solusi optimum diuji dengan nilai "
                    "`u` dan `v`: seluruh indeks perbaikan `c - (u + v)` bernilai nol atau positif berarti solusi sudah optimum. "
                    "Bila total pasokan tidak sama dengan total permintaan, aplikasi menambahkan pasar atau workshop dummy.")
    st.subheader("Glosarium")
    st.markdown(
        "- **Harga bayangan:** perkiraan kenaikan keuntungan maksimum jika anggaran suatu sumber daya ditambah Rp1, selama kondisi model tetap sama.\n"
        "- **Deviasi:** selisih antara target dan hasil. Deviasi `d-` berarti target kurang, sedangkan `d+` berarti hasil lebih.\n"
        "- **VAM (Vogel's Approximation Method):** cara menyusun solusi awal pengiriman dengan melihat selisih dua ongkos terkecil.\n"
        "- **Kendala keras:** batas yang wajib dipenuhi dan tidak boleh dilanggar, misalnya anggaran sumber daya yang bukan sasaran.")
    with st.expander("Asumsi dan keterbatasan"):
        st.markdown(
            "- Hubungan antara jumlah produksi dan pemakaian sumber daya bersifat linear (proporsional).\n"
            "- Produk berupa unit utuh, sehingga solusi pecahan dibulatkan lalu diuji ulang. Pembulatan dapat menggeser capaian sasaran sedikit.\n"
            "- Keuntungan per unit sudah memperhitungkan biaya sumber daya. Biaya kirim dihitung terpisah pada keuntungan bersih.\n"
            "- Data di aplikasi publik dipakai bersama. Supabase opsional tersedia untuk menyimpan perubahan secara permanen.")
    st.markdown('<div class="foot">Linear Programming · Goal Programming · Transportasi</div>', unsafe_allow_html=True)


PAGES = {
    "Beranda": st.Page(halaman_beranda, title="Beranda", icon=":material/home:"),
    "Ringkasan": st.Page(halaman_ringkasan, title="Ringkasan", icon=":material/assessment:"),
    "Linear Programming": st.Page(halaman_lp, title="Linear Programming", icon=":material/show_chart:"),
    "Goal Programming": st.Page(halaman_gp, title="Goal Programming", icon=":material/flag:"),
    "Transportasi": st.Page(halaman_transport, title="Transportasi", icon=":material/local_shipping:"),
    "Simulasi": st.Page(halaman_simulasi, title="Simulasi", icon=":material/science:"),
    "Data Master": st.Page(halaman_data, title="Data Master", icon=":material/table_view:"),
    "Import & Export": st.Page(halaman_io, title="Import & Export", icon=":material/import_export:"),
    "Panduan": st.Page(halaman_panduan, title="Panduan", icon=":material/menu_book:"),
}
nav = st.navigation({
    "": [PAGES["Beranda"]],
    "Analisis": [PAGES["Ringkasan"], PAGES["Linear Programming"], PAGES["Goal Programming"],
                 PAGES["Transportasi"], PAGES["Simulasi"],
                 st.Page(halaman_kalkulator, title="Kalkulator", icon=":material/calculate:")],
    "Data": [PAGES["Data Master"], PAGES["Import & Export"]],
    "Bantuan": [PAGES["Panduan"]],
}, position="sidebar")

if _pin_aktif:
    with st.sidebar:
        st.text_input("Kode admin (untuk mengubah data)", type="password", key="kode_admin",
                      help="Masukkan kode admin yang diatur pada Secrets untuk mengubah data.")
        st.caption("Mode admin aktif." if admin_ok() else "Mode lihat saja.")

nav.run()
