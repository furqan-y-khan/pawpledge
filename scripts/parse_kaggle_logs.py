"""Parse `kaggle kernels logs` output (JSON line events) and print compact readable text."""
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text(encoding="utf-8", errors="replace")
# The CLI prints a JSON array (possibly split over lines) or JSON-lines events.
events = []
try:
    obj = json.loads(text)
    events = obj if isinstance(obj, list) else [obj]
except Exception:
    for line in text.splitlines():
        line = line.strip().lstrip(",")
        if not line:
            continue
        try:
            ev = json.loads(line)
            events.append(ev)
        except Exception:
            pass
out = []
for ev in events:
    if isinstance(ev, dict):
        data = ev.get("data", "")
        stream = ev.get("stream_name", "")
        if data:
            out.append(("ERR " if stream == "stderr" else "") + str(data).rstrip("\n"))
    else:
        out.append(str(ev))
print("\n".join(out))
