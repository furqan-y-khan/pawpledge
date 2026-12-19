"""Stream live Kaggle kernel logs (SSE) using the kaggle SDK client."""
import sys
from kaggle.api.kaggle_api_extended import KaggleApi

KERNEL = sys.argv[1] if len(sys.argv) > 1 else "furkaan309/pawpledge-ai-fur-good-models"
api = KaggleApi()
api.authenticate()
try:
    for ev in api.kernels_logs_stream(KERNEL):
        data = ev.get("data", "")
        if data is not None:
            print(str(data).rstrip("\n"), flush=True)
except Exception as e:
    print("STREAM ENDED:", type(e).__name__, str(e)[:300], flush=True)
