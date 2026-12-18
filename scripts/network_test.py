import socket
import urllib.request
import os

socket.setdefaulttimeout(15)
print("proxy env:", {k: v for k, v in os.environ.items() if "PROXY" in k.upper()})
for url in [
    "https://api.github.com/",
    "https://github.com/",
    "https://api.kaggle.com/",
    "https://huggingface.co/",
    "https://pypi.org/simple/",
]:
    try:
        r = urllib.request.urlopen(url, timeout=15)
        print(url, r.status)
    except Exception as e:
        print(url, "ERR", type(e).__name__, e)
