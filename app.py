"""Sistem Pendukung Keputusan Produksi dan Distribusi Usaha Mebel.

Menyambungkan tiga metode (Linear Programming, Goal Programming, Transportasi)
dengan data master yang bisa diubah (CRUD), import/export data, dan laporan unduhan.
Jalankan:  streamlit run app.py
"""
import numpy as np
import pandas as pd
import streamlit as st

from core import db, io as cio, models as m
from core.pipeline import hitung_semua, rupiah, rute_optimum, sweep_target, tabel_transport

st.set_page_config(page_title="Sistem Optimasi Mebel", page_icon="🪵", layout="wide")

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


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------
d = db.muat_semua()
kode_pr = d["produk"]["kode"].astype(str).tolist()
nama_pr = dict(zip(d["produk"]["kode"], d["produk"]["nama"]))

st.sidebar.title("🪵 Sistem Optimasi Mebel")
halaman = st.sidebar.radio("Menu", ["Beranda", "Data Master", "Import & Export", "Linear Programming",
                                    "Goal Programming", "Transportasi", "Ringkasan", "Simulasi"])
gp_bulat = st.sidebar.checkbox("Bulatkan solusi goal programming", value=True,
                               help="Produk berupa unit utuh, sehingga solusi pecahan dibulatkan lalu diuji ulang (seperti pada laporan).")
st.sidebar.caption("Total unit hasil goal programming otomatis menjadi total pasokan pada model transportasi.")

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
    df = df.copy()
    df = df.dropna(how="all")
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
    if nama == "biaya":
        for c in df.columns:
            if c != "kode_produk":
                df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    if nama == "ongkos":
        for c in df.columns:
            if c != "workshop":
                df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    return df.reset_index(drop=True)


def simpan_tabel(nama, df, kunci_ulang=True):
    baru = {**d, nama: bersihkan(nama, df)}
    baru = db.rapikan(baru)
    err = cio.validasi(baru)
    if err:
        st.error("Perubahan belum disimpan:\n\n" + "\n".join(f"- {e}" for e in err))
        return
    db.simpan_semua(baru)
    st.session_state["pesan"] = f"Tabel '{nama}' berhasil disimpan."
    st.rerun()


# --------------------------------------------------------------------------
# Halaman
# --------------------------------------------------------------------------
def halaman_beranda():
    st.title("Sistem Pendukung Keputusan Usaha Mebel Kayu")
    st.write("Aplikasi ini menyambungkan tiga metode riset operasi dalam satu alur keputusan, "
             "mulai dari apa yang diproduksi sampai ke mana produk dikirim.")
    k1, k2, k3 = st.columns(3)
    k1.info("**1. Linear Programming**\n\nBerapa produksi yang memberi keuntungan maksimum dengan sumber daya terbatas.")
    k2.info("**2. Goal Programming**\n\nKeputusan produksi yang menyeimbangkan beberapa sasaran menurut prioritas.")
    k3.info("**3. Transportasi**\n\nPengiriman total produksi dari workshop ke pasar dengan biaya kirim terkecil.")
    st.caption("Hubungan data: koefisien Goal Programming sama dengan Linear Programming, "
               "dan total unit hasil Goal Programming menjadi total pasokan Transportasi.")
    st.subheader("Kondisi data saat ini")
    c = st.columns(5)
    c[0].metric("Produk", len(d["produk"]))
    c[1].metric("Sumber daya", len(d["sumber_daya"]))
    c[2].metric("Sasaran", len(d["sasaran"]))
    c[3].metric("Workshop", len(d["workshop"]))
    c[4].metric("Pasar", len(d["pasar"]))
    if hasil and hasil["ringkasan"]:
        r = hasil["ringkasan"]
        st.subheader("Hasil terkini")
        c = st.columns(4)
        c[0].metric("Total produksi (per minggu)", f"{r['total_unit']} unit")
        c[1].metric("Keuntungan produksi", rupiah(r["keuntungan_produksi"]))
        c[2].metric("Biaya kirim", rupiah(r["biaya_kirim"]))
        c[3].metric("Keuntungan bersih", rupiah(r["keuntungan_bersih"]))
    st.markdown("**Cara memakai:** (1) cek atau ubah data di *Data Master*, atau muat dari file di *Import & Export*; "
                "(2) lihat hasil tiap metode; (3) unduh laporan di *Ringkasan* atau *Import & Export*.")


def halaman_data():
    st.title("Data Master (CRUD)")
    st.caption("Ubah isi tabel langsung, tambah baris dengan baris kosong di bagian bawah, atau hapus baris "
               "(pilih baris lalu tekan Delete). Klik **Simpan** agar perubahan tersimpan ke database.")
    pesan_flash()
    tab = st.tabs(["Pengaturan", "Sumber daya", "Produk", "Biaya per unit", "Sasaran GP",
                   "Workshop", "Pasar", "Biaya kirim", "Laporan mingguan"])
    peng = db.pengaturan_dict(d["pengaturan"])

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
        st.caption("Catatan realisasi produksi tiap minggu. Dipakai pada halaman Ringkasan untuk dibandingkan dengan hasil optimasi.")
        e = st.data_editor(d["laporan"], num_rows="dynamic", key="e_lp", hide_index=True, column_config={
            "mulai": st.column_config.TextColumn("mulai (YYYY-MM-DD)"),
            "biaya_lain": st.column_config.NumberColumn("biaya lain (Rp)", step=10000)})
        if st.button("Simpan laporan"):
            simpan_tabel("laporan", e)


def halaman_io():
    st.title("Import & Export Data")
    pesan_flash()
    st.subheader("Unduh")
    c = st.columns(4)
    if hasil:
        c[0].download_button("Excel lengkap (data + hasil)", cio.export_excel(d, hasil), "mebel_lengkap.xlsx",
                             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        c[2].download_button("Laporan PDF", cio.export_pdf(d, hasil), "laporan_mebel.pdf", "application/pdf")
    c[1].download_button("JSON (db_mebel.json)", cio.export_json(d), "db_mebel.json", "application/json")
    tabel = c[3].selectbox("CSV per tabel", db.TABEL)
    c[3].download_button("Unduh CSV", cio.df_ke_csv(d[tabel]), f"{tabel}.csv", "text/csv")

    st.subheader("Import")
    st.caption("Gunakan berkas hasil unduhan di atas sebagai templat. Excel: nama sheet sama dengan nama tabel. "
               "JSON: struktur db_mebel.json (pengaturan, sumber_daya, produk, laporan, opsional sasaran, workshop, pasar, ongkos).")
    f = st.file_uploader("Pilih berkas .xlsx atau .json", type=["xlsx", "json"])
    if f is not None:
        try:
            if f.name.lower().endswith(".json"):
                baru = cio.import_json(f.getvalue().decode("utf-8"), d)
            else:
                baru = cio.import_excel(f.getvalue(), d)
            err = cio.validasi(baru)
            if err:
                st.error("Berkas terbaca tetapi datanya tidak valid:\n\n" + "\n".join(f"- {e}" for e in err))
            else:
                st.success("Berkas valid. Pratinjau:")
                st.write(f"{len(baru['produk'])} produk, {len(baru['sumber_daya'])} sumber daya, "
                         f"{len(baru['workshop'])} workshop, {len(baru['pasar'])} pasar, {len(baru['laporan'])} laporan.")
                tampil(baru["produk"])
                if st.button("Terapkan ke database (menimpa data saat ini)"):
                    db.simpan_semua(baru)
                    st.session_state["pesan"] = "Data berhasil diimpor."
                    st.rerun()
        except Exception as ex:  # noqa: BLE001
            st.error(f"Berkas tidak dapat dibaca: {ex}")

    st.subheader("Kembalikan data awal")
    if st.checkbox("Saya mengerti semua data saat ini akan diganti dengan data awal dari Bab 3"):
        if st.button("Reset ke data awal"):
            db.reset_ke_awal()
            st.session_state["pesan"] = "Data dikembalikan ke data awal."
            st.rerun()


def halaman_lp():
    st.title("Metode 1: Linear Programming (Maksimasi)")
    if not hasil:
        return
    bulat = st.checkbox("Cari solusi bilangan bulat optimal (Integer Programming)", value=False)
    lp = hasil["lp"] if not bulat else m.solve_lp(d["produk"], d["biaya"], d["sumber_daya"], bulat=True)
    if lp["status"] != "optimum":
        st.error(lp.get("pesan", "Model tidak layak."))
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
    tampil(x, desimal=0 if bulat else 2)
    st.bar_chart(x, x="Produk", y="Jumlah (unit)", sort=False)
    st.subheader("Pemakaian sumber daya dan harga bayangan")
    t = lp["tabel_sd"].copy()
    tampil(t, desimal=2)
    if not bulat:
        top = t.sort_values("Harga bayangan", ascending=False).iloc[0]
        st.info(f"Sumber daya yang paling membatasi adalah **{top['Sumber daya']}** dengan harga bayangan "
                f"{titik(top['Harga bayangan'], 2)}. Artinya, setiap tambahan Rp1 anggaran {top['Sumber daya'].lower()} "
                f"menaikkan keuntungan maksimum sekitar Rp{titik(top['Harga bayangan'], 2)}.")
    else:
        st.caption("Harga bayangan hanya tersedia pada solusi kontinu.")


def halaman_gp():
    st.title("Metode 2: Goal Programming (Preemptive)")
    if not hasil:
        return
    gp = hasil["gp"]
    if gp["status"] != "optimum":
        st.error(gp.get("pesan", "Model tidak layak."))
        return
    c = st.columns(3)
    c[0].metric("Total produksi (per minggu)", f"{gp['total_unit']} unit")
    c[1].metric("Keuntungan", rupiah(gp["keuntungan"]))
    c[2].metric("Jumlah sasaran", len(gp["tabel_sasaran"]))
    st.subheader("Solusi produksi")
    x = pd.DataFrame({"Produk": [nama_pr.get(k, k) for k in gp["x"].index], "Solusi kontinu": gp["x_kontinu"].values,
                      "Dipakai (unit)": gp["x"].values})
    tampil(x, desimal=2)
    st.subheader("Pencapaian sasaran")
    ts = gp["tabel_sasaran"]
    tampil(ts)
    persen = (ts["Realisasi (Rp)"] / ts["Target (Rp)"].replace(0, np.nan) * 100).rename("Realisasi terhadap target (%)")
    st.caption("Grafik: realisasi terhadap target. Garis 100 berarti tepat pada target.")
    st.bar_chart(pd.DataFrame({"Sasaran": ts["Prioritas"] + " " + ts["Sasaran"], "Realisasi terhadap target (%)": persen}),
                 x="Sasaran", y="Realisasi terhadap target (%)", sort=False)
    st.subheader("Kendala keras")
    tampil(gp["tabel_kendala"])
    with st.expander("Langkah penyelesaian berdasarkan prioritas"):
        st.write("Deviasi prioritas tertinggi diminimalkan lebih dahulu, nilainya dikunci, lalu dilanjutkan ke prioritas berikutnya.")
        tampil(pd.DataFrame(gp["langkah"]).rename(columns={"prioritas": "Prioritas", "deviasi_min": "Deviasi minimum (Rp)"}))
    lembur = ts[ts["d+ (lebih)"] > 0.5]
    if len(lembur):
        r = lembur.iloc[-1]
        st.info(f"Sasaran **{r['Sasaran']}** terlampaui sebesar {rupiah(r['d+ (lebih)'])}. "
                "Itulah biaya yang harus diterima agar sasaran berprioritas lebih tinggi tercapai.")


def halaman_transport():
    st.title("Metode 3: Transportasi")
    if not hasil or not hasil["tr"]:
        return
    tr = hasil["tr"]
    if tr["status"] != "optimum":
        st.error(tr.get("pesan", "Model tidak layak."))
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
    c = st.columns(3)
    c[0].metric("Biaya kirim optimum", rupiah(opt["biaya"]))
    c[1].metric("Penghematan dibanding NWC", rupiah(tr["penghematan"]))
    c[2].metric("Persentase penghematan", f"{tr['penghematan_persen']:.1f}%")
    uv = pd.DataFrame({"Baris": tr["nama_s"], "u": opt["u"]})
    uv2 = pd.DataFrame({"Kolom": tr["nama_d"], "v": opt["v"]})
    a, b = st.columns(2)
    with a:
        tampil(uv)
    with b:
        tampil(uv2)
    idx = pd.DataFrame(opt["indeks"], index=tr["nama_s"], columns=tr["nama_d"])
    st.write("Indeks perbaikan c - (u + v). Semua nilai >= 0 menandakan solusi sudah optimum.")
    tampil(idx.reset_index().rename(columns={"index": "Dari \\ Ke"}))
    st.subheader("Rute pengiriman optimum")
    r = rute_optimum(tr)
    tampil(r)
    st.bar_chart(r[r["Rute"] != "Total"], x="Rute", y="Jumlah (unit)", sort=False)


def halaman_ringkasan():
    st.title("Ringkasan Keputusan Terpadu")
    if not hasil or not hasil["ringkasan"]:
        st.warning("Hasil belum tersedia. Periksa data dan model.")
        return
    r, gp, tr = hasil["ringkasan"], hasil["gp"], hasil["tr"]
    c = st.columns(4)
    c[0].metric("Total produksi (per minggu)", f"{r['total_unit']} unit")
    c[1].metric("Keuntungan produksi", rupiah(r["keuntungan_produksi"]))
    c[2].metric("Biaya kirim", rupiah(r["biaya_kirim"]))
    c[3].metric("Keuntungan bersih (estimasi)", rupiah(r["keuntungan_bersih"]))
    st.caption("Keuntungan bersih = keuntungan produksi (goal programming) dikurangi biaya kirim optimum (transportasi). "
               "Keuntungan per unit pada data sudah memperhitungkan biaya sumber daya, sedangkan biaya kirim belum.")
    st.subheader("Alur keputusan")
    st.markdown(
        f"1. **Linear Programming:** keuntungan maksimum teoritis {rupiah(hasil['lp']['Z'])} per minggu.\n"
        f"2. **Goal Programming:** produksi seimbang {gp['total_unit']} unit dengan keuntungan {rupiah(gp['keuntungan'])}.\n"
        f"3. **Transportasi:** {gp['total_unit']} unit dikirim dengan biaya {rupiah(tr['optimum']['biaya'])}.")
    st.subheader("Rencana produksi per produk")
    x = pd.DataFrame({"Produk": [nama_pr.get(k, k) for k in gp["x"].index], "Unit": gp["x"].values})
    st.bar_chart(x, x="Produk", y="Unit", sort=False)
    st.subheader("Realisasi mingguan dibanding hasil optimasi")
    lap = d["laporan"].copy()
    if len(lap):
        un = lap[kode_pr].apply(pd.to_numeric, errors="coerce").fillna(0)
        untung = un.to_numpy() @ d["produk"].set_index("kode").loc[kode_pr, "keuntungan"].to_numpy(float)
        tabel = pd.DataFrame({"Mulai": lap["mulai"], "Total unit": un.sum(axis=1).astype(int),
                              "Keuntungan produksi (Rp)": untung, "Biaya lain (Rp)": lap["biaya_lain"],
                              "Keuntungan setelah biaya lain (Rp)": untung - lap["biaya_lain"].astype(float),
                              "Selisih terhadap optimasi (Rp)": gp["keuntungan"] - untung})
        tampil(tabel)
    else:
        st.write("Belum ada laporan mingguan. Tambahkan di Data Master.")
    st.subheader("Unduh")
    c = st.columns(2)
    c[0].download_button("Laporan PDF", cio.export_pdf(d, hasil), "laporan_mebel.pdf", "application/pdf")
    c[1].download_button("Excel lengkap", cio.export_excel(d, hasil), "mebel_lengkap.xlsx",
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def halaman_simulasi():
    st.title("Simulasi: Bagaimana Jika?")
    if not hasil:
        return
    st.write("Ubah target dan anggaran, lalu lihat dampaknya pada goal programming dan keuntungan bersih. Data master tidak berubah.")
    base_t = float(d["sasaran"].loc[d["sasaran"]["jenis"] == "keuntungan", "target"].iloc[0]) if (d["sasaran"]["jenis"] == "keuntungan").any() else 5_500_000
    c = st.columns(2)
    target = c[0].slider("Target keuntungan mingguan (Rp)", 3_000_000, 8_000_000, int(base_t), 100_000)
    sim = {k: v.copy() for k, v in d.items()}
    sim["sasaran"].loc[sim["sasaran"]["jenis"] == "keuntungan", "target"] = target
    with c[1]:
        for r in d["sumber_daya"].itertuples():
            nilai = st.number_input(f"Anggaran {r.nama} (Rp)", min_value=0, value=int(r.anggaran), step=10_000, key=f"sim_{r.kode}")
            sim["sumber_daya"].loc[sim["sumber_daya"]["kode"] == r.kode, "anggaran"] = nilai
            sim["sasaran"].loc[(sim["sasaran"]["jenis"] == "sumber_daya") & (sim["sasaran"]["sumber_kode"] == r.kode), "target"] = nilai
    h = hitung_semua(sim, gp_bulat=gp_bulat)
    if not h["ringkasan"]:
        st.error("Skenario ini tidak layak dihitung.")
        return
    a, b = hasil["ringkasan"], h["ringkasan"]
    cols = st.columns(4)
    for col, (judul, kunci, fmt) in zip(cols, [("Total produksi", "total_unit", lambda v: f"{v} unit"),
                                              ("Keuntungan produksi", "keuntungan_produksi", rupiah),
                                              ("Biaya kirim", "biaya_kirim", rupiah),
                                              ("Keuntungan bersih", "keuntungan_bersih", rupiah)]):
        col.metric(judul, fmt(b[kunci]), delta=(f"{b[kunci] - a[kunci]:+,.0f}".replace(",", ".") if b[kunci] != a[kunci] else None))
    tampil(h["gp"]["tabel_sasaran"])
    st.subheader("Pengaruh target keuntungan terhadap lembur")
    lo, hi = st.slider("Rentang target (Rp)", 3_000_000, 8_000_000, (4_000_000, 7_000_000), 500_000)
    sw = sweep_target(sim, list(np.arange(lo, hi + 1, 250_000)), gp_bulat=gp_bulat)
    if len(sw):
        st.line_chart(sw.set_index("Target keuntungan (Rp)")[["Keuntungan tercapai (Rp)", "Lembur / kelebihan upah (Rp)"]])
        tampil(sw)
        st.caption("Semakin tinggi target keuntungan, semakin besar kelebihan upah tukang (lembur) yang harus diterima.")


{
    "Beranda": halaman_beranda, "Data Master": halaman_data, "Import & Export": halaman_io,
    "Linear Programming": halaman_lp, "Goal Programming": halaman_gp, "Transportasi": halaman_transport,
    "Ringkasan": halaman_ringkasan, "Simulasi": halaman_simulasi,
}[halaman]()
