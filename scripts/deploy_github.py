"""Create/push the public GitHub repo and deploy app/ to GitHub Pages (gh-pages branch).

Uses the GitHub credential already stored in git's credential helper. The token never leaves this process.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
APP = ROOT / "app"
OWNER = "furqan-y-khan"
REPO = "pawpledge"
PAGES_URL = f"https://{OWNER}.github.io/{REPO}/"
API = "https://api.github.com"


def git_token():
    p = subprocess.run(["git", "credential", "fill"], input=b"protocol=https\nhost=github.com\n\n",
                       capture_output=True, timeout=30, cwd=str(ROOT))
    for line in p.stdout.decode("utf-8", "replace").splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    raise RuntimeError("No stored GitHub token")


TOKEN = git_token()


def api(method, path, body=None, ok=(200, 201, 204, 404, 409, 422)):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "pawpledge-deploy",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            parsed = json.loads(raw) if raw else {}
        except Exception:
            parsed = {"raw": raw}
        if e.code in ok:
            return e.code, parsed
        raise


def run(cmd, cwd=None, check=True):
    print("+", " ".join(cmd) if isinstance(cmd, list) else cmd, flush=True)
    p = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip()[-2000:])
    if p.stderr.strip():
        print(p.stderr.strip()[-2000:], file=sys.stderr)
    if check and p.returncode != 0:
        raise RuntimeError(f"command failed ({p.returncode}): {cmd}")
    return p


def ensure_repo():
    status, repo = api("GET", f"/repos/{OWNER}/{REPO}")
    if status == 404:
        status, repo = api("POST", "/user/repos", {
            "name": REPO,
            "description": "PawPledge — turn boops into bowls. AI-powered pet fundraising system for PetFinder.my AI Fur Good.",
            "private": False,
            "has_issues": True,
            "homepage": PAGES_URL,
        })
        print("created repo:", repo.get("html_url"), "status", status)
    else:
        print("repo exists:", repo.get("html_url"))
    api("PATCH", f"/repos/{OWNER}/{REPO}", {"homepage": PAGES_URL,
                                           "description": "PawPledge — turn boops into bowls. AI-powered pet fundraising system for PetFinder.my AI Fur Good."})


def push_main():
    if not (ROOT / ".git").exists():
        run(["git", "init", "-b", "main"], cwd=ROOT)
    run(["git", "config", "user.name", "furqan-y-khan"], cwd=ROOT)
    run(["git", "config", "user.email", "furkaan309@gmail.com"], cwd=ROOT)
    remotes = run(["git", "remote"], cwd=ROOT, check=False).stdout
    if "origin" not in remotes.split():
        run(["git", "remote", "add", "origin", f"https://github.com/{OWNER}/{REPO}.git"], cwd=ROOT)
    run(["git", "add", "-A"], cwd=ROOT)
    status = run(["git", "status", "--porcelain"], cwd=ROOT).stdout.strip()
    if status:
        run(["git", "commit", "-m", "PawPledge: app, models, notebook and docs"], cwd=ROOT)
    else:
        print("nothing to commit on main")
    run(["git", "branch", "-M", "main"], cwd=ROOT)
    p = run(["git", "push", "-u", "origin", "main"], cwd=ROOT, check=False)
    if p.returncode != 0:
        print("main push failed; retry after fetch/rebase may be needed")


def push_pages():
    tmp = Path(tempfile.gettempdir()) / "pawpledge-pages-deploy"
    if tmp.exists():
        shutil.rmtree(tmp)
    shutil.copytree(APP, tmp, ignore=shutil.ignore_patterns("node_modules", "package.json", "package-lock.json",
                                                             ".deploy", "*.map", "__pycache__"))
    run(["git", "init", "-b", "gh-pages"], cwd=tmp)
    run(["git", "config", "user.name", "furqan-y-khan"], cwd=tmp)
    run(["git", "config", "user.email", "furkaan309@gmail.com"], cwd=tmp)
    run(["git", "add", "-A"], cwd=tmp)
    run(["git", "commit", "-m", "Deploy PawPledge to GitHub Pages"], cwd=tmp)
    p = run(["git", "push", "--force", f"https://github.com/{OWNER}/{REPO}.git", "HEAD:gh-pages"], cwd=tmp, check=False)
    if p.returncode != 0:
        raise RuntimeError("gh-pages push failed")


def enable_pages():
    status, pages = api("GET", f"/repos/{OWNER}/{REPO}/pages")
    body = {"source": {"branch": "gh-pages", "path": "/"}}
    if status == 404:
        status, pages = api("POST", f"/repos/{OWNER}/{REPO}/pages", body)
        print("pages enabled:", status)
    else:
        status, pages = api("PUT", f"/repos/{OWNER}/{REPO}/pages", body)
        print("pages updated:", status, pages.get("html_url") or pages)
    status, pages = api("GET", f"/repos/{OWNER}/{REPO}/pages")
    print("pages:", pages.get("html_url"), "status:", pages.get("status"))


def verify(url=PAGES_URL, tries=30):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "pawpledge-deploy"})
            with urllib.request.urlopen(req, timeout=30) as r:
                print("LIVE:", url, r.status, len(r.read()), "bytes")
                return True
        except Exception as e:
            print(f"waiting for Pages ({i+1}/{tries}):", type(e).__name__, str(e)[:120], flush=True)
            time.sleep(10)
    return False


WORKFLOW_YML = """name: Deploy PawPledge to GitHub Pages

on:
  push:
    branches: [main]
    paths:
      - "app/**"
      - ".github/workflows/pages.yml"
  workflow_dispatch:

permissions:
  contents: read
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  deploy:
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Setup Pages
        uses: actions/configure-pages@v5
      - name: Upload artifact
        uses: actions/upload-pages-artifact@v3
        with:
          path: app
      - name: Deploy to GitHub Pages
        id: deployment
        uses: actions/deploy-pages@v4
"""


def enable_pages_via_actions():
    wf = ROOT / ".github" / "workflows" / "pages.yml"
    wf.parent.mkdir(parents=True, exist_ok=True)
    wf.write_text(WORKFLOW_YML, encoding="utf-8")
    run(["git", "add", "-A"], cwd=ROOT)
    if run(["git", "status", "--porcelain"], cwd=ROOT).stdout.strip():
        run(["git", "commit", "-m", "Add GitHub Pages workflow"], cwd=ROOT)
        run(["git", "push", "origin", "main"], cwd=ROOT)
    status, pages = api("GET", f"/repos/{OWNER}/{REPO}/pages")
    if status == 404:
        status, pages = api("POST", f"/repos/{OWNER}/{REPO}/pages", {"build_type": "workflow"})
    else:
        status, pages = api("PUT", f"/repos/{OWNER}/{REPO}/pages", {"build_type": "workflow"})
    print("pages config:", status, pages.get("html_url") if isinstance(pages, dict) else pages)
    status, _ = api("POST", f"/repos/{OWNER}/{REPO}/actions/workflows/pages.yml/dispatches", {"ref": "main"})
    print("workflow dispatch:", status, flush=True)
    for i in range(60):
        st, runs = api("GET", f"/repos/{OWNER}/{REPO}/actions/workflows/pages.yml/runs?per_page=5")
        for r in (runs.get("workflow_runs", []) if isinstance(runs, dict) else []):
            print("run", r.get("id"), r.get("status"), r.get("conclusion"), r.get("html_url"), flush=True)
            if r.get("status") == "completed":
                if r.get("conclusion") == "success":
                    return verify()
                print("Workflow did not succeed:", r.get("conclusion"), r.get("html_url"))
                return False
        time.sleep(10)
    return False


if __name__ == "__main__":
    steps = sys.argv[1:] or ["repo", "main", "enable_pages_action", "verify"]
    if "repo" in steps:
        ensure_repo()
    if "main" in steps:
        push_main()
    if "pages" in steps:
        push_pages()
    if "enable" in steps:
        enable_pages()
    if "enable_pages_action" in steps:
        enable_pages_via_actions()
    if "verify" in steps:
        verify()
