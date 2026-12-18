import re
import urllib.request
from pathlib import Path

out = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\app\assets\fonts")
out.mkdir(parents=True, exist_ok=True)

url = ("https://fonts.googleapis.com/css2?family=Baloo+2:wght@600;700;800"
       "&family=Inter:wght@400;500;600;700&display=swap")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
req = urllib.request.Request(url, headers={"User-Agent": UA})
css = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
print(css[:400])

# Keep only the latin subset blocks (marked /* latin */) and download woff2 files.
blocks = re.findall(r"/\* ([\w-]+) \*/\s*@font-face\s*\{(.*?)\}", css, flags=re.S)
css_lines = []
for subset, body in blocks:
    if subset != "latin":
        continue
    family = re.search(r"font-family:\s*'([^']+)'", body).group(1)
    weight = re.search(r"font-weight:\s*(\d+)", body).group(1)
    src = re.search(r"url\(([^)]+)\)", body).group(1)
    fname = f"{family.replace(' ', '')}-{weight}.woff2"
    if not (out / fname).exists():
        r = urllib.request.Request(src, headers={"User-Agent": UA})
        data = urllib.request.urlopen(r, timeout=60).read()
        (out / fname).write_bytes(data)
    print("font:", family, weight, fname, (out / fname).stat().st_size)
    css_lines.append(
        "@font-face{font-family:'%s';font-style:normal;font-weight:%s;font-display:swap;"
        "src:url('assets/fonts/%s') format('woff2');}" % (family, weight, fname)
    )

(out.parent / "fonts.css").write_text("\n".join(css_lines), encoding="utf-8")
print("wrote", out.parent / "fonts.css")
