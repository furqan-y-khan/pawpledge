import time
import urllib.parse

import requests
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk.competitions.types.competition_api_service import ApiDownloadDataFilesRequest

api = KaggleApi()
api.authenticate()
print("authenticated as", api.get_config_value("username"))

with api.build_kaggle_client() as kaggle:
    req = ApiDownloadDataFilesRequest()
    req.competition_name = "petfinder-ai-fur-good"
    try:
        resp = kaggle.competitions.competition_api_client.download_data_files(req)
        parsed = urllib.parse.urlparse(resp.url)
        print("competition url host:", parsed.netloc, "path:", parsed.path[:100])
        comp_url = resp.url
    except Exception as e:
        print("competition request failed:", type(e).__name__, e)
        comp_url = None

    if comp_url:
        try:
            r = requests.get(comp_url, headers={"Range": "bytes=0-1023"}, stream=True, timeout=30)
            print("range status:", r.status_code, "content-length:", r.headers.get("Content-Length"),
                  "accept-ranges:", r.headers.get("Accept-Ranges"), "host:", urllib.parse.urlparse(r.url).netloc)
            t0 = time.time()
            chunk = next(r.iter_content(1024), b"")
            print("first chunk bytes:", len(chunk), "in", round(time.time() - t0, 2), "s")
            r.close()
        except Exception as e:
            print("GET failed:", type(e).__name__, e)
