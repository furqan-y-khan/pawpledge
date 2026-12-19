import shutil
import sqlite3
import tempfile
from pathlib import Path

roots = [
    Path(r"C:\Users\furka\AppData\Local\Google\Chrome\User Data"),
    Path(r"C:\Users\furka\AppData\Local\Microsoft\Edge\User Data"),
]
for root in roots:
    if not root.exists():
        continue
    for db in root.glob("*/Network/Cookies"):
        tmp = Path(tempfile.gettempdir()) / "cookies_check.sqlite"
        try:
            shutil.copyfile(db, tmp)
            con = sqlite3.connect(tmp)
            rows = con.execute("select host_key, count(*) from cookies group by host_key").fetchall()
            con.close()
            hits = {h: n for h, n in rows if any(k in h for k in ["kaggle", "youtube", "google", "github"])}
            print(db.parent.parent.name, "profile:", db.parent.parent, "hits:", hits)
        except Exception as e:
            print(db, "ERR", e)
