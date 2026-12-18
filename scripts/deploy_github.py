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


if __name__ == "__main__":
    steps = sys.argv[1:] or ["repo", "main", "pages", "enable", "verify"]
    if "repo" in steps:
        ensure_repo()
    if "main" in steps:
        push_main()
    if "pages" in steps:
        push_pages()
    if "enable" in steps:
        enable_pages()
    if "verify" in steps:
        verify()
