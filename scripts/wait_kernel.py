"""Poll a Kaggle kernel version until it leaves RUNNING/QUEUED, printing status periodically."""
import sys
import time

from kaggle.api.kaggle_api_extended import KaggleApi

version = sys.argv[1] if len(sys.argv) > 1 else "4"
api = KaggleApi()
api.authenticate()
kernel = f"furkaan309/pawpledge-ai-fur-good-models/{version}"
last = None
while True:
    try:
        r = api.kernels_status(kernel)
        status = str(r.status)
        msg = getattr(r, "failure_message", "") or ""
        if status != last:
            print(time.strftime("%H:%M:%S"), status, msg, flush=True)
            last = status
        if "RUNNING" not in status and "QUEUED" not in status:
            print("FINISHED", time.strftime("%H:%M:%S"), status, msg, flush=True)
            break
    except Exception as e:
        print("poll error:", type(e).__name__, str(e)[:200], flush=True)
    time.sleep(90)
