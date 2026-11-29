"""
SAVE AS: make_us_zips.py   LOCATION: C:/MarvelApps/jobhub/tools/make_us_zips.py

ONE-TIME: makes tools/us_zips.tsv - every US ZIP (50 states + DC) with its town and centre point - from the copy UseMart already
keeps on this PC (GeoNames postal codes, download.geonames.org/export/zip/US.zip, CC BY 4.0 - credited in the app and on the
privacy page). UseMart keeps Arkansas in a migration and the other 49 states + DC in a TSV; this joins them. Nothing is downloaded.
The daily feed build (build_jobs.py) reads tools/us_zips.tsv to put a map point on each job and to write jobs/places/*.json, the
small per-state lists the phone reads when the person types where they want to work (Scott 11/29: "the jobs should sort according
to closest geography to where client choose and go further out from that").

RUN (from C:/MarvelApps/jobhub):   python tools/make_us_zips.py
"""
import re
from pathlib import Path

USEMART = Path("C:/MarvelApps/usemart/db")
OUT = Path(__file__).resolve().parent / "us_zips.tsv"


def main():
    rows = {}
    for line in (USEMART / "data" / "us_zips.tsv").read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        z, place, lat, lng, county, st = (line.split("\t") + [""] * 6)[:6]
        if re.fullmatch(r"\d{5}", z) and st:
            rows[z] = (place, float(lat), float(lng), st)
    ar = 0
    pat = re.compile(r"\('(\d{5})',\s*'((?:[^']|'')*)',\s*(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?),")
    for m in pat.finditer((USEMART / "migrations" / "086_statewide_zips.sql").read_text(encoding="utf-8")):
        z, place, lat, lng = m.group(1), m.group(2).replace("''", "'"), float(m.group(3)), float(m.group(4))
        if z not in rows:
            rows[z] = (place, lat, lng, "AR")
            ar += 1
    lines = ["# us_zips.tsv - every US ZIP (50 states + DC): zip, town, lat, lng, state. GeoNames postal codes "
             "(download.geonames.org/export/zip/US.zip), CC BY 4.0. Made by tools/make_us_zips.py from UseMart's copy."]
    for z in sorted(rows):
        p, la, lo, st = rows[z]
        lines.append(f"{z}\t{p}\t{la:.4f}\t{lo:.4f}\t{st}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    sts = {r[3] for r in rows.values()}
    print(f"{len(rows):,} ZIPs ({ar} Arkansas) in {len(sts)} states -> {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
