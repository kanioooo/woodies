import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ["WOODIES_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
import numpy as np
from core import db, models as m

d = db.muat_semua()

def test_lp():
    r = m.solve_lp(d["produk"], d["biaya"], d["sumber_daya"])
    assert r["status"] == "optimum"
    print("LP x", r["x"].round(3).to_dict(), "Z", round(r["Z"]))
    print(r["tabel_sd"].round(4).to_string())
    ri = m.solve_lp(d["produk"], d["biaya"], d["sumber_daya"], bulat=True)
    print("LP bulat", ri["x"].to_dict(), ri["Z"])

def test_gp():
    r = m.solve_gp(d["produk"], d["biaya"], d["sumber_daya"], d["sasaran"])
    print("GP kontinu", r["x_kontinu"].round(2).to_dict(), r["langkah"])
    r2 = m.solve_gp(d["produk"], d["biaya"], d["sumber_daya"], d["sasaran"], bulat=True)
    print("GP bulat", r2["x"].to_dict(), r2["total_unit"], r2["keuntungan"])
    print(r2["tabel_sasaran"].to_string())
    print(r2["tabel_kendala"].to_string())

def test_transport():
    t = m.solve_transport(d["workshop"], d["pasar"], d["ongkos"].set_index("workshop"), total_unit=88)
    for k, (X, c) in t["awal"].items():
        print(k, c)
        print(X.astype(int))
    print("opt", t["optimum"]["biaya"]); print(t["optimum"]["X"].astype(int))
    print("u", t["optimum"]["u"], "v", t["optimum"]["v"])
    print(t["optimum"]["indeks"].round(2))
    print("hemat", t["penghematan"], round(t["penghematan_persen"],1))

if __name__ == "__main__":
    test_lp(); test_gp(); test_transport()
