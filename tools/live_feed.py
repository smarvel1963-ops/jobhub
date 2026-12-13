# live_feed.py
# Save to: C:\MarvelApps\jobhub\tools\live_feed.py
# Copies the feed that is live on the site back into this folder. Used by .github/workflows/jobs.yml, twice:
#   python tools/live_feed.py before     before a build: the old job list (the half-size guard and "new today" compare to it) and
#                                        yesterday's government files (they stand in if USAJOBS is down)
#   python tools/live_feed.py all        after a FAILED build: every feed file, so the site goes out with yesterday's jobs, whole
# jobs/files.json is the feed's own list of its files (build_jobs.py writes it). A site from before that list: the fixed names below.
# Python 3.12+, standard library only. JOBHUB_LIVE (optional) = another address, for tests.

import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE = os.environ.get("JOBHUB_LIVE", "https://smarvel1963-ops.github.io/jobhub").rstrip("/")
NAME_OK = re.compile(r"^jobs(?:\.json|/(?:gov/|places/)?[A-Za-z0-9_]+\.json)$")      # only feed files, never a path out of the folder


def get(name):
    """One live file -> saved under the same name. True when it came whole and is JSON."""
    try:
        req = urllib.request.Request(f"{LIVE}/{name}", headers={"User-Agent": "JobHubFeed/1.0 (Marvel Corp)"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
        json.loads(body.decode("utf-8"))
    except Exception:
        return False
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(body)
    os.replace(tmp, path)
    return True


def names():
    """The live feed's own file list, or the names every feed had before there was a list."""
    if get("jobs/files.json"):
        d = json.loads((ROOT / "jobs/files.json").read_text(encoding="utf-8"))
        got = [n for n in (d.get("files") if isinstance(d, dict) else []) or [] if isinstance(n, str) and NAME_OK.match(n)]
        if got:
            return got
    old = ["jobs.json", "jobs/vocab.json", "jobs/places/index.json"] + [f"jobs/detail_{i:02d}.json" for i in range(64)]
    if get("jobs/places/index.json"):
        st = json.loads((ROOT / "jobs/places/index.json").read_text(encoding="utf-8")).get("states") or {}
        old += [f"jobs/places/{s}.json" for s in st if re.fullmatch(r"[A-Z]{2}", s)]
    return old


def main(what):
    files = names()
    if what == "before":
        files = [n for n in files if n in ("jobs.json", "jobs/new.json") or n.startswith("jobs/gov/")]
    with ThreadPoolExecutor(max_workers=8) as ex:
        got = list(ex.map(get, files))
    missing = [n for n, ok in zip(files, got) if not ok]
    print(f"live feed: {sum(got)} of {len(files)} files copied" + (f"; not there: {', '.join(missing[:8])}" if missing else ""), flush=True)
    if what == "before":
        return 0                                   # a first run has no live feed: not an error
    return 0 if (ROOT / "jobs.json").exists() and "jobs.json" not in missing else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "before"))
