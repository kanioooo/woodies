import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["WOODIES_DB"] = os.path.join(tempfile.mkdtemp(), "app.db")
from streamlit.testing.v1 import AppTest

HAL = ["Beranda", "Data Master", "Import & Export", "Linear Programming", "Goal Programming",
       "Transportasi", "Ringkasan", "Simulasi"]
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
at = AppTest.from_file(os.path.join(root, "app.py"), default_timeout=60)
at.run()
for h in HAL:
    at.sidebar.radio[0].set_value(h).run()
    print(f"{h:22s} exception={len(at.exception)} error={len(at.error)}", [e.value[:80] for e in at.exception][:1])
