"""Utilitas kasus kalkulator yang disimpan terpisah untuk setiap sesi pengguna."""
from __future__ import annotations

import io
import json
import math
import uuid

import pandas as pd
from fpdf import FPDF

from . import models


def _id() -> str:
    return uuid.uuid4().hex


def id_baru() -> str:
    return _id()


def kasus_kosong() -> dict:
    return {
        "usaha": "",
        "produk": [],
        "sumber_daya": [],
        "pemakaian": {},
        "sasaran": [],
        "workshop": [],
        "pasar": [],
        "ongkos": {},
    }


def kasus_roti() -> dict:
    produk = [
        {"kode": "roti_tawar", "nama": "Roti tawar", "harga_jual": 5000, "biaya_unit": 2500},
        {"kode": "roti_manis", "nama": "Roti manis", "harga_jual": 4000, "biaya_unit": 1800},
        {"kode": "donat", "nama": "Donat", "harga_jual": 3500, "biaya_unit": 1500},
    ]
    sumber = [
        {"kode": "tepung", "nama": "Tepung", "satuan": "gram", "persediaan": 1000},
        {"kode": "gula", "nama": "Gula", "satuan": "gram", "persediaan": 300},
        {"kode": "ragi", "nama": "Ragi", "satuan": "gram", "persediaan": 100},
    ]
    pemakaian = {
        "tepung": {"roti_tawar": 100, "roti_manis": 60, "donat": 50},
        "gula": {"roti_tawar": 5, "roti_manis": 15, "donat": 10},
        "ragi": {"roti_tawar": 2, "roti_manis": 2, "donat": 3},
    }
    return {
        "usaha": "Usaha Roti",
        "produk": produk,
        "sumber_daya": sumber,
        "pemakaian": pemakaian,
        "sasaran": [],
        "workshop": [],
        "pasar": [],
        "ongkos": {},
    }


def _angka(value):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _teks(value) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return str(value).strip()


def format_rupiah(value: float) -> str:
    return f"Rp{float(value):,.0f}".replace(",", ".")


def _normalisasi_baris(frame: pd.DataFrame, lama: list[dict], kolom_id: str,
                       kolom_nama: str, kolom_angka: list[str]) -> list[dict]:
    if frame is None:
        return lama
    hasil = []
    id_dipakai = set()
    for posisi, (_, baris) in enumerate(frame.iterrows()):
        nilai_nama = baris.get(kolom_nama)
        nama = "" if pd.isna(nilai_nama) else str(nilai_nama).strip()
        angka = {kolom: _angka(baris.get(kolom)) for kolom in kolom_angka}
        id_baris = baris.get(kolom_id)
        if pd.isna(id_baris) or not str(id_baris).strip():
            id_baris = None
        if not nama and all(value is None for value in angka.values()):
            continue
        if id_baris is None and posisi < len(lama):
            kandidat = lama[posisi].get("kode")
            if kandidat not in id_dipakai:
                id_baris = kandidat
        if id_baris is None:
            id_baris = _id()
        id_baris = str(id_baris)
        id_dipakai.add(id_baris)
        hasil.append({"kode": id_baris, "nama": nama, **angka})
    return hasil


def sinkron_produk(kasus: dict, frame: pd.DataFrame) -> dict:
    produk = _normalisasi_baris(
        frame, kasus["produk"], "kal_id", "nama", ["harga_jual", "biaya_unit"],
    )
    id_produk = {baris["kode"] for baris in produk}
    kasus["produk"] = produk
    for kode_sumber in list(kasus["pemakaian"]):
        pemakaian = kasus["pemakaian"][kode_sumber]
        kasus["pemakaian"][kode_sumber] = {
            kode: pemakaian.get(kode, 0) for kode in id_produk
        }
    kasus["ongkos"] = {
        kode_ws: biaya for kode_ws, biaya in kasus["ongkos"].items()
    }
    return kasus


def sinkron_sumber(kasus: dict, frame: pd.DataFrame) -> dict:
    sumber = _normalisasi_baris(
        frame, kasus["sumber_daya"], "kal_id", "nama", ["persediaan"],
    )
    lama = {baris["kode"]: baris for baris in kasus["sumber_daya"]}
    for posisi, (_, baris) in enumerate(frame.iterrows()):
        nilai_id = baris.get("kal_id")
        if pd.isna(nilai_id) or not str(nilai_id).strip():
            if posisi < len(kasus["sumber_daya"]):
                nilai_id = kasus["sumber_daya"][posisi]["kode"]
        if nilai_id is None or pd.isna(nilai_id) or not str(nilai_id).strip():
            continue
        kode = str(nilai_id)
        cocok = next((item for item in sumber if item["kode"] == kode), None)
        if cocok:
            cocok["satuan"] = _teks(baris.get("satuan", ""))
    for item in sumber:
        item["satuan"] = item.get("satuan", "") or lama.get(item["kode"], {}).get("satuan", "")
    kode_produk = [baris["kode"] for baris in kasus["produk"]]
    pemakaian = {}
    for sumber_baris in sumber:
        sebelumnya = kasus["pemakaian"].get(sumber_baris["kode"], {})
        pemakaian[sumber_baris["kode"]] = {
            kode: sebelumnya.get(kode, 0) for kode in kode_produk
        }
    kasus["sumber_daya"] = sumber
    kasus["pemakaian"] = pemakaian
    return kasus


def sinkron_pemakaian(kasus: dict, frame: pd.DataFrame) -> dict:
    if frame is None:
        return kasus
    for _, baris in frame.iterrows():
        kode_sumber = baris.get("kal_id")
        if pd.isna(kode_sumber):
            continue
        kode_sumber = str(kode_sumber)
        if kode_sumber not in kasus["pemakaian"]:
            continue
        for produk in kasus["produk"]:
            kasus["pemakaian"][kode_sumber][produk["kode"]] = _angka(baris.get(produk["kode"]))
    return kasus


def frame_produk(kasus: dict) -> pd.DataFrame:
    return pd.DataFrame([{
        "kal_id": item["kode"],
        "nama": item.get("nama", ""),
        "harga_jual": item.get("harga_jual"),
        "biaya_unit": item.get("biaya_unit"),
        "keuntungan_unit": (
            float(item["harga_jual"]) - float(item["biaya_unit"])
            if _angka(item.get("harga_jual")) is not None
            and _angka(item.get("biaya_unit")) is not None else None
        ),
    } for item in kasus["produk"]], columns=[
        "kal_id", "nama", "harga_jual", "biaya_unit", "keuntungan_unit",
    ])


def frame_sumber(kasus: dict) -> pd.DataFrame:
    return pd.DataFrame([{
        "kal_id": item["kode"],
        "nama": item.get("nama", ""),
        "satuan": item.get("satuan", ""),
        "persediaan": item.get("persediaan"),
    } for item in kasus["sumber_daya"]], columns=["kal_id", "nama", "satuan", "persediaan"])


def frame_pemakaian(kasus: dict) -> pd.DataFrame:
    baris = []
    for sumber in kasus["sumber_daya"]:
        item = {
            "kal_id": sumber["kode"],
            "sumber_daya": sumber.get("nama", ""),
            "satuan": sumber.get("satuan", ""),
        }
        item.update({
            produk["kode"]: kasus["pemakaian"].get(sumber["kode"], {}).get(produk["kode"], 0)
            for produk in kasus["produk"]
        })
        baris.append(item)
    return pd.DataFrame(baris, columns=[
        "kal_id", "sumber_daya", "satuan", *[produk["kode"] for produk in kasus["produk"]],
    ])


def frame_entitas(kasus: dict, kunci: str, kolom_nama: str, kolom_angka: str) -> pd.DataFrame:
    return pd.DataFrame([{
        "kal_id": item["kode"], kolom_nama: item.get("nama", ""), kolom_angka: item.get(kolom_angka),
    } for item in kasus[kunci]], columns=["kal_id", kolom_nama, kolom_angka])


def sinkron_entity(kasus: dict, kunci: str, frame: pd.DataFrame, kolom_nama: str,
                   kolom_angka: str) -> dict:
    kasus[kunci] = _normalisasi_baris(frame, kasus[kunci], "kal_id", kolom_nama, [kolom_angka])
    return kasus


def frame_sasaran(kasus: dict) -> pd.DataFrame:
    nama_sumber = {item["kode"]: item.get("nama", "") for item in kasus["sumber_daya"]}
    return pd.DataFrame([{
        **item, "kal_id": item["kode"],
        "sumber_kode": nama_sumber.get(item.get("sumber_kode"), ""),
    } for item in kasus["sasaran"]], columns=[
        "kal_id", "nama", "jenis", "sumber_kode", "target", "arah", "prioritas",
    ])


def sinkron_sasaran(kasus: dict, frame: pd.DataFrame) -> dict:
    if frame is None:
        return kasus
    hasil = []
    for posisi, (_, baris) in enumerate(frame.iterrows()):
        nama = _teks(baris.get("nama", ""))
        nilai = {kolom: _angka(baris.get(kolom)) for kolom in ("target", "prioritas")}
        if not nama and all(item is None for item in nilai.values()):
            continue
        kode = baris.get("kal_id")
        if pd.isna(kode) or not str(kode).strip():
            kode = kasus["sasaran"][posisi]["kode"] if posisi < len(kasus["sasaran"]) else _id()
        sumber = baris.get("sumber_kode", "")
        if not pd.isna(sumber):
            sumber = next(
                (item["kode"] for item in kasus["sumber_daya"] if item["nama"] == str(sumber)),
                str(sumber),
            )
        hasil.append({
            "kode": str(kode), "nama": nama,
            "jenis": str(baris.get("jenis", "keuntungan") or "keuntungan"),
            "sumber_kode": "" if pd.isna(sumber) else str(sumber),
            "target": nilai["target"], "arah": str(baris.get("arah", ">=") or ">="),
            "prioritas": nilai["prioritas"],
        })
    kasus["sasaran"] = hasil
    return kasus


def frame_matriks_ongkos(kasus: dict) -> pd.DataFrame:
    hasil = []
    for workshop in kasus["workshop"]:
        baris = {"kal_id": workshop["kode"], "workshop": workshop.get("nama", "")}
        baris.update({
            pasar["kode"]: kasus["ongkos"].get(workshop["kode"], {}).get(pasar["kode"], 0)
            for pasar in kasus["pasar"]
        })
        hasil.append(baris)
    return pd.DataFrame(hasil, columns=[
        "kal_id", "workshop", *[pasar["kode"] for pasar in kasus["pasar"]],
    ])


def sinkron_ongkos(kasus: dict, frame: pd.DataFrame) -> dict:
    if frame is None:
        return kasus
    for _, baris in frame.iterrows():
        kode_ws = baris.get("kal_id")
        if pd.isna(kode_ws):
            continue
        kode_ws = str(kode_ws)
        if kode_ws not in {item["kode"] for item in kasus["workshop"]}:
            continue
        lama = kasus["ongkos"].get(kode_ws, {})
        kasus["ongkos"][kode_ws] = {
            pasar["kode"]: _angka(baris.get(pasar["kode"]))
            for pasar in kasus["pasar"]
        }
        for kode, nilai in kasus["ongkos"][kode_ws].items():
            if nilai is None and kode in lama:
                kasus["ongkos"][kode_ws][kode] = lama[kode]
    return kasus


def sinkron_workshop(kasus: dict, frame: pd.DataFrame) -> dict:
    kasus["workshop"] = _normalisasi_baris(
        frame, kasus["workshop"], "kal_id", "nama", ["kapasitas"],
    )
    id_aktif = {item["kode"] for item in kasus["workshop"]}
    kasus["ongkos"] = {
        kode: kasus["ongkos"].get(kode, {})
        for kode in id_aktif
    }
    return kasus


def sinkron_pasar(kasus: dict, frame: pd.DataFrame) -> dict:
    kasus["pasar"] = _normalisasi_baris(
        frame, kasus["pasar"], "kal_id", "nama", ["permintaan"],
    )
    id_aktif = {item["kode"] for item in kasus["pasar"]}
    kasus["ongkos"] = {
        kode_ws: {kode: nilai for kode, nilai in biaya.items() if kode in id_aktif}
        for kode_ws, biaya in kasus["ongkos"].items()
    }
    for kode_ws in kasus["ongkos"]:
        for kode in id_aktif:
            kasus["ongkos"][kode_ws].setdefault(kode, 0)
    return kasus


def validasi_kasus(kasus: dict, metode: str = "semua") -> list[str]:
    pesan = []
    produk = kasus.get("produk", [])
    sumber = kasus.get("sumber_daya", [])
    if not produk:
        pesan.append("Tambahkan sedikitnya satu produk pada langkah Usaha dan Produk.")
    if not sumber:
        pesan.append("Tambahkan sedikitnya satu sumber daya beserta persediaannya.")

    daftar_nama = [("Nama produk", produk, "nama"), ("Nama sumber daya", sumber, "nama")]
    if metode in ("semua", "transportasi"):
        daftar_nama.extend([
            ("Nama workshop", kasus.get("workshop", []), "nama"),
            ("Nama pasar", kasus.get("pasar", []), "nama"),
        ])
    for label, item, kolom in daftar_nama:
        nama = [_teks(row.get(kolom, "")).casefold() for row in item]
        if any(not value for value in nama):
            pesan.append(f"{label} tidak boleh kosong. Isi nama pada setiap baris.")
        if len(set(nama)) != len(nama):
            pesan.append(f"{label} tidak boleh kembar. Gunakan nama yang berbeda.")

    for item in produk:
        nama = item.get("nama") or "Produk baru"
        for kolom, label in (("harga_jual", "harga jual"), ("biaya_unit", "biaya per unit")):
            nilai = _angka(item.get(kolom))
            if nilai is None:
                pesan.append(f"{nama}: isi {label} dengan angka yang valid.")
            elif nilai < 0:
                pesan.append(f"{nama}: {label} tidak boleh negatif.")
    for item in sumber:
        nama = item.get("nama") or "Sumber daya baru"
        nilai = _angka(item.get("persediaan"))
        if nilai is None:
            pesan.append(f"{nama}: isi persediaan dengan angka yang valid.")
        elif nilai < 0:
            pesan.append(f"{nama}: persediaan tidak boleh negatif.")
    for pemakaian in kasus.get("pemakaian", {}).values():
        for nilai_mentah in pemakaian.values():
            nilai = _angka(nilai_mentah)
            if nilai is None:
                pesan.append(f"Isi pemakaian sumber daya untuk setiap produk dengan angka yang valid.")
                break
            if nilai < 0:
                pesan.append("Pemakaian sumber daya tidak boleh negatif.")
                break
    for item in produk:
        jumlah = sum(
            _angka(kasus.get("pemakaian", {}).get(sumber_item["kode"], {}).get(item["kode"])) or 0
            for sumber_item in sumber
        )
        if sumber and jumlah <= 0:
            pesan.append(f"{item.get('nama') or 'Produk'} belum memakai sumber daya. Isi pemakaian positif di langkah Sumber Daya.")

    if metode in ("semua", "gp"):
        for item in kasus.get("sasaran", []):
            target = _angka(item.get("target"))
            prioritas = _angka(item.get("prioritas"))
            if not _teks(item.get("nama", "")):
                pesan.append("Nama sasaran tidak boleh kosong.")
            if item.get("jenis") not in ("keuntungan", "sumber_daya"):
                pesan.append("Jenis sasaran harus keuntungan atau sumber daya.")
            if item.get("jenis") == "sumber_daya" and item.get("sumber_kode") not in {
                row["kode"] for row in sumber
            }:
                pesan.append(f"Sasaran {item.get('nama') or 'baru'} memerlukan sumber daya yang masih tersedia.")
            if target is None or target < 0:
                pesan.append("Target sasaran harus berupa angka nol atau lebih.")
            if prioritas is None or prioritas < 1 or not prioritas.is_integer():
                pesan.append("Prioritas sasaran harus berupa bilangan bulat mulai dari 1.")
            if item.get("arah") not in (">=", "<="):
                pesan.append("Arah sasaran harus >= atau <=.")
    if metode in ("semua", "transportasi"):
        for label, item, kolom in (
            ("Workshop", kasus.get("workshop", []), "kapasitas"),
            ("Pasar", kasus.get("pasar", []), "permintaan"),
        ):
            for row in item:
                nilai = _angka(row.get(kolom))
                if nilai is None or nilai < 0:
                    pesan.append(f"{label} {row.get('nama') or 'baru'}: isi {kolom} dengan angka nol atau lebih.")
        for ongkos in kasus.get("ongkos", {}).values():
            for nilai_mentah in ongkos.values():
                nilai = _angka(nilai_mentah)
                if nilai is None or nilai < 0:
                    pesan.append("Semua ongkos kirim harus berupa angka nol atau lebih.")
                    break
    return list(dict.fromkeys(pesan))


def model_lp(kasus: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    produk = pd.DataFrame([{
        "kode": item["kode"],
        "nama": item["nama"],
        "keuntungan": float(item["harga_jual"]) - float(item["biaya_unit"]),
    } for item in kasus["produk"]])
    sumber = pd.DataFrame([{
        "kode": item["kode"], "nama": item["nama"], "anggaran": item["persediaan"],
    } for item in kasus["sumber_daya"]])
    biaya = pd.DataFrame([{
        "kode_produk": item["kode"],
        **{
            sumber_item["kode"]: kasus["pemakaian"][sumber_item["kode"]].get(item["kode"], 0)
            for sumber_item in kasus["sumber_daya"]
        },
    } for item in kasus["produk"]])
    return produk, biaya, sumber


def hitung_lp(kasus: dict, bulat: bool = False) -> dict:
    galat = validasi_kasus(kasus, metode="lp")
    if galat:
        return {"status": "tidak_valid", "pesan": galat}
    produk, biaya, sumber = model_lp(kasus)
    return models.solve_lp(produk, biaya, sumber, bulat=bulat)


def hitung_gp(kasus: dict, bulat: bool = False) -> dict:
    galat = validasi_kasus(kasus, metode="gp")
    if galat:
        return {"status": "tidak_valid", "pesan": galat}
    if not kasus["sasaran"]:
        return {"status": "tidak_valid", "pesan": ["Tambahkan sedikitnya satu sasaran terlebih dahulu."]}
    produk, biaya, sumber = model_lp(kasus)
    sasaran = pd.DataFrame([{
        "prioritas": item["prioritas"],
        "nama": item["nama"],
        "jenis": item["jenis"],
        "sumber_kode": item["sumber_kode"],
        "arah": item["arah"],
        "target": item["target"],
    } for item in kasus["sasaran"]])
    return models.solve_gp(produk, biaya, sumber, sasaran, bulat=bulat)


def hitung_transportasi(kasus: dict, total_produksi: int | None = None) -> dict:
    galat = []
    for label, item, kolom_nama, kolom_angka in (
        ("Workshop", kasus.get("workshop", []), "nama", "kapasitas"),
        ("Pasar", kasus.get("pasar", []), "nama", "permintaan"),
    ):
        if not item:
            galat.append(f"Tambahkan sedikitnya satu {label.lower()}.")
        nama = [str(row.get(kolom_nama, "")).strip().casefold() for row in item]
        if any(not value for value in nama):
            galat.append(f"Isi nama untuk setiap {label.lower()}.")
        if len(set(nama)) != len(nama):
            galat.append(f"Nama {label.lower()} tidak boleh kembar.")
        for row in item:
            nilai = _angka(row.get(kolom_angka))
            if nilai is None or nilai < 0:
                galat.append(f"{label} {row.get(kolom_nama) or 'baru'}: isi {kolom_angka} dengan angka nol atau lebih.")
    for baris in kasus.get("workshop", []):
        ongkos = kasus.get("ongkos", {}).get(baris["kode"], {})
        for nilai_mentah in ongkos.values():
            nilai = _angka(nilai_mentah)
            if nilai is None or nilai < 0:
                galat.append("Semua ongkos kirim harus berupa angka nol atau lebih.")
                break
    if galat:
        return {"status": "tidak_valid", "pesan": galat}
    workshop = pd.DataFrame([{
        "nama": item["nama"], "kapasitas": item["kapasitas"],
    } for item in kasus["workshop"]])
    pasar = pd.DataFrame([{
        "nama": item["nama"], "permintaan": item["permintaan"],
    } for item in kasus["pasar"]])
    ongkos = pd.DataFrame([{
        "workshop": workshop_item["nama"],
        **{
            pasar_item["nama"]: kasus["ongkos"].get(workshop_item["kode"], {}).get(pasar_item["kode"], 0)
            for pasar_item in kasus["pasar"]
        },
    } for workshop_item in kasus["workshop"]]).set_index("workshop")
    return models.solve_transport(workshop, pasar, ongkos, total_unit=total_produksi)


def ekspor_json(kasus: dict) -> str:
    return json.dumps(kasus, ensure_ascii=False, indent=2, allow_nan=False)


def muat_json(teks: str) -> dict:
    data = json.loads(teks)
    if not isinstance(data, dict):
        raise ValueError("Berkas JSON harus berisi satu objek kasus kalkulator.")
    wajib = {"usaha", "produk", "sumber_daya", "pemakaian", "sasaran", "workshop", "pasar", "ongkos"}
    if not wajib.issubset(data):
        raise ValueError("Berkas JSON tidak memuat seluruh data kalkulator.")
    hasil = {**kasus_kosong(), **data}
    for koleksi in ("produk", "sumber_daya", "sasaran", "workshop", "pasar"):
        if not isinstance(hasil[koleksi], list):
            raise ValueError(f"Data {koleksi} pada JSON harus berupa daftar.")
    galat = validasi_kasus(hasil)
    if galat:
        raise ValueError("Data pada JSON belum valid: " + " ".join(galat))
    return hasil


def _tabel_excel(kasus: dict) -> dict[str, pd.DataFrame]:
    pemakaian = [{
        "kode_sumber": sumber["kode"],
        "kode_produk": produk["kode"],
        "jumlah": kasus["pemakaian"].get(sumber["kode"], {}).get(produk["kode"]),
    } for sumber in kasus["sumber_daya"] for produk in kasus["produk"]]
    ongkos = [{
        "kode_workshop": workshop["kode"],
        "kode_pasar": pasar["kode"],
        "ongkos": kasus["ongkos"].get(workshop["kode"], {}).get(pasar["kode"]),
    } for workshop in kasus["workshop"] for pasar in kasus["pasar"]]
    return {
        "Usaha": pd.DataFrame([{"nama": kasus["usaha"]}]),
        "Produk": pd.DataFrame(kasus["produk"], columns=["kode", "nama", "harga_jual", "biaya_unit"]),
        "Sumber_Daya": pd.DataFrame(kasus["sumber_daya"], columns=["kode", "nama", "satuan", "persediaan"]),
        "Pemakaian": pd.DataFrame(pemakaian, columns=["kode_sumber", "kode_produk", "jumlah"]),
        "Sasaran": pd.DataFrame(kasus["sasaran"], columns=[
            "kode", "nama", "jenis", "sumber_kode", "target", "arah", "prioritas",
        ]),
        "Workshop": pd.DataFrame(kasus["workshop"], columns=["kode", "nama", "kapasitas"]),
        "Pasar": pd.DataFrame(kasus["pasar"], columns=["kode", "nama", "permintaan"]),
        "Ongkos": pd.DataFrame(ongkos, columns=["kode_workshop", "kode_pasar", "ongkos"]),
    }


def ekspor_excel(kasus: dict, hasil_lp: dict | None = None,
                 hasil_gp: dict | None = None, hasil_transportasi: dict | None = None) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for nama, frame in _tabel_excel(kasus).items():
            frame.to_excel(writer, sheet_name=nama, index=False)
        nama_produk = {item["kode"]: item["nama"] for item in kasus["produk"]}
        if hasil_lp and hasil_lp.get("status") == "optimum":
            pd.DataFrame({
                "Produk": [nama_produk.get(kode, kode) for kode in hasil_lp["x"].index],
                "Jumlah produksi (unit)": hasil_lp["x"].values,
                "Keuntungan maksimum (Rp)": hasil_lp["Z"],
            }).to_excel(writer, sheet_name="Hasil LP", index=False)
            hasil_lp["tabel_sd"].to_excel(writer, sheet_name="Pemakaian sumber daya", index=False)
        if hasil_gp and hasil_gp.get("status") == "optimum":
            pd.DataFrame({
                "Produk": [nama_produk.get(kode, kode) for kode in hasil_gp["x"].index],
                "Jumlah produksi (unit)": hasil_gp["x"].values,
            }).to_excel(writer, sheet_name="Hasil GP", index=False)
            hasil_gp["tabel_sasaran"].to_excel(writer, sheet_name="Hasil sasaran", index=False)
        if hasil_transportasi and hasil_transportasi.get("status") == "optimum":
            pd.DataFrame(
                hasil_transportasi["optimum"]["X"],
                index=hasil_transportasi["nama_s"],
                columns=hasil_transportasi["nama_d"],
            ).to_excel(writer, sheet_name="Hasil transportasi")
    return buffer.getvalue()


def muat_excel(isi: bytes) -> dict:
    lembar = pd.read_excel(io.BytesIO(isi), sheet_name=None)
    diperlukan = {"Usaha", "Produk", "Sumber_Daya", "Pemakaian", "Sasaran", "Workshop", "Pasar", "Ongkos"}
    if not diperlukan.issubset(lembar):
        raise ValueError("Berkas Excel harus menggunakan templat unduhan kalkulator.")
    kasus = kasus_kosong()
    usaha = lembar["Usaha"]
    kasus["usaha"] = str(usaha.iloc[0]["nama"]) if len(usaha) else ""
    for lembar_nama, kunci, kolom in (
        ("Produk", "produk", ["kode", "nama", "harga_jual", "biaya_unit"]),
        ("Sumber_Daya", "sumber_daya", ["kode", "nama", "satuan", "persediaan"]),
        ("Sasaran", "sasaran", ["kode", "nama", "jenis", "sumber_kode", "target", "arah", "prioritas"]),
        ("Workshop", "workshop", ["kode", "nama", "kapasitas"]),
        ("Pasar", "pasar", ["kode", "nama", "permintaan"]),
    ):
        kasus[kunci] = lembar[lembar_nama][kolom].dropna(how="all").to_dict("records")
    kasus["pemakaian"] = {
        sumber["kode"]: {produk["kode"]: 0 for produk in kasus["produk"]}
        for sumber in kasus["sumber_daya"]
    }
    for baris in lembar["Pemakaian"].dropna(how="all").to_dict("records"):
        if baris.get("kode_sumber") in kasus["pemakaian"] and baris.get("kode_produk") in {
            item["kode"] for item in kasus["produk"]
        }:
            kasus["pemakaian"][baris["kode_sumber"]][baris["kode_produk"]] = _angka(baris["jumlah"])
    kasus["ongkos"] = {
        workshop["kode"]: {pasar["kode"]: 0 for pasar in kasus["pasar"]}
        for workshop in kasus["workshop"]
    }
    for baris in lembar["Ongkos"].dropna(how="all").to_dict("records"):
        if baris.get("kode_workshop") in kasus["ongkos"] and baris.get("kode_pasar") in kasus["ongkos"][baris["kode_workshop"]]:
            kasus["ongkos"][baris["kode_workshop"]][baris["kode_pasar"]] = _angka(baris["ongkos"])
    galat = validasi_kasus(kasus)
    if galat:
        raise ValueError("Data pada Excel belum valid: " + " ".join(galat))
    return kasus


def ekspor_pdf(kasus: dict, hasil: dict | None = None) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Kalkulator")
    pdf.ln(12)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(0, 7, str(kasus.get("usaha", "")).encode("latin-1", "replace").decode("latin-1"))
    pdf.ln(2)
    if hasil and hasil.get("status") == "optimum":
        pdf.cell(0, 7, f"Total keuntungan: {format_rupiah(hasil['Z'])}")
        pdf.ln(8)
        for kode, jumlah in hasil["x"].items():
            produk = next(item for item in kasus["produk"] if item["kode"] == kode)
            teks = f"{produk['nama']}: {float(jumlah):g} unit"
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(0, 7, teks.encode("latin-1", "replace").decode("latin-1"))
    else:
        pdf.cell(0, 7, "Hasil optimasi belum dihitung.")
    return bytes(pdf.output())

