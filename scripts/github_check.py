import subprocess
import json
import urllib.request

# Retrieve stored GitHub credential from git credential helper without printing it.
inp = "protocol=https\nhost=github.com\n\n"
p = subprocess.run(
    ["git", "credential", "fill"],
    input=inp.encode(),
    capture_output=True,
    timeout=30,
)
data = {}
for line in p.stdout.decode("utf-8", "replace").splitlines():
    if "=" in line:
        k, v = line.split("=", 1)
        data[k] = v

token = data.get("password")
username = data.get("username")
print("git credential username:", username, "| token present:", bool(token))
if not token:
    raise SystemExit("No stored GitHub token available")

req = urllib.request.Request(
    "https://api.github.com/user",
    headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "dsh-agent",
    },
)
with urllib.request.urlopen(req, timeout=30) as r:
    me = json.load(r)
    print("auth ok:", me.get("login"), "| public_repos:", me.get("public_repos"))

req = urllib.request.Request(
    "https://api.github.com/user/repos?per_page=100&sort=updated",
    headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "dsh-agent",
    },
)
with urllib.request.urlopen(req, timeout=30) as r:
    repos = json.load(r)
for repo in repos[:20]:
    print("repo:", repo["full_name"], "private=", repo["private"], "updated=", repo["updated_at"])
