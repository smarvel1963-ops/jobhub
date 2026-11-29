"""
SAVE AS: places.py   LOCATION: C:/MarvelApps/jobhub/tools/places.py

WHERE A JOB IS, AS A MAP POINT (Scott 11/29: "the jobs should sort according to closest geography to where client choose and go
further out from that"). Used by build_jobs.py:
  - geo_points(texts, pts)  -> up to 6 [lat, lon] points for a job (one per US place it lists; USAJOBS gives its own points)
  - write_phone_files(dir)  -> jobs/places/index.json + one small file per state (towns + ZIPs), which the phone reads to turn
                               "Conway, AR" or "72032" into a point. Only the state the person types is ever downloaded.
Data: tools/us_zips.tsv (GeoNames postal codes, CC BY 4.0 - see make_us_zips.py). A town's point = the middle of its ZIPs.
Nothing here guesses: a location we can't place gets no point (the phone then falls back to its state, then the end of the list).
"""
import json
import re
from pathlib import Path

ZIPS_FILE = Path(__file__).resolve().parent / "us_zips.tsv"
CREDIT = "Places: GeoNames postal codes (geonames.org), CC BY 4.0"
STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut",
    "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
NAME_TO_CODE = {v.lower(): k for k, v in STATE_NAMES.items()}
# Names job boards use that the post office doesn't (or that sit in another town's ZIPs).
ALIASES = {
    "new york city": ("new york", "NY"), "nyc": ("new york", "NY"), "manhattan": ("new york", "NY"),
    "queens": ("long island city", "NY"), "the bronx": ("bronx", "NY"),
    "washington dc": ("washington", "DC"), "washington d c": ("washington", "DC"), "district of columbia": ("washington", "DC"),
    "la": ("los angeles", "CA"), "sf": ("san francisco", "CA"), "philly": ("philadelphia", "PA"), "vegas": ("las vegas", "NV"),
    "nola": ("new orleans", "LA"), "dfw": ("dallas", "TX"), "atl": ("atlanta", "GA"), "chi": ("chicago", "IL"),
    "bay area": ("san francisco", "CA"), "san francisco bay area": ("san francisco", "CA"), "sf bay area": ("san francisco", "CA"),
    "silicon valley": ("san jose", "CA"), "foster city": ("san mateo", "CA"), "tysons": ("mclean", "VA"),
    "tysons corner": ("mclean", "VA"), "starbase": ("brownsville", "TX"), "creve coeur": ("saint louis", "MO"),
    "elk grove": ("elk grove village", "IL"), "tukwila": ("seattle", "WA"), "glendale": ("denver", "CO"),
}
# A town alone, no state - only the big, one-of-a-kind names (from build_jobs.CITY_STATE, kept here so this file stands alone).
CITY_ONLY = {
    "san francisco": "CA", "seattle": "WA", "austin": "TX", "boston": "MA", "chicago": "IL", "los angeles": "CA", "denver": "CO",
    "atlanta": "GA", "miami": "FL", "dallas": "TX", "houston": "TX", "philadelphia": "PA", "phoenix": "AZ", "san diego": "CA",
    "salt lake city": "UT", "nashville": "TN", "pittsburgh": "PA", "minneapolis": "MN", "detroit": "MI", "raleigh": "NC",
    "charlotte": "NC", "san jose": "CA", "palo alto": "CA", "mountain view": "CA", "menlo park": "CA", "sunnyvale": "CA",
    "redwood city": "CA", "oakland": "CA", "jersey city": "NJ", "saint louis": "MO", "indianapolis": "IN", "little rock": "AR",
    "bentonville": "AR", "memphis": "TN", "new orleans": "LA", "oklahoma city": "OK", "tulsa": "OK", "baltimore": "MD",
    "san antonio": "TX", "irvine": "CA", "santa monica": "CA", "boulder": "CO", "ann arbor": "MI", "tampa": "FL", "orlando": "FL",
    "las vegas": "NV", "sacramento": "CA", "cincinnati": "OH", "cleveland": "OH", "milwaukee": "WI", "omaha": "NE", "reston": "VA",
    "mclean": "VA", "huntsville": "AL", "colorado springs": "CO", "albuquerque": "NM", "honolulu": "HI", "boise": "ID",
    "lehi": "UT", "scottsdale": "AZ", "tempe": "AZ", "plano": "TX", "frisco": "TX", "fort worth": "TX", "san mateo": "CA",
    "south san francisco": "CA", "emeryville": "CA", "louisville": "KY", "jacksonville": "FL", "fort lauderdale": "FL",
    "hoboken": "NJ", "stamford": "CT", "long beach": "CA", "pasadena": "CA", "burbank": "CA", "santa clara": "CA",
    "cupertino": "CA", "berkeley": "CA", "des moines": "IA", "knoxville": "TN", "chattanooga": "TN", "baton rouge": "LA",
    "brooklyn": "NY", "new york": "NY", "washington": "DC"}
_NOISE = re.compile(r"\b(remote|hybrid|on[- ]?site|in[- ]office|office|hq|headquarters|metro(?:politan)?|greater|area|downtown|"
                    r"region|campus|united states(?: of america)?|usa|u\.s\.a?\.?|us)\b", re.I)

_DATA = None


def norm(name):
    s = str(name or "").lower().replace("&", " and ")
    s = re.sub(r"\bst\.?\s+", "saint ", s)
    s = re.sub(r"\bste\.?\s+", "sainte ", s)
    s = re.sub(r"\bft\.?\s+", "fort ", s)
    s = re.sub(r"\bmt\.?\s+", "mount ", s)
    s = re.sub(r"\bmc\s+", "mc", s)                    # the post office writes "Mc Lean"; job boards write "McLean"
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def data():
    """-> (zips {zip: (lat, lon, st)}, towns {(norm name, st): (lat, lon, name)})"""
    global _DATA
    if _DATA is None:
        zips, acc = {}, {}
        for line in ZIPS_FILE.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            z, place, lat, lon, st = line.split("\t")
            la, lo = float(lat), float(lon)
            zips[z] = (la, lo, st)
            k = (norm(place), st)
            a = acc.setdefault(k, [0.0, 0.0, 0, place])
            a[0] += la; a[1] += lo; a[2] += 1
        towns = {k: (a[0] / a[2], a[1] / a[2], a[3]) for k, a in acc.items()}
        _DATA = (zips, towns)
    return _DATA


def _state_code(tok):
    t = str(tok or "").strip().strip(".")
    if re.fullmatch(r"[A-Z]{2}", t) and t in STATE_NAMES:
        return t
    n = norm(t)
    return "DC" if n in ("d c", "dc") else NAME_TO_CODE.get(n)


def _town(city, st):
    zips, towns = data()
    c0 = norm(city)
    c = c0 if c0 in ALIASES else norm(_NOISE.sub(" ", city))      # "Bay Area" is a name of its own before "area" is dropped
    if not c:
        return None
    if c in ALIASES and (st is None or ALIASES[c][1] == st):
        c, st = ALIASES[c]
    if st is None:
        st = CITY_ONLY.get(c)
        if st is None:
            return None
    hit = towns.get((c, st))
    if hit is None and c.startswith("north "):          # "North Little Rock" is its own town, but "north austin" is a part of Austin
        hit = towns.get((c[6:], st))
    return (hit[0], hit[1]) if hit else None


def geocode(text):
    """One location as a job board writes it -> (lat, lon) or None. Never guesses past a town name."""
    t = str(text or "").strip()
    if not t:
        return None
    zips, _ = data()
    m = re.search(r"\b(\d{5})(?:-\d{4})?\b", t)
    if m and m.group(1) in zips:
        la, lo, _st = zips[m.group(1)]
        return (la, lo)
    t = re.sub(r"\([^)]*\)", " ", t)
    m = re.match(r"^\s*US[- ]([A-Z]{2})[- ](.+?)(?:-\d+)?$", t)     # "US-CA-San Francisco", "US-CA-Campbell-254"
    if m and m.group(1) in STATE_NAMES:
        return _town(m.group(2), m.group(1))
    parts = [p.strip() for p in re.split(r"\s*,\s*|\s+-\s+|\s*\|\s*", t) if p.strip()]
    for p in parts:                                                   # "New York" / "New York, US": the city, not the state
        if CITY_ONLY.get(norm(p)) and CITY_ONLY[norm(p)] == _state_code(p) and not any(_state_code(q) for q in parts if q is not p):
            return _town(p, CITY_ONLY[norm(p)])
    for i, p in enumerate(parts):
        st = _state_code(p)
        if st and i > 0:
            got = _town(parts[i - 1], st)
            if got:
                return got
        if st and i + 1 < len(parts):                               # "TX - Dallas"
            got = _town(parts[i + 1], st)
            if got:
                return got
    m = re.match(r"^(.+?)\s+([A-Z]{2})$", t.strip())                  # "Dallas TX"
    if m and m.group(2) in STATE_NAMES:
        return _town(m.group(1), m.group(2))
    if any(_state_code(p) for p in parts):                            # a state but no town we know: no point (the phone uses the state)
        return None
    for p in parts:                                                   # no state at all: "Seattle", "Hybrid - San Francisco", "USA - Austin"
        got = _town(p, None)
        if got:
            return got
    return None


def geo_points(texts, pts=None, n=6):
    """A job's places -> up to n unique [lat, lon] points (2 decimals ~ 1 km)."""
    out, seen = [], set()
    for la, lo in (pts or []):
        try:
            la, lo = float(la), float(lo)
        except (TypeError, ValueError):
            continue
        if 18 <= la <= 72 and -180 <= lo <= -64:                      # the 50 states + DC (+ the territories' edge), not 0,0
            k = (round(la, 2), round(lo, 2))
            if k not in seen:
                seen.add(k); out.append([k[0], k[1]])
    for t in texts or []:
        if len(out) >= n:
            break
        g = geocode(t)
        if g:
            k = (round(g[0], 2), round(g[1], 2))
            if k not in seen:
                seen.add(k); out.append([k[0], k[1]])
    return out[:n]


def write_phone_files(folder, made):
    """jobs/places/index.json (ZIP prefix -> state, the state names) + XX.json per state: {"c": [[town, lat, lon]], "z": {zip: [lat, lon]}}."""
    zips, towns = data()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    z3 = {}
    for z, (_la, _lo, st) in zips.items():
        z3.setdefault(z[:3], {}).setdefault(st, 0)
        z3[z[:3]][st] += 1
    index = {"made": made, "credit": CREDIT, "z3": {k: max(v, key=v.get) for k, v in sorted(z3.items())}, "states": STATE_NAMES}
    files = [("index.json", index)]
    for st in STATE_NAMES:
        c = sorted(([t[2], round(t[0], 2), round(t[1], 2)] for (n, s), t in towns.items() if s == st), key=lambda r: r[0])
        zz = {z: [round(v[0], 2), round(v[1], 2)] for z, v in sorted(zips.items()) if v[2] == st}
        files.append((f"{st}.json", {"made": made, "st": st, "c": c, "z": zz}))
    total = 0
    for name, obj in files:
        p = folder / name
        p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
        total += p.stat().st_size
    return len(files), total
