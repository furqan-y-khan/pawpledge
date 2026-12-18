import json, glob, os

d = r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\competition_info"


def find_content(o):
    if isinstance(o, dict):
        if "content" in o and isinstance(o["content"], str):
            return o["content"]
        for v in o.values():
            r = find_content(v)
            if r:
                return r
    elif isinstance(o, list):
        for v in o:
            r = find_content(v)
            if r:
                return r
    return None


for f in sorted(glob.glob(os.path.join(d, "*.json"))):
    raw = open(f, encoding="utf-8-sig").read()
    try:
        obj = json.loads(raw)
    except Exception as e:
        print("FAIL", os.path.basename(f), e)
        continue
    content = find_content(obj)
    name = os.path.splitext(os.path.basename(f))[0]
    out = os.path.join(d, name + ".txt")
    open(out, "w", encoding="utf-8").write(content or "")
    print(name, len(content or ""))
