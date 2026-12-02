import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import kalkulator as kal


def test_contoh_roti_menghasilkan_solusi_optimal():
    hasil = kal.hitung_lp(kal.kasus_roti())
    assert hasil["status"] == "optimum"
    assert round(hasil["Z"]) == 40_000
    assert hasil["x"]["donat"] == 20


def test_kasus_kosong_menampilkan_validasi():
    kasus = kal.kasus_kosong()
    hasil = kal.hitung_lp(kasus)
    assert hasil["status"] == "tidak_valid"
    assert any("produk" in pesan.lower() for pesan in hasil["pesan"])
    assert any("sumber daya" in pesan.lower() for pesan in hasil["pesan"])


def test_satu_produk_dapat_dihitung():
    kasus = kal.kasus_roti()
    kasus["produk"] = [kasus["produk"][2]]
    kasus["pemakaian"] = {
        kode_sumber: {kode_produk: nilai}
        for kode_sumber, pemakaian in kasus["pemakaian"].items()
        for kode_produk, nilai in pemakaian.items()
        if kode_produk == "donat"
    }
    hasil = kal.hitung_lp(kasus)
    assert hasil["status"] == "optimum"
    assert hasil["x"].to_dict() == {"donat": 20.0}
    assert round(hasil["Z"]) == 40_000


def test_hapus_produk_menyelaraskan_matriks_dan_hitung_ulang():
    kasus = kal.kasus_roti()
    produk = kal.frame_produk(kasus).iloc[:-1].reset_index(drop=True)
    kal.sinkron_produk(kasus, produk)
    assert all("donat" not in pemakaian for pemakaian in kasus["pemakaian"].values())
    hasil = kal.hitung_lp(kasus)
    assert hasil["status"] == "optimum"
    assert "donat" not in hasil["x"].index


def test_ubah_nama_sumber_daya_menjaga_matriks_pemakaian():
    kasus = kal.kasus_roti()
    matriks_awal = kal.frame_pemakaian(kasus)
    sumber = kal.frame_sumber(kasus)
    sumber.loc[0, "nama"] = "Tepung terigu"
    kal.sinkron_sumber(kasus, sumber)
    matriks_baru = kal.frame_pemakaian(kasus)
    assert matriks_baru.loc[0, "sumber_daya"] == "Tepung terigu"
    assert matriks_baru.loc[0, "roti_tawar"] == matriks_awal.loc[0, "roti_tawar"]


def test_json_dapat_dimuat_kembali():
    kasus = kal.kasus_roti()
    dimuat = kal.muat_json(kal.ekspor_json(kasus))
    hasil = kal.hitung_lp(dimuat)
    assert dimuat["usaha"] == "Usaha Roti"
    assert len(dimuat["produk"]) == 3
    assert hasil["status"] == "optimum"
    assert round(hasil["Z"]) == 40_000


def test_excel_dapat_dimuat_kembali():
    kasus = kal.kasus_roti()
    dimuat = kal.muat_excel(kal.ekspor_excel(kasus))
    hasil = kal.hitung_lp(dimuat)
    assert dimuat["usaha"] == "Usaha Roti"
    assert hasil["status"] == "optimum"
    assert round(hasil["Z"]) == 40_000

