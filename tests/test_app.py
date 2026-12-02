import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["WOODIES_DB"] = os.path.join(tempfile.mkdtemp(), "app.db")
from streamlit.testing.v1 import AppTest

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
at = AppTest.from_file(os.path.join(root, "app.py"), default_timeout=90)
at.run()
assert not at.exception, [e.message for e in at.exception]
for page_hash, info in list(at._registered_pages.items()):
    at._page_hash = page_hash
    at.run()
    print(f"{info.get('page_name', page_hash):30s} exception={len(at.exception)} error={len(at.error)}")
    assert not at.exception, [e.message for e in at.exception]
