"""Model optimasi: Linear Programming, Goal Programming, dan Transportasi.

Semua fungsi menerima pandas DataFrame sederhana sehingga mudah diuji
dan dipakai ulang oleh halaman Streamlit.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linprog, milp, LinearConstraint, Bounds

EPS = 1e-6


# --------------------------------------------------------------------------
# Helper data
# --------------------------------------------------------------------------
def matriks_biaya(produk: pd.DataFrame, biaya: pd.DataFrame, sumber: pd.DataFrame) -> np.ndarray:
    """Matriks A (sumber daya x produk) dari tabel biaya (baris=produk)."""
    b = biaya.set_index("kode_produk").reindex(index=produk["kode"], columns=sumber["kode"]).fillna(0.0)
    return b.to_numpy(dtype=float).T


# --------------------------------------------------------------------------
# 1. Linear Programming (maksimasi)
# --------------------------------------------------------------------------
def solve_lp(produk, biaya, sumber, bulat: bool = False) -> dict:
    """Maksimasi sum(c_j x_j) dengan A x <= b, x >= 0.

    bulat=True memakai Mixed Integer LP sehingga x berupa bilangan bulat.
    Mengembalikan nilai x, Z, pemakaian tiap sumber daya, dan harga bayangan
    (hanya untuk versi kontinu).
    """
    c = produk["keuntungan"].to_numpy(dtype=float)
    A = matriks_biaya(produk, biaya, sumber)
    b = sumber["anggaran"].to_numpy(dtype=float)
    n = len(c)

    if bulat:
        res = milp(-c, constraints=LinearConstraint(A, -np.inf, b),
                   integrality=np.ones(n), bounds=Bounds(0, np.inf))
        if not res.success:
            return {"status": "gagal", "pesan": res.message}
        x = np.round(res.x)
        dual = None
    else:
        res = linprog(-c, A_ub=A, b_ub=b, bounds=[(0, None)] * n, method="highs")
        if not res.success:
            return {"status": "gagal", "pesan": res.message}
        x = res.x
        dual = -res.ineqlin.marginals  # harga bayangan (Rp laba per Rp anggaran)

    pakai = A @ x
    tabel_sd = pd.DataFrame({
        "Sumber daya": sumber["nama"].values,
        "Anggaran (Rp)": b,
        "Terpakai (Rp)": pakai,
        "Sisa (Rp)": b - pakai,
        "Harga bayangan": dual if dual is not None else [np.nan] * len(b),
        "Status": ["Habis (pembatas)" if (bi - pi) < 1e-4 * max(bi, 1) else "Sisa" for bi, pi in zip(b, pakai)],
    })
    return {
        "status": "optimum",
        "x": pd.Series(x, index=produk["kode"].values),
        "Z": float(c @ x),
        "tabel_sd": tabel_sd,
        "bulat": bulat,
    }


# --------------------------------------------------------------------------
# 2. Goal Programming preemptive
# --------------------------------------------------------------------------
def _koef_sasaran(row, produk, biaya):
    """Koefisien ruas kiri satu sasaran: keuntungan atau biaya suatu sumber daya."""
    if row["jenis"] == "keuntungan":
        return produk["keuntungan"].to_numpy(dtype=float)
    kol = biaya.set_index("kode_produk").reindex(produk["kode"])[row["sumber_kode"]].fillna(0.0)
    return kol.to_numpy(dtype=float)


def solve_gp(produk, biaya, sumber, sasaran, bulat: bool = False) -> dict:
    """Goal programming preemptive (berurutan menurut prioritas).

    sasaran: kolom prioritas, nama, jenis ('keuntungan'|'sumber_daya'),
             sumber_kode, arah ('>=' atau '<='), target.
    Sumber daya yang tidak menjadi sasaran diperlakukan sebagai kendala keras.
    bulat=True membulatkan solusi akhir dan menghitung ulang deviasi
    (cara yang dipakai pada laporan), bukan mengganti metode.
    """
    s = sasaran.sort_values("prioritas", kind="stable").reset_index(drop=True)
    n, g = len(produk), len(s)
    # variabel: x (n), d- (g), d+ (g)
    nv = n + 2 * g
    A_eq = np.zeros((g, nv))
    b_eq = s["target"].to_numpy(dtype=float)
    for i, row in s.iterrows():
        A_eq[i, :n] = _koef_sasaran(row, produk, biaya)
        A_eq[i, n + i] = 1.0       # d-
        A_eq[i, n + g + i] = -1.0  # d+

    # kendala keras: sumber daya yang bukan sasaran
    kode_sasaran = set(s.loc[s["jenis"] == "sumber_daya", "sumber_kode"])
    A_all = matriks_biaya(produk, biaya, sumber)
    keras = [k for k, kode in enumerate(sumber["kode"]) if kode not in kode_sasaran]
    A_ub, b_ub = [], []
    for k in keras:
        r = np.zeros(nv)
        r[:n] = A_all[k]
        A_ub.append(r)
        b_ub.append(float(sumber["anggaran"].iloc[k]))

    # deviasi yang diminimalkan: d- untuk '>=', d+ untuk '<='
    def vec_dev(idx):
        v = np.zeros(nv)
        v[n + idx if s.loc[idx, "arah"] == ">=" else n + g + idx] = 1.0
        return v

    langkah = []
    for p in sorted(s["prioritas"].unique()):
        c = sum(vec_dev(i) for i in s.index[s["prioritas"] == p])
        res = linprog(c, A_ub=np.array(A_ub) if A_ub else None, b_ub=np.array(b_ub) if b_ub else None,
                      A_eq=A_eq, b_eq=b_eq, bounds=[(0, None)] * nv, method="highs")
        if not res.success:
            return {"status": "gagal", "pesan": f"Prioritas P{p}: {res.message}"}
        langkah.append({"prioritas": int(p), "deviasi_min": float(res.fun)})
        # kunci nilai deviasi prioritas ini agar tidak dilanggar prioritas berikutnya
        A_ub.append(c)
        b_ub.append(float(res.fun) + EPS)
        x_terakhir = res.x

    x_kont = x_terakhir[:n].copy()
    x = np.round(x_kont) if bulat else x_kont

    # hitung ulang realisasi dan deviasi dari x (kontinu atau dibulatkan)
    baris = []
    for i, row in s.iterrows():
        nilai = float(_koef_sasaran(row, produk, biaya) @ x)
        dm = max(row["target"] - nilai, 0.0)
        dp = max(nilai - row["target"], 0.0)
        ok = (dm < 0.5) if row["arah"] == ">=" else (dp < 0.5)
        baris.append({
            "Prioritas": f"P{int(row['prioritas'])}", "Sasaran": row["nama"],
            "Target (Rp)": row["target"], "Realisasi (Rp)": nilai,
            "d- (kurang)": dm, "d+ (lebih)": dp,
            "Status": "Tercapai" if ok else ("Hampir tercapai" if (dm if row["arah"] == ">=" else dp) <= 0.01 * row["target"] else "Tidak tercapai"),
        })
    # kendala keras
    kendala = []
    for k in keras:
        pakai = float(A_all[k] @ x)
        kendala.append({"Kendala keras": sumber["nama"].iloc[k], "Anggaran (Rp)": float(sumber["anggaran"].iloc[k]),
                        "Terpakai (Rp)": pakai, "Memenuhi": "Ya" if pakai <= sumber["anggaran"].iloc[k] + 1e-6 else "Tidak"})
    keuntungan = float(produk["keuntungan"].to_numpy(dtype=float) @ x)
    return {
        "status": "optimum",
        "x_kontinu": pd.Series(x_kont, index=produk["kode"].values),
        "x": pd.Series(x, index=produk["kode"].values),
        "total_unit": int(round(x.sum())),
        "keuntungan": keuntungan,
        "tabel_sasaran": pd.DataFrame(baris),
        "tabel_kendala": pd.DataFrame(kendala),
        "langkah": langkah,
        "bulat": bulat,
    }


# --------------------------------------------------------------------------
# 3. Transportasi
# --------------------------------------------------------------------------
def seimbangkan(pasokan, permintaan, biaya, nama_s, nama_d):
    """Tambah baris/kolom dummy bila total pasokan != total permintaan."""
    pasokan = np.array(pasokan, dtype=float)
    permintaan = np.array(permintaan, dtype=float)
    biaya = np.array(biaya, dtype=float)
    nama_s, nama_d = list(nama_s), list(nama_d)
    catatan = ""
    sel = pasokan.sum() - permintaan.sum()
    if sel > 1e-9:
        permintaan = np.append(permintaan, sel)
        biaya = np.hstack([biaya, np.zeros((biaya.shape[0], 1))])
        nama_d.append("Dummy (stok sisa)")
        catatan = f"Pasokan melebihi permintaan {sel:g} unit, ditambahkan pasar dummy."
    elif sel < -1e-9:
        pasokan = np.append(pasokan, -sel)
        biaya = np.vstack([biaya, np.zeros((1, biaya.shape[1]))])
        nama_s.append("Dummy (kekurangan)")
        catatan = f"Permintaan melebihi pasokan {-sel:g} unit, ditambahkan workshop dummy."
    return pasokan, permintaan, biaya, nama_s, nama_d, catatan


def nwc(pasokan, permintaan):
    """North-West Corner."""
    s, d = list(map(float, pasokan)), list(map(float, permintaan))
    X = np.zeros((len(s), len(d)))
    i = j = 0
    while True:
        q = min(s[i], d[j])
        X[i, j] = q
        s[i] -= q
        d[j] -= q
        if s[i] <= 1e-9 and i < len(s) - 1:
            i += 1
        elif d[j] <= 1e-9 and j < len(d) - 1:
            j += 1
        else:
            break
    return X


def least_cost(pasokan, permintaan, biaya):
    s, d = np.array(pasokan, float), np.array(permintaan, float)
    c = np.array(biaya, float)
    X = np.zeros_like(c)
    aktif_b = np.ones(len(s), bool)
    aktif_k = np.ones(len(d), bool)
    while aktif_b.any() and aktif_k.any():
        mask = np.outer(aktif_b, aktif_k)
        cc = np.where(mask, c, np.inf)
        i, j = np.unravel_index(np.argmin(cc), cc.shape)  # urutan baris dulu bila seri
        q = min(s[i], d[j])
        X[i, j] += q
        s[i] -= q
        d[j] -= q
        if s[i] <= 1e-9:
            aktif_b[i] = False
        if d[j] <= 1e-9:
            aktif_k[j] = False
    return X


def vam(pasokan, permintaan, biaya):
    """Vogel's Approximation Method. Mengembalikan solusi dan tabel penalti tiap iterasi."""
    s, d = np.array(pasokan, float), np.array(permintaan, float)
    c = np.array(biaya, float)
    X = np.zeros_like(c)
    ab = np.ones(len(s), bool)
    ak = np.ones(len(d), bool)
    iterasi = []
    while ab.any() and ak.any():
        bi, kj = np.where(ab)[0], np.where(ak)[0]
        if len(bi) == 1 or len(kj) == 1:
            # tinggal satu baris/kolom: alokasikan menurut biaya terkecil
            sub = np.full(c.shape, np.inf)
            sub[np.ix_(bi, kj)] = c[np.ix_(bi, kj)]
            i, j = np.unravel_index(np.argmin(sub), sub.shape)
            pen_b, pen_k = {}, {}
        else:
            def penal(v):
                v = np.sort(v)
                return v[1] - v[0]
            pen_b = {i: penal(c[i, kj]) for i in bi}
            pen_k = {j: penal(c[bi, j]) for j in kj}
            mb, mk = max(pen_b.values()), max(pen_k.values())
            if mb >= mk:
                i = max(pen_b, key=lambda r: (pen_b[r], -r))
                j = kj[np.argmin(c[i, kj])]
            else:
                j = max(pen_k, key=lambda k: (pen_k[k], -k))
                i = bi[np.argmin(c[bi, j])]
        q = min(s[i], d[j])
        X[i, j] += q
        iterasi.append({"baris": pen_b, "kolom": pen_k, "alokasi": (int(i), int(j), float(q))})
        s[i] -= q
        d[j] -= q
        if s[i] <= 1e-9:
            ab[i] = False
        if d[j] <= 1e-9:
            ak[j] = False
    return X, iterasi


def total_biaya(X, c):
    return float((np.array(X) * np.array(c)).sum())


def optimum_transport(pasokan, permintaan, biaya):
    """Solusi optimum via LP (HiGHS) + nilai u, v dan indeks perbaikan dari dual."""
    s, d, c = np.array(pasokan, float), np.array(permintaan, float), np.array(biaya, float)
    m, n = c.shape
    A = np.zeros((m + n, m * n))
    for i in range(m):
        A[i, i * n:(i + 1) * n] = 1
    for j in range(n):
        A[m + j, j::n] = 1
    res = linprog(c.ravel(), A_eq=A, b_eq=np.concatenate([s, d]), bounds=[(0, None)] * (m * n), method="highs")
    if not res.success:
        return None
    X = np.round(res.x.reshape(m, n), 6)
    duals = res.eqlin.marginals
    u, v = duals[:m], duals[m:]
    # normalisasi supaya u1 = 0 (hanya mengubah titik acuan, bukan indeks)
    shift = u[0]
    u, v = u - shift, v + shift
    indeks = c - (u[:, None] + v[None, :])
    return {"X": X, "biaya": float(res.fun), "u": u, "v": v, "indeks": indeks}


def solve_transport(workshop, pasar, ongkos, total_unit: int | None = None) -> dict:
    """Jalankan semua tahap transportasi.

    workshop: nama, kapasitas; pasar: nama, permintaan; ongkos: matriks workshop x pasar (Rp/unit).
    total_unit: total produksi dari goal programming. Jika diberikan dan berbeda dari total
    kapasitas, pasokan tiap workshop diskalakan proporsional (metode sisa terbesar).
    """
    nama_s, nama_d = workshop["nama"].tolist(), pasar["nama"].tolist()
    kap = workshop["kapasitas"].to_numpy(float)
    dem = pasar["permintaan"].to_numpy(float)
    c = ongkos.reindex(index=nama_s, columns=nama_d).fillna(0.0).to_numpy(float)

    catatan = []
    pasokan = kap.copy()
    if total_unit is not None and abs(kap.sum() - total_unit) > 1e-9 and kap.sum() > 0:
        raw = kap / kap.sum() * total_unit
        pasokan = np.floor(raw)
        sisa = int(round(total_unit - pasokan.sum()))
        for idx in np.argsort(-(raw - pasokan))[:sisa]:
            pasokan[idx] += 1
        catatan.append(f"Kapasitas workshop ({kap.sum():g}) berbeda dari total produksi ({total_unit}); "
                       f"pasokan diskalakan proporsional menjadi {pasokan.astype(int).tolist()}.")

    s, d, c2, ns, nd, cat = seimbangkan(pasokan, dem, c, nama_s, nama_d)
    if cat:
        catatan.append(cat)

    X_nwc = nwc(s, d)
    X_lc = least_cost(s, d, c2)
    X_vam, iter_vam = vam(s, d, c2)
    opt = optimum_transport(s, d, c2)
    if opt is None:
        return {"status": "gagal", "pesan": "Model transportasi tidak layak."}
    awal = {"NWC": (X_nwc, total_biaya(X_nwc, c2)),
            "Least Cost": (X_lc, total_biaya(X_lc, c2)),
            "VAM": (X_vam, total_biaya(X_vam, c2))}
    terbaik_awal = min(awal, key=lambda k: awal[k][1])
    return {
        "status": "optimum", "catatan": catatan,
        "nama_s": ns, "nama_d": nd, "pasokan": s, "permintaan": d, "biaya_satuan": c2,
        "awal": awal, "terbaik_awal": terbaik_awal, "iterasi_vam": iter_vam,
        "optimum": opt,
        "penghematan": awal["NWC"][1] - opt["biaya"],
        "penghematan_persen": (awal["NWC"][1] - opt["biaya"]) / awal["NWC"][1] * 100 if awal["NWC"][1] else 0.0,
    }
