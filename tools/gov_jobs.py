# gov_jobs.py
# Save to: C:\MarvelApps\jobhub\tools\gov_jobs.py
# Federal jobs (USAJOBS) in their own folder, jobs/gov/ - NEVER in jobs.json, which is full: a government row there would push a
# company's job out (12/12/2026). A phone downloads only the states the person can reach:
#   jobs/gov/index.json      {"made", "credit", "fields", "n", "st": {"AR": [jobs, south, west, north, east]}, "us": jobs}
#   jobs/gov/AR.json ...     one file per state: the jobs with a place in it, its own places and map points first
#   jobs/gov/US.json         remote jobs and jobs with no one place
#   jobs/gov/detail_00..63   the text of each job, by the same shard rule as the company jobs
# No USAJOBS key = index.json says 0 and there is nothing else. USAJOBS down for a day = yesterday's files stay (up to a week).
# USAJOBS terms (read 12/12/2026): free to reuse, also in a product that is sold; say USAJOBS is the source, link the official
# announcement, give the date it was pulled, and never look like a government app (developer.usajobs.gov/guides/terms-of-service).
# Python 3.12+, standard library only.

import json
from datetime import datetime, timezone
from pathlib import Path

CREDIT = ("Federal jobs from USAJOBS.gov, pulled on the date shown. Job Hub is not run, sponsored or approved by the U.S. government. "
          "The official announcement is the one that counts.")
STATE_BYTES = 700_000        # biggest state file (about 150 KB over the air); the oldest postings are left out past it
KEEP_DAYS = 7                # how long yesterday's files may stand in while USAJOBS is down
POINTS = 6                   # map points per job per state


def _dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def old_index(folder):
    """The index now on disk (the live one, downloaded before the build), or None."""
    try:
        d = json.loads((Path(folder) / "index.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and d.get("n") and isinstance(d.get("st"), dict) else None
    except Exception:
        return None


def old_days(folder):
    """{job id: the day this robot first saw it, "" when that was more than 2 days ago} from the files now on disk."""
    out = {}
    for p in Path(folder).glob("[A-Z][A-Z].json"):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            f = d["fields"]
            i, k = f.index("id"), f.index("day")
            for r in d["m"]:
                out[r[i]] = r[k] or ""
        except Exception:
            continue
    return out


def can_stand_in(folder, now):
    """True when the files on disk are whole and young enough to publish again."""
    ix = old_index(folder)
    if not ix:
        return False
    try:
        made = datetime.fromisoformat(str(ix["made"]).replace("Z", "+00:00"))
        made = made if made.tzinfo else made.replace(tzinfo=timezone.utc)
    except Exception:
        return False
    need = [f"{st}.json" for st in ix["st"]] + (["US.json"] if ix.get("us") else []) + [f"detail_{i:02d}.json" for i in range(64)]
    return (now - made).days < KEEP_DAYS and all((Path(folder) / n).exists() for n in need)


def clear(folder):
    for p in Path(folder).glob("*.json"):
        p.unlink()


def split(jobs):
    """{"AR": [(job, places in AR)], ..., "US": [(job, [])]}. A job in several states is in each one's list."""
    out = {}
    for j in jobs:
        by = {}
        for pl in j.get("gov_places") or []:          # (name, state, lat, lon)
            if pl[1]:
                by.setdefault(pl[1], []).append(pl)
        if j["remote"] or not by:
            out.setdefault("US", []).append((j, []))
        for st, pls in by.items():
            out.setdefault(st, []).append((j, pls))
    return out


def write(folder, jobs, made, fields, row_of, short_loc, geo_points, write_atomic, log):
    """Writes the index and the state files. jobs = newest first, each with kw / shard / geo / ben / close / day set.
    Returns the jobs that made it into at least one file."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    index = {"made": made, "credit": CREDIT, "fields": fields, "n": 0, "st": {}, "us": 0}
    used, left_out, total = {}, 0, 0
    for st, pairs in sorted(split(jobs).items()):
        rows, size, box = [], 400, None
        for j, pls in pairs:
            row = j
            if pls:
                pts = geo_points([p[0] for p in pls if not p[2]], [(p[2], p[3]) for p in pls], POINTS)      # a town's name only when USAJOBS gave no point
                row = {**j, "state": st, "loc": short_loc([p[0] for p in pls]), "geo": pts or 0}
            txt = _dumps(row_of(row))
            n = len(txt.encode("utf-8")) + 2
            if size + n > STATE_BYTES:
                left_out += 1
                continue
            rows.append(txt)
            size += n
            used[j["id"]] = j
            for la, lo in (row["geo"] or []) if pls else []:
                box = [la, lo, la, lo] if not box else [min(box[0], la), min(box[1], lo), max(box[2], la), max(box[3], lo)]
        head = _dumps({"made": made, "st": st, "fields": fields})[:-1]
        write_atomic(folder / f"{st}.json", head + ',"m":[\n' + ",\n".join(rows) + "\n]}\n")
        total += size
        if st == "US":
            index["us"] = len(rows)
        else:
            index["st"][st] = [len(rows)] + (box or [])
    index["n"] = len(used)
    write_atomic(folder / "index.json", _dumps(index) + "\n")
    log(f"Government jobs: {len(used)} in {len(index['st'])} states + {index['us']} remote / any place, {total / 1e6:.1f} MB in jobs/gov/"
        + (f"; {left_out} rows left out of full state files" if left_out else ""))
    return list(used.values())
