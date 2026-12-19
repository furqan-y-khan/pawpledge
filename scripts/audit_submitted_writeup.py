"""Audit the submitted Kaggle Writeup through the public Hackathon API.

Usage: python scripts/audit_submitted_writeup.py [hackathon_writeup_id]
Reads the official public API (API token in KAGGLE_API_TOKEN) and reports:
- publication/track/team state
- cover, media gallery (YouTube URL + images), additional links, attachments
- whether the body still contains placeholders or lost Markdown structure.
Exits non-zero if anything needs fixing.
"""
import argparse
import json
import os
import re
import sys

from kagglesdk import KaggleClient, KaggleEnv
from kagglesdk.competitions.types.hackathon_api_service import ApiGetHackathonWriteUpRequest

COMPETITION = "petfinder-ai-fur-good"
EXPECTED_VIDEO = "https://www.youtube.com/watch?v=EuZjSfZgT0s"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("writeup_id", nargs="?", type=int, default=98735)
    args = ap.parse_args()
    client = KaggleClient(env=KaggleEnv.PROD, api_token=os.environ["KAGGLE_API_TOKEN"])
    req = ApiGetHackathonWriteUpRequest()
    req.competition_name = COMPETITION
    req.hackathon_write_up_id = args.writeup_id
    resp = client.competitions.hackathon_api_client.get_hackathon_write_up(req)
    w = resp.to_field_map()
    write_up = w["write_up"]
    msg = write_up.get("message") or {}
    md = msg.get("rawMarkdown") or ""
    links = write_up.get("writeUpLinks") or []
    attachments = msg.get("attachments") or []
    problems = []

    print("title:", write_up.get("title"))
    print("subtitle:", write_up.get("subtitle"))
    print("state:", write_up.get("contentState"), "| published:", write_up.get("publishTime"))
    print("track ids:", w.get("hackathon_track_ids"), "| competition:", w.get("competition_id"))
    print("cover:", write_up.get("coverImageUrl"), "| saved cover:", write_up.get("savedCoverImageUrl"))

    video = [l for l in links if l.get("mediaType") == "VIDEO"]
    images = [l for l in links if l.get("location") == "CAROUSEL" and l.get("mediaType") == "IMAGE"]
    additional = [l for l in links if l.get("location") == "ADDITIONAL_LINKS"]
    print("gallery video:", [v.get("url") for v in video])
    print("gallery images:", len(images), [i.get("title") for i in images])
    print("additional links:", [(a.get("title"), a.get("url")) for a in additional])
    print("attachments:", [(a.get("name"), a.get("fileType")) for a in attachments])

    if write_up.get("contentState") != "PUBLISHED":
        problems.append("Writeup is not PUBLISHED")
    if 11048 not in (w.get("hackathon_track_ids") or []):
        problems.append("Main Track (11048) is not selected")
    if not any(v.get("url") == EXPECTED_VIDEO for v in video):
        problems.append("Media Gallery does not contain the expected YouTube video")
    if not images:
        problems.append("Media Gallery has no images")
    if not any("github.com/furqan-y-khan/pawpledge" in (a.get("url") or "") for a in additional):
        problems.append("GitHub repo is not in Additional Links")
    if not any("furqan-y-khan.github.io/pawpledge" in (a.get("url") or "") for a in additional):
        problems.append("Live demo is not in Additional Links")
    if not any("pawpledge-ai-fur-good-models" in (a.get("url") or "") for a in additional):
        problems.append("Notebook link is not in Additional Links")
    if not any((a.get("name") or "").endswith(".ipynb") for a in attachments):
        problems.append("Notebook is not attached as a file")
    if "YOUR_VIDEO_ID" in md:
        problems.append(f"Body still contains YOUR_VIDEO_ID ({md.count('YOUR_VIDEO_ID')}x)")
    if EXPECTED_VIDEO not in md:
        problems.append("Body does not contain the actual YouTube URL")
    if md.count("## ") < 5:
        problems.append("Body lost Markdown headings (paste raw Markdown, not rendered text)")
    if md.count("**") < 10:
        problems.append("Body lost Markdown bold markers (paste raw Markdown)")
    if md.count("|") < 10:
        problems.append("Body tables are not Markdown tables (paste raw Markdown)")

    print("\nbody chars:", len(md), "| placeholder count:", md.count("YOUR_VIDEO_ID"),
          "| headings:", md.count("## "), "| bold markers:", md.count("**"), "| pipes:", md.count("|"))
    print("\nISSUES:")
    if problems:
        for p in problems:
            print(" -", p)
        print("\nVERDICT: needs editing")
        sys.exit(1)
    print(" none")
    print("VERDICT: OK")


if __name__ == "__main__":
    main()
