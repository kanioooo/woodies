import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["WOODIES_DB"] = os.path.join(tempfile.mkdtemp(), "app.db")
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
at = AppTest.from_file(os.path.join(root, "app.py"), default_timeout=90)
at.run()
assert not at.exception, [e.message for e in at.exception]
if hasattr(at, "_registered_pages"):
    assert any(info.get("page_name") == "Kalkulator" for info in at._registered_pages.values())
    halaman = list(at._registered_pages.items())
else:
    from streamlit.util import calc_hash

    halaman = [(calc_hash("halaman_kalkulator"), {"page_name": "Kalkulator"})]
for page_hash, info in halaman:
    at._page_hash = page_hash
    at.run()
    print(f"{info.get('page_name', page_hash):30s} exception={len(at.exception)} error={len(at.error)}")
    assert not at.exception, [e.message for e in at.exception]

at._page_hash = calc_hash("halaman_kalkulator")
at.run()
next(button for button in at.button if button.label == "Isi contoh").click().run()
assert len(at.session_state["kal_kasus"]["produk"]) == 3
next(button for button in at.button if button.label == "Hitung").click().run()
assert at.session_state["kal_hasil_lp"]["status"] == "optimum"
assert round(at.session_state["kal_hasil_lp"]["Z"]) == 40_000
next(button for button in at.button if button.label == "Tambah produk").click().run()
assert len(at.session_state["kal_kasus"]["produk"]) == 4
produk_baru = at.session_state["kal_kasus"]["produk"][-1]["kode"]
next(widget for widget in at.multiselect if widget.label == "Produk yang akan dihapus").set_value(
    [produk_baru]
).run()
next(button for button in at.button if button.label == "Hapus produk terpilih").click().run()
assert len(at.session_state["kal_kasus"]["produk"]) == 3
next(button for button in at.button if button.label == "Hitung").click().run()
assert round(at.session_state["kal_hasil_lp"]["Z"]) == 40_000
assert not at.exception, [e.message for e in at.exception]
