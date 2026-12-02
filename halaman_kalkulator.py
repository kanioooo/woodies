"""Kalkulator usaha mandiri, seluruh kasus disimpan di sesi pengunjung."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import kalkulator as kal


def halaman_kalkulator():
    st.markdown("""
    <style>
    .kal-banner{background:linear-gradient(120deg,#3B2A1A,#6B4423,#A9753A);color:#fff;
    padding:1.15rem 1.4rem;border-radius:14px;margin-bottom:1rem}
    .kal-banner h1{color:#fff;margin:0}
    .kal-bantuan{background:#F1E9DC;border-left:4px solid #C8963E;padding:.7rem 1rem;
    border-radius:8px;color:#3B2A1A;margin:.5rem 0 1rem}
    </style>
    <div class="kal-banner"><h1>Kalkulator</h1></div>
    """, unsafe_allow_html=True)
    st.caption("Susun kasus usaha sendiri. Data hanya tersimpan di sesi browser ini, tidak mengubah data aplikasi utama.")

    if "kal_kasus" not in st.session_state:
        st.session_state["kal_kasus"] = kal.kasus_kosong()
    if "kal_revisi" not in st.session_state:
        st.session_state["kal_revisi"] = 0
    for kunci in ("kal_hasil_lp", "kal_hasil_gp", "kal_hasil_transportasi"):
        st.session_state.setdefault(kunci, None)

    kasus = st.session_state["kal_kasus"]
    sebelum = kal.ekspor_json(kasus)
    revisi = st.session_state["kal_revisi"]
    tab_usaha, tab_sumber, tab_hasil, tab_gp, tab_transportasi, tab_unduh = st.tabs([
        "Usaha dan Produk", "Sumber Daya", "Hasil", "Goal Programming",
        "Transportasi", "Simpan dan Unduh",
    ])

    with tab_usaha:
        kasus["usaha"] = st.text_input(
            "Nama usaha", value=kasus.get("usaha", ""), key=f"kal_nama_usaha_{revisi}",
            help="Nama ini hanya muncul pada laporan kalkulator pribadi Anda.",
        )
        st.markdown(
            '<div class="kal-bantuan">Masukkan harga jual dan biaya untuk satu unit. '
            'Keuntungan per unit dihitung otomatis sebagai harga jual dikurangi biaya.</div>',
            unsafe_allow_html=True,
        )
        produk = st.data_editor(
            kal.frame_produk(kasus), num_rows="dynamic", hide_index=True,
            key=f"kal_produk_{revisi}",
            column_config={
                "kal_id": None,
                "nama": st.column_config.TextColumn("Nama produk", required=True),
                "harga_jual": st.column_config.NumberColumn(
                    "Harga jual per unit (Rp)", min_value=0, step=500,
                    help="Harga jual untuk satu unit produk.",
                ),
                "biaya_unit": st.column_config.NumberColumn(
                    "Biaya per unit (Rp)", min_value=0, step=500,
                    help="Biaya langsung untuk membuat satu unit produk.",
                ),
                "keuntungan_unit": st.column_config.NumberColumn(
                    "Keuntungan per unit (Rp)", disabled=True,
                ),
            },
        )
        kasus = kal.sinkron_produk(kasus, produk)
        hapus_produk = st.multiselect(
            "Produk yang akan dihapus", options=[item["kode"] for item in kasus["produk"]],
            format_func=lambda kode: next(
                (item["nama"] or "Produk tanpa nama" for item in kasus["produk"] if item["kode"] == kode), kode,
            ),
            key=f"kal_hapus_produk_{revisi}",
            help="Pilih satu atau beberapa produk sebelum menekan tombol hapus.",
        )
        tambah, hapus = st.columns(2)
        if tambah.button("Tambah produk", key="kal_tambah_produk", help="Tambahkan baris produk untuk diisi."):
            kasus["produk"].append({
                "kode": kal.id_baru(), "nama": "", "harga_jual": 0, "biaya_unit": 0,
            })
            kal.sinkron_produk(kasus, kal.frame_produk(kasus))
            st.session_state["kal_kasus"] = kasus
            st.session_state["kal_revisi"] += 1
            st.rerun()
        if hapus.button("Hapus produk terpilih", key="kal_hapus_produk_tombol",
                        disabled=not hapus_produk, help="Produk terpilih dan pemakaiannya akan dihapus."):
            kasus["produk"] = [item for item in kasus["produk"] if item["kode"] not in hapus_produk]
            kal.sinkron_produk(kasus, kal.frame_produk(kasus))
            st.session_state["kal_kasus"] = kasus
            st.session_state["kal_revisi"] += 1
            st.rerun()

    with tab_sumber:
        st.subheader("Daftar sumber daya")
        sumber = st.data_editor(
            kal.frame_sumber(kasus), num_rows="dynamic", hide_index=True,
            key=f"kal_sumber_{revisi}",
            column_config={
                "kal_id": None,
                "nama": st.column_config.TextColumn("Nama sumber daya", required=True),
                "satuan": st.column_config.TextColumn(
                    "Satuan", help="Misalnya kilogram, liter, jam, atau unit.",
                ),
                "persediaan": st.column_config.NumberColumn(
                    "Persediaan tersedia", min_value=0, step=1,
                    help="Jumlah yang tersedia untuk seluruh produksi.",
                ),
            },
        )
        kasus = kal.sinkron_sumber(kasus, sumber)
        hapus_sumber = st.multiselect(
            "Sumber daya yang akan dihapus", options=[item["kode"] for item in kasus["sumber_daya"]],
            format_func=lambda kode: next(
                (item["nama"] or "Sumber daya tanpa nama" for item in kasus["sumber_daya"]
                 if item["kode"] == kode), kode,
            ),
            key=f"kal_hapus_sumber_{revisi}",
        )
        tambah, hapus = st.columns(2)
        if tambah.button("Tambah sumber daya", key="kal_tambah_sumber",
                         help="Tambahkan persediaan baru dan isi pemakaian per produk."):
            kasus["sumber_daya"].append({
                "kode": kal.id_baru(), "nama": "", "satuan": "", "persediaan": 0,
            })
            kal.sinkron_sumber(kasus, kal.frame_sumber(kasus))
            st.session_state["kal_kasus"] = kasus
            st.session_state["kal_revisi"] += 1
            st.rerun()
        if hapus.button("Hapus sumber daya terpilih", key="kal_hapus_sumber_tombol",
                        disabled=not hapus_sumber, help="Hapus sumber daya dan seluruh pemakaiannya."):
            kasus["sumber_daya"] = [
                item for item in kasus["sumber_daya"] if item["kode"] not in hapus_sumber
            ]
            kal.sinkron_sumber(kasus, kal.frame_sumber(kasus))
            st.session_state["kal_kasus"] = kasus
            st.session_state["kal_revisi"] += 1
            st.rerun()

        st.subheader("Pemakaian per unit produk")
        st.caption("Isi jumlah setiap bahan yang dipakai untuk membuat satu unit produk.")
        nama_produk = {item["kode"]: item["nama"] or "Produk" for item in kasus["produk"]}
        konfigurasi = {
            "kal_id": None,
            "sumber_daya": st.column_config.TextColumn("Sumber daya", disabled=True),
            "satuan": st.column_config.TextColumn("Satuan", disabled=True),
        }
        for kode, nama in nama_produk.items():
            konfigurasi[kode] = st.column_config.NumberColumn(
                nama, min_value=0, step=1,
                help=f"Jumlah sumber daya yang dipakai untuk satu unit {nama.lower()}.",
            )
        pemakaian = st.data_editor(
            kal.frame_pemakaian(kasus), num_rows="fixed", hide_index=True,
            key=f"kal_pemakaian_{revisi}", disabled=["sumber_daya", "satuan"],
            column_config=konfigurasi,
        )
        kasus = kal.sinkron_pemakaian(kasus, pemakaian)

    with tab_hasil:
        st.subheader("Optimasi Linear Programming")
        bulat = st.checkbox(
            "Bulatkan ke bilangan bulat", value=False, key="kal_bulat",
            help="Gunakan opsi ini bila jumlah produk wajib berupa unit utuh.",
        )
        if st.button("Hitung", type="primary", key="kal_hitung_lp",
                     help="Cari kombinasi produk dengan keuntungan terbesar sesuai persediaan."):
            hasil_lp = kal.hitung_lp(kasus, bulat=bulat)
            st.session_state["kal_hasil_lp"] = hasil_lp
        hasil_lp = st.session_state.get("kal_hasil_lp")
        if hasil_lp:
            if hasil_lp["status"] == "optimum":
                st.metric("Total keuntungan maksimum", kal.format_rupiah(hasil_lp["Z"]))
                produk_nama = {item["kode"]: item["nama"] for item in kasus["produk"]}
                tabel_produksi = pd.DataFrame({
                    "Produk": [produk_nama.get(kode, kode) for kode in hasil_lp["x"].index],
                    "Jumlah produksi (unit)": hasil_lp["x"].values,
                })
                st.dataframe(tabel_produksi, hide_index=True)
                st.bar_chart(tabel_produksi.set_index("Produk"), color="#8A5A2B")
                st.subheader("Pemakaian dan sisa sumber daya")
                st.dataframe(hasil_lp["tabel_sd"], hide_index=True)
                tabel_sd = hasil_lp["tabel_sd"]
                if len(tabel_sd) and tabel_sd["Harga bayangan"].notna().any():
                    pembatas = tabel_sd.loc[tabel_sd["Harga bayangan"].idxmax()]
                    if float(pembatas["Harga bayangan"]) > 0:
                        st.info(
                            f"Sumber daya yang paling membatasi adalah {pembatas['Sumber daya']}. "
                            f"Setiap tambahan satu satuan persediaan dapat menambah keuntungan sekitar "
                            f"Rp{float(pembatas['Harga bayangan']):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                            + ", selama kondisi lain tetap sama."
                        )
                    else:
                        st.info("Dengan persediaan saat ini, tidak ada sumber daya yang membatasi keuntungan.")
                produk_terbanyak = hasil_lp["x"].idxmax()
                st.info(
                    f"Produksi terbanyak adalah {produk_nama.get(produk_terbanyak, produk_terbanyak)} "
                    f"sebanyak {hasil_lp['x'].loc[produk_terbanyak]:g} unit. "
                    f"Keuntungan maksimum diperkirakan {kal.format_rupiah(hasil_lp['Z'])}."
                )
            elif hasil_lp["status"] == "tidak_valid":
                st.warning("Data belum siap dihitung. " + " ".join(hasil_lp["pesan"]))
            else:
                pesan = str(hasil_lp.get("pesan", ""))
                if "unbounded" in pesan.lower():
                    st.warning(
                        "Keuntungan tidak memiliki batas maksimum. Periksa apakah setiap produk memakai "
                        "setidaknya satu sumber daya dan pastikan jumlah persediaan sudah diisi."
                    )
                else:
                    st.warning(
                        "Kombinasi produksi belum ditemukan. Periksa kembali persediaan dan pemakaian "
                        "sumber daya. Rincian solver: " + pesan
                    )
        else:
            st.info("Isi produk, sumber daya, dan pemakaian terlebih dahulu, lalu tekan Hitung.")

    with tab_gp:
        with st.expander("Pengaturan dan hasil Goal Programming", expanded=True):
            st.caption("Sasaran disusun menurut prioritas. Tambahkan baris kosong di bawah tabel. Sasaran sumber daya memilih satu persediaan.")
            sumber_opsi = list(dict.fromkeys(
                item["nama"] for item in kasus["sumber_daya"] if item.get("nama")
            ))
            sasaran = st.data_editor(
                kal.frame_sasaran(kasus), num_rows="dynamic", hide_index=True,
                key=f"kal_sasaran_{revisi}",
                column_config={
                    "kal_id": None,
                    "nama": st.column_config.TextColumn("Nama sasaran", required=True),
                    "jenis": st.column_config.SelectboxColumn(
                        "Jenis", options=["keuntungan", "sumber_daya"], required=True,
                        help="Pilih sasaran keuntungan atau batas suatu sumber daya.",
                    ),
                    "sumber_kode": st.column_config.SelectboxColumn(
                        "Sumber daya", options=sumber_opsi,
                        help="Dipakai untuk sasaran jenis sumber daya.",
                    ),
                    "target": st.column_config.NumberColumn("Target", min_value=0, step=1),
                    "arah": st.column_config.SelectboxColumn("Arah", options=[">=", "<="], required=True),
                    "prioritas": st.column_config.NumberColumn("Prioritas", min_value=1, step=1),
                },
            )
            kasus = kal.sinkron_sasaran(kasus, sasaran)
            pilihan_hapus = st.multiselect(
                "Sasaran yang akan dihapus", [item["kode"] for item in kasus["sasaran"]],
                format_func=lambda kode: next(
                    (item["nama"] or "Sasaran tanpa nama" for item in kasus["sasaran"]
                     if item["kode"] == kode), kode,
                ),
                key=f"kal_hapus_sasaran_{revisi}",
            )
            tambah, hapus = st.columns(2)
            if tambah.button("Tambah sasaran", key="kal_tambah_sasaran"):
                kasus["sasaran"].append({
                    "kode": kal.id_baru(), "nama": "", "jenis": "keuntungan",
                    "sumber_kode": next(iter(sumber_opsi), ""), "target": 0, "arah": ">=",
                    "prioritas": len(kasus["sasaran"]) + 1,
                })
                st.session_state["kal_kasus"] = kasus
                st.session_state["kal_revisi"] += 1
                st.rerun()
            if hapus.button("Hapus sasaran terpilih", key="kal_hapus_sasaran_tombol",
                            disabled=not pilihan_hapus):
                kasus["sasaran"] = [
                    item for item in kasus["sasaran"] if item["kode"] not in pilihan_hapus
                ]
                st.session_state["kal_kasus"] = kasus
                st.session_state["kal_revisi"] += 1
                st.rerun()
            bulat_gp = st.checkbox(
                "Bulatkan solusi Goal Programming", value=False, key="kal_bulat_gp",
                help="Bulatkan jumlah produk hasil Goal Programming menjadi unit utuh.",
            )
            if st.button("Hitung Goal Programming", key="kal_hitung_gp"):
                st.session_state["kal_hasil_gp"] = kal.hitung_gp(kasus, bulat=bulat_gp)
            hasil_gp = st.session_state.get("kal_hasil_gp")
            if hasil_gp:
                if hasil_gp["status"] == "optimum":
                    st.metric("Keuntungan hasil sasaran", kal.format_rupiah(hasil_gp["keuntungan"]))
                    st.dataframe(pd.DataFrame({
                        "Produk": [
                            next((item["nama"] for item in kasus["produk"] if item["kode"] == kode), kode)
                            for kode in hasil_gp["x"].index
                        ],
                        "Jumlah produksi": hasil_gp["x"].values,
                    }), hide_index=True)
                    st.dataframe(hasil_gp["tabel_sasaran"], hide_index=True)
                else:
                    st.warning("Sasaran belum dapat dihitung. " + " ".join(
                        hasil_gp.get("pesan", [str(hasil_gp.get("pesan", ""))])
                    ))

    with tab_transportasi:
        with st.expander("Data workshop, pasar, ongkos, dan hasil", expanded=True):
            workshop = st.data_editor(
                kal.frame_entitas(kasus, "workshop", "nama", "kapasitas"),
                num_rows="dynamic", hide_index=True, key=f"kal_workshop_{revisi}",
                column_config={
                    "kal_id": None,
                    "nama": st.column_config.TextColumn("Nama workshop", required=True),
                    "kapasitas": st.column_config.NumberColumn("Kapasitas", min_value=0, step=1),
                },
            )
            kasus = kal.sinkron_workshop(kasus, workshop)
            pilihan_ws = st.multiselect(
                "Workshop yang akan dihapus", [item["kode"] for item in kasus["workshop"]],
                format_func=lambda kode: next(
                    (item["nama"] or "Workshop tanpa nama" for item in kasus["workshop"]
                     if item["kode"] == kode), kode,
                ),
                key=f"kal_hapus_workshop_{revisi}",
            )
            tambah, hapus = st.columns(2)
            if tambah.button("Tambah workshop", key="kal_tambah_workshop"):
                kasus["workshop"].append({
                    "kode": kal.id_baru(), "nama": "", "kapasitas": 0,
                })
                kal.sinkron_workshop(kasus, kal.frame_entitas(kasus, "workshop", "nama", "kapasitas"))
                st.session_state["kal_kasus"] = kasus
                st.session_state["kal_revisi"] += 1
                st.rerun()
            if hapus.button("Hapus workshop terpilih", key="kal_hapus_workshop_tombol",
                            disabled=not pilihan_ws):
                kasus["workshop"] = [item for item in kasus["workshop"] if item["kode"] not in pilihan_ws]
                kal.sinkron_workshop(kasus, kal.frame_entitas(kasus, "workshop", "nama", "kapasitas"))
                st.session_state["kal_kasus"] = kasus
                st.session_state["kal_revisi"] += 1
                st.rerun()

            pasar = st.data_editor(
                kal.frame_entitas(kasus, "pasar", "nama", "permintaan"),
                num_rows="dynamic", hide_index=True, key=f"kal_pasar_{revisi}",
                column_config={
                    "kal_id": None,
                    "nama": st.column_config.TextColumn("Nama pasar", required=True),
                    "permintaan": st.column_config.NumberColumn("Permintaan", min_value=0, step=1),
                },
            )
            kasus = kal.sinkron_pasar(kasus, pasar)
            pilihan_pasar = st.multiselect(
                "Pasar yang akan dihapus", [item["kode"] for item in kasus["pasar"]],
                format_func=lambda kode: next(
                    (item["nama"] or "Pasar tanpa nama" for item in kasus["pasar"]
                     if item["kode"] == kode), kode,
                ),
                key=f"kal_hapus_pasar_{revisi}",
            )
            tambah, hapus = st.columns(2)
            if tambah.button("Tambah pasar", key="kal_tambah_pasar"):
                kasus["pasar"].append({"kode": kal.id_baru(), "nama": "", "permintaan": 0})
                kal.sinkron_pasar(kasus, kal.frame_entitas(kasus, "pasar", "nama", "permintaan"))
                st.session_state["kal_kasus"] = kasus
                st.session_state["kal_revisi"] += 1
                st.rerun()
            if hapus.button("Hapus pasar terpilih", key="kal_hapus_pasar_tombol",
                            disabled=not pilihan_pasar):
                kasus["pasar"] = [item for item in kasus["pasar"] if item["kode"] not in pilihan_pasar]
                kal.sinkron_pasar(kasus, kal.frame_entitas(kasus, "pasar", "nama", "permintaan"))
                st.session_state["kal_kasus"] = kasus
                st.session_state["kal_revisi"] += 1
                st.rerun()

            st.subheader("Ongkos kirim per unit")
            st.caption("Isi ongkos pengiriman satu unit dari setiap workshop ke setiap pasar.")
            config_ongkos = {"kal_id": None, "workshop": st.column_config.TextColumn(
                "Workshop", disabled=True,
            )}
            for item in kasus["pasar"]:
                config_ongkos[item["kode"]] = st.column_config.NumberColumn(
                    item["nama"] or "Pasar", min_value=0, step=100,
                )
            ongkos = st.data_editor(
                kal.frame_matriks_ongkos(kasus), num_rows="fixed", hide_index=True,
                key=f"kal_ongkos_{revisi}", disabled=["workshop"], column_config=config_ongkos,
            )
            kasus = kal.sinkron_ongkos(kasus, ongkos)
            pakai_lp = st.checkbox(
                "Gunakan total produksi LP sebagai pasokan", value=True, key="kal_pakai_lp",
                help="Bila hasil LP sudah ada, skalakan kapasitas workshop ke total produksi tersebut.",
            )
            if st.button("Hitung biaya pengiriman", key="kal_hitung_transportasi"):
                hasil_lp = st.session_state.get("kal_hasil_lp")
                total = (
                    int(round(float(hasil_lp["x"].sum())))
                    if pakai_lp and hasil_lp and hasil_lp.get("status") == "optimum" else None
                )
                st.session_state["kal_hasil_transportasi"] = kal.hitung_transportasi(kasus, total)
            hasil_transportasi = st.session_state.get("kal_hasil_transportasi")
            if hasil_transportasi:
                if hasil_transportasi["status"] == "optimum":
                    st.metric("Biaya pengiriman minimum", kal.format_rupiah(hasil_transportasi["optimum"]["biaya"]))
                    st.dataframe(pd.DataFrame(
                        hasil_transportasi["optimum"]["X"],
                        index=hasil_transportasi["nama_s"], columns=hasil_transportasi["nama_d"],
                    ))
                    for catatan in hasil_transportasi.get("catatan", []):
                        st.info(catatan)
                else:
                    st.warning("Pengiriman belum dapat dihitung. " + " ".join(
                        hasil_transportasi.get("pesan", [str(hasil_transportasi.get("pesan", ""))])
                    ))

    with tab_unduh:
        st.subheader("Kasus kalkulator")
        st.caption("Simpan berkas kasus untuk digunakan lagi. Kasus tidak masuk ke data bersama aplikasi.")
        if st.button("Isi contoh", type="primary", key="kal_isi_contoh",
                     help="Muat contoh usaha roti dengan tiga produk dan tiga bahan."):
            st.session_state["kal_kasus"] = kal.kasus_roti()
            st.session_state["kal_revisi"] += 1
            for kunci in ("kal_hasil_lp", "kal_hasil_gp", "kal_hasil_transportasi"):
                st.session_state[kunci] = None
            st.rerun()
        hasil_lp = st.session_state.get("kal_hasil_lp")
        unduh_xlsx, unduh_pdf, unduh_json = st.columns(3)
        unduh_xlsx.download_button(
            "Unduh Excel", kal.ekspor_excel(
                kasus,
                hasil_lp if hasil_lp and hasil_lp.get("status") == "optimum" else None,
                st.session_state.get("kal_hasil_gp"),
                st.session_state.get("kal_hasil_transportasi"),
            ), "kasus_kalkulator.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            help="Unduh data kasus sebagai buku kerja Excel.",
        )
        unduh_pdf.download_button(
            "Unduh PDF", kal.ekspor_pdf(
                kasus, hasil_lp if hasil_lp and hasil_lp.get("status") == "optimum" else None,
            ), "hasil_kalkulator.pdf", "application/pdf",
            help="Unduh ringkasan kasus dan hasil LP bila sudah dihitung.",
        )
        unduh_json.download_button(
            "Unduh JSON", kal.ekspor_json(kasus), "kasus_kalkulator.json", "application/json",
            help="Format JSON dapat dimuat kembali pada halaman ini.",
        )
        berkas = st.file_uploader(
            "Unggah kasus JSON atau Excel", type=["json", "xlsx"], key=f"kal_unggah_{revisi}",
            help="Pilih berkas hasil unduhan kalkulator.",
        )
        if berkas is not None and st.button("Muat kasus dari berkas", key="kal_muat_berkas"):
            try:
                baru = (
                    kal.muat_json(berkas.getvalue().decode("utf-8-sig"))
                    if berkas.name.lower().endswith(".json")
                    else kal.muat_excel(berkas.getvalue())
                )
                st.session_state["kal_kasus"] = baru
                st.session_state["kal_revisi"] += 1
                for kunci in ("kal_hasil_lp", "kal_hasil_gp", "kal_hasil_transportasi"):
                    st.session_state[kunci] = None
                st.success("Kasus berhasil dimuat ke sesi kalkulator ini.")
                st.rerun()
            except (ValueError, UnicodeDecodeError, KeyError) as ex:
                st.warning(f"Berkas belum dapat dimuat. Periksa isi dan format berkas. Rincian: {ex}")

        st.checkbox(
            "Saya yakin ingin menghapus semua data kasus kalkulator ini",
            key="kal_konfirmasi_kosongkan",
            help="Tindakan ini hanya menghapus data kalkulator di sesi ini.",
        )
        if st.button(
            "Kosongkan semua", key="kal_kosongkan",
            disabled=not st.session_state.get("kal_konfirmasi_kosongkan", False),
        ):
            st.session_state["kal_kasus"] = kal.kasus_kosong()
            st.session_state["kal_revisi"] += 1
            st.session_state["kal_konfirmasi_kosongkan"] = False
            for kunci in ("kal_hasil_lp", "kal_hasil_gp", "kal_hasil_transportasi"):
                st.session_state[kunci] = None
            st.rerun()

    sesudah = kal.ekspor_json(kasus)
    if sesudah != sebelum:
        st.session_state["kal_kasus"] = kasus
        for kunci in ("kal_hasil_lp", "kal_hasil_gp", "kal_hasil_transportasi"):
            st.session_state[kunci] = None
