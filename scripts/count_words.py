import re
import sys
from pathlib import Path

p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\docs\writeup.md")
t = p.read_text(encoding="utf-8")
print(str(p))
print("whitespace words:", len(t.split()))
print("alnum tokens:", len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-\./%]*", t)))
print("chars:", len(t))
