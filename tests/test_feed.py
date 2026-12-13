# test_feed.py
# Save to: C:\MarvelApps\jobhub\tests\test_feed.py
# The feed robot's checks, with made-up postings. No network, no key, no browser. Writes only in a temporary folder.
# Run:  python tests/test_feed.py

import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp(prefix="jobhub_test_"))
shutil.copytree(ROOT / "tools", TMP / "tools", ignore=shutil.ignore_patterns("__pycache__"))
sys.path.insert(0, str(TMP / "tools"))
sys.dont_write_bytecode = True
for k in ("USAJOBS_KEY", "USAJOBS_EMAIL", "JOBHUB_CACHE_DIR"):
    os.environ.pop(k, None)

import benefits                 # noqa: E402
import build_jobs as B          # noqa: E402
import gov_jobs                 # noqa: E402

BAD = []
B.time.sleep = lambda s: None   # no waiting between made-up pages


def check(what, ok, got=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok else f"   got: {str(got)[:300]}"))
    if not ok:
        BAD.append(what)


def ben(html):
    lines = B.html_lines(html)
    return benefits.read(lines, B.heading_flags(lines))


def day(n):
    return (B.NOW - timedelta(days=n)).strftime("%Y-%m-%d")


# ------------------------------------------------------------------------------------------------------ benefits
print("what a posting says about benefits")
for text, want in [
    ("<h3>Benefits</h3><ul><li>15 days of paid time off</li></ul>", "v15"),
    ("<p>You may also accrue 3 weeks of paid vacation and will be eligible for 10 paid holidays.</p>", "v15"),
    ("<p>We offer 120 hours of PTO per year.</p>", "v15"),
    ("<ul><li>20 PTO days, 5 recharge days</li></ul>", "v20"),
    ("<ul><li>PTO - 4 weeks (increases at year two!)</li></ul>", "v20"),
    ("<p>17 paid vacation days plus 11 federal holidays</p>", "v17"),
    ("<ul><li>Unlimited PTO (with a 2-week annual minimum)</li></ul>", "vu"),
    ("<ul><li>Flexible (unlimited) paid time off</li></ul>", "vu"),
    ("<h3>What We Offer</h3><ul><li>Paid time off</li><li>Medical, dental, and vision insurance</li><li>401(k) with a match</li><li>Paid parental leave</li></ul>", "vmhkp"),
    ("<h3>Benefits</h3><ul><li>12 weeks paid leave for birthing parents</li><li>Paid vacation</li></ul>", "vm"),
    ("<h3>Benefits</h3><ul><li>10 paid holidays and paid vacation</li></ul>", "vm"),
    ("<p>We offer paid time off after 90 days of employment.</p>", "vm"),
    ("<p>PTO accrues at 10 hours per pay period.</p><h3>Benefits</h3><ul><li>Dental insurance</li></ul>", "h"),
    ("<h3>Benefits</h3><ul><li>PTO accrues at 10 hours per pay period</li></ul>", "vm"),
    ("<h3>Requirements</h3><ul><li>3 years of experience selling health insurance to brokers</li><li>Knowledge of 401(k) plans</li></ul>", ""),
    ("<p>You will manage employee PTO requests and process health insurance claims for members.</p>", ""),
    ("<p>We are an equal opportunity employer. Leave a note with your application.</p>", ""),
    ("<p>Family and Medical Leave Act (FMLA) notice for applicants.</p>", ""),
    # found by the review 12/13: numbers, "unlimited" and "not" that belong to something else
    ("<p>Paid Time Off: 37-50 days of annual paid time offer per year (13-26 days of annual leave, 13 days of sick leave, 11 paid Federal holidays per year).</p>", "v13"),
    ("<p>We also offer three weeks paid vacation, along with 12 paid holidays, unlimited sick time and paid parental leave.</p>", "v15p"),
    ("<h3>Benefits</h3><ul><li>Unlimited snacks, paid time off</li></ul>", "vm"),
    ("<h3>Perks</h3><ul><li>PTO, unlimited access to online courses</li></ul>", "vm"),
    ("<ul><li>Uncapped commission, paid vacation</li></ul>", "vm"),
    ("<ul><li>Discretionary Time Off Policy (Unlimited!)</li></ul>", "vu"),
    ("<h3>Benefits</h3><ul><li>Paid vacation or flexible/unlimited vacation depending on role and country</li></ul>", "vm"),
    ("<h3>Benefits</h3><ul><li>Hourly employees accrue up to 120 hours paid time off, and salaried employees up to 160 hours paid time off.</li></ul>", "v15"),
    ("<h3>Benefits</h3><ul><li>Salaried team members have discretionary paid time off, hourly team members have 15 days paid time off</li></ul>", "vm"),
    ("<h3>Benefits</h3><ul><li>42 days of paid time off, including:</li><li>15 PTO days</li></ul>", "v15"),
    ("<h3>Benefits</h3><ul><li>2 weeks paid time off built into the end of each year</li></ul>", "vm"),
    ("<h3>Benefits</h3><ul><li>PTO, 4 weeks of work from anywhere</li></ul>", "vm"),
    ("<h3>Benefits</h3><ul><li>Paid vacation, 8 weeks fully-paid bonding leave</li></ul>", "vmp"),
    ("<h3>Benefits</h3><ul><li>Full-time, 40 hours, paid vacation</li></ul>", "vm"),
    ("<h3>Benefits</h3><ul><li>Roll over up to 40 hours of PTO</li></ul>", "vm"),
    ("<h3>Benefits</h3><ul><li>2.5 weeks of PTO</li></ul>", "v12"),
    ("<h3>Benefits</h3><ul><li>10 days of PTO your first year, 25 days of PTO after 10 years</li></ul>", "v10"),
    ("<h3>Benefits</h3><ul><li>Volunteer time off</li><li>Dental insurance</li></ul>", "h"),
    ("<p>We do not offer health insurance at this time.</p>", ""),
    ("<p>Contract role: no PTO, no 401k, no health insurance.</p>", ""),
    ("<p>Paid weekly, with no paid time off.</p>", ""),
    ("<p>PTO: none. Health insurance: no</p>", ""),
    ("<h3>Benefits</h3><ul><li>Health insurance: no waiting period</li><li>401(k): no vesting period</li><li>15 days of PTO</li></ul>", "v15hk"),
    ("<p>15 days of PTO, no PTO cap, health insurance with no premiums.</p>", "v15h"),
    ("<h3>Benefits</h3><p>This position is not eligible for benefits.</p><ul><li>Our full-time staff get 401(k) matching and dental insurance</li></ul>", ""),
    ("<h3>Benefits</h3><p>This salary range does not include bonus, equity and benefits.</p><ul><li>15 days of PTO</li></ul>", "v15"),
    ("<p>Our great office is at 401 Bay Street. We provide software to healthcare and life sciences companies.</p>", ""),
    ("<p>We offer vacation rental homes in 50 states.</p>", ""),
    ("", ""),
]:
    code, words = ben(text)
    check(f"{want or 'nothing said':<8} <- {B._TAG.sub(' ', text)[:80].strip()}", code == want, (code, words))
code, words = ben("<h3>Benefits</h3><ul><li>15 days of paid time off</li><li>Medical and dental insurance</li><li>401k</li><li>Parental leave</li></ul>")
check("the posting's own words are kept, vacation first, at most 3", words[0] == "15 days of paid time off" and len(words) == 3, words)
long = "We care about you. " + "Our comprehensive package includes many things that matter to our team members and their families, " * 4 + "such as 15 days of PTO and dental insurance"
code, words = ben(f"<h3>Benefits</h3><p>{long}</p>")
check("a very long sentence is cut around the benefit, not at its start", code == "v15h" and "15 days of PTO" in words[0] and len(words[0]) <= benefits.WORD_CHARS + 2, words)
lines = B.html_lines("<h3>Benefits Include: (Please note, Interns are not eligible for benefits)</h3><ul><li>Unlimited PTO</li><li>Medical and dental insurance</li></ul>")
flags = B.heading_flags(lines)
check("'interns are not eligible': nothing for the intern, everything for the others", benefits.read(lines, flags, "Summer Accounting Intern") == ("", []) and benefits.read(lines, flags, "Accountant")[0] == "vuh", benefits.read(lines, flags, "Accountant"))
code, words = ben("<p>Many people are employed by a company that doesn't offer a retirement plan. We sell a 401(k) with a match.</p><h3>Benefits</h3><ul><li>401(k) match</li></ul>")
check("the words kept come from its own benefits list, not from what the company sells", code == "k" and words == ["401(k) match"], (code, words))
ln = B.html_lines("<h3>Benefits</h3><ul><li>15 days of PTO</li></ul><h3>Requirements</h3><ul><li>Forklift license</li></ul>")
check("skills are still read without the benefits lines", all("PTO" not in t for _, t in B.kw_lines(ln)))

# ------------------------------------------------------------------------------------------------------ USAJOBS
print("federal jobs")


def ann(i, title="Nurse", places=(("Little Rock, Arkansas", "Arkansas", 34.75, -92.29),), posted=3, closes=20, **det):
    d = {"JobSummary": "Care for <b>veterans</b> at the hospital &amp; clinic every day.", "MajorDuties": ["Plan the care of each patient.", "Keep the records."],
         "KeyRequirements": ["U.S. citizen", "Drug test"], "Benefits": "", "BenefitsUrl": "https://help.usajobs.gov/working-in-government/benefits"}
    d.update(det)
    return {"MatchedObjectId": str(i), "MatchedObjectDescriptor": {
        "PositionID": f"X-{i}", "PositionTitle": title, "PositionURI": f"https://www.usajobs.gov:443/GetJob/ViewDetails/{i}",
        "PositionLocationDisplay": places[0][0] if len(places) == 1 else "Multiple Locations",
        "PositionLocation": [{"LocationName": n, "CountryCode": "United States", "CountrySubDivisionCode": s, "Latitude": la, "Longitude": lo} for n, s, la, lo in places],
        "OrganizationName": "Veterans Health Administration", "DepartmentName": "Department of Veterans Affairs",
        "JobCategory": [{"Name": "Nurse", "Code": "0610"}], "PositionSchedule": [{"Name": "Full-time", "Code": "1"}],
        "QualificationSummary": "One year of nursing.", "PositionRemuneration": [{"MinimumRange": "60000", "MaximumRange": "90000", "RateIntervalCode": "PA"}],
        "PublicationStartDate": f"{day(posted)}T00:00:00Z", "ApplicationCloseDate": f"{day(-closes)}T23:59:59Z", "UserArea": {"Details": d}}}


AR, TN, MO = ("Little Rock, Arkansas", "Arkansas", 34.75, -92.29), ("Memphis, Tennessee", "Tennessee", 35.15, -90.05), ("Saint Louis, Missouri", "Missouri", 38.63, -90.2)
ITEMS = [
    ann(1, Benefits="You get 13 days of annual leave a year, health insurance and a Thrift Savings Plan."),
    ann(2, "Park Ranger", (AR, TN), posted=1),
    ann(3, "IT Specialist", (("Anywhere in the U.S. (remote job)", "", None, None),), RemoteIndicator=True),
    ann(4, "Old But Open", (MO,), posted=200, closes=100),
    ann(5, "Closed Yesterday", (AR,), closes=-1),
    ann(6, "Teacher", (("Ramstein, Germany", "", 49.4, 7.6),)),
    ann(7, "Clerk", (AR,), MajorDuties="One string, as in the docs.", BenefitsUrl="javascript:alert(1)"),
]
ITEMS[5]["MatchedObjectDescriptor"]["PositionLocation"][0]["CountryCode"] = "Germany"
for n, (where, land) in enumerate((("Tbilisi, Georgia", "Georgia"), ("San Jose, Costa Rica", "Costa Rica"), ("Barrigada, Guam", "United States"))):
    ITEMS.append(ann(20 + n, "Abroad", ((where, "", 40.0, 40.0),)))
    ITEMS[-1]["MatchedObjectDescriptor"]["PositionLocation"][0]["CountryCode"] = land
bad_link = ann(8, "Wrong Link", (AR,))
bad_link["MatchedObjectDescriptor"]["PositionURI"] = "https://example.com/job"
ITEMS.append(bad_link)
ITEMS.append({"MatchedObjectId": "9", "MatchedObjectDescriptor": {"PublicationStartDate": f"{day(1)}T00:00:00Z", "PositionRemuneration": "odd"}})
ASKED, FAIL = [], {"on": False}


def fake_get(url, headers=None, tries=3, timeout=0):
    ASKED.append((url, headers))
    if FAIL["on"]:
        return 503, None
    page = int(url.rsplit("Page=", 1)[1])
    part = ITEMS[:5] if page == 1 else ITEMS[5:]
    return 200, {"SearchResult": {"SearchResultItems": part, "UserArea": {"NumberOfPages": "2"}}}


logs = []
B.log = lambda *a: logs.append(" ".join(map(str, a)))
check("no key: nothing is asked of USAJOBS and nothing breaks", B.fetch_usajobs() == ([], "skipped (no key)") and not ASKED)
os.environ["USAJOBS_KEY"], os.environ["USAJOBS_EMAIL"] = "made-up-key", "someone@example.com"
real_get, B.get_json = B.get_json, fake_get
jobs, err = B.fetch_usajobs()
by = {j["id"]: j for j in jobs}
check("both pages are read, 500 a page, newest first", len(ASKED) == 2 and "ResultsPerPage=500" in ASKED[0][0] and "SortField=opendate" in ASKED[0][0], ASKED)
check("the key goes only in the header, never in the address or the log", "made-up-key" not in ASKED[0][0] + " ".join(logs) and ASKED[0][1]["Authorization-Key"] == "made-up-key")
check("closed, outside the US (Tbilisi is not in the state of Georgia), a wrong link and an odd one are left out; an old one still open stays", sorted(by) == ["us:1", "us:2", "us:3", "us:4", "us:7"], sorted(by))
check("pay, company, the official link", (by["us:1"]["min"], by["us:1"]["max"], by["us:1"]["company"], by["us:1"]["url"]) == (60000, 90000, "Veterans Health Administration", "https://www.usajobs.gov/GetJob/ViewDetails/1"), by["us:1"])
check("tags in the text are gone", "<b>" not in str(by["us:1"]["lines"]) and "hospital & clinic" in str(by["us:1"]["lines"]), by["us:1"]["lines"])
check("duties sent as one string are one line, not letters", any(t == "One string, as in the docs." for _, t in by["us:7"]["lines"]), by["us:7"]["lines"])
check("only a .gov benefits page is linked", by["us:1"]["burl"].startswith("https://help.usajobs.gov/") and by["us:7"]["burl"] == "", (by["us:1"]["burl"], by["us:7"]["burl"]))

# ------------------------------------------------------------------------------------------------------ a whole build, made-up boards
print("a whole build")
OUT = TMP / "jobs"


def board(emp):
    n = {"aaa": 6, "bbb": 4}.get(emp["token"], 0)
    js = []
    for i in range(n):
        b = "<h3>Requirements</h3><ul><li>Forklift license</li></ul>" + ("<h3>Benefits</h3><ul><li>15 days of PTO</li><li>Dental insurance</li></ul>" if i % 2 == 0 else "")
        js.append(B.make_job(id=f"gh:{emp['token']}:{i}", title=f"Picker {i}", company=emp["name"], loc="Little Rock, AR", state="AR", places=["Little Rock, AR"],
                             posted=day(i), url=f"https://example.com/{emp['token']}/{i}", src="Greenhouse", lines=B.html_lines(b), tier=0, fresh=B.NOW - timedelta(days=i)))
    return js, None


B.FETCHERS["greenhouse"] = board
B.load_employers = lambda: [{"ats": "greenhouse", "token": "aaa", "name": "Acme"}, {"ats": "greenhouse", "token": "bbb", "name": "Best"}]
B.fetch_jobicy = lambda: ([], None)


def build():
    logs.clear()
    sys.argv = ["build_jobs.py"]
    return B.main()


def load(name):
    return json.loads((TMP / name).read_text(encoding="utf-8"))


def rows(d):
    return [dict(zip(d["fields"], r)) for r in d["m"]]


for k in ("USAJOBS_KEY", "USAJOBS_EMAIL"):
    os.environ.pop(k)
check("a build with no key works", build() == 0, logs)
main, gov = load("jobs.json"), load("jobs/gov/index.json")
R = {r["id"]: r for r in rows(main)}
check("10 jobs; the first 17 columns are the ones the old app knows, in their old places, then ben", len(R) == 10 and main["fields"][:17] == ["id", "title", "company", "loc", "state", "remote", "min", "max", "period", "posted", "url", "src", "kw", "shard", "ind", "type", "geo"] and main["fields"][17:] == ["ben"], main["fields"])
check("benefits in the row, the words in the detail file", R["gh:aaa:0"]["ben"] == "v15h" and R["gh:aaa:1"]["ben"] == "" and
      load(f"jobs/detail_{R['gh:aaa:0']['shard']:02d}.json")["d"]["gh:aaa:0"]["ben"] == ["15 days of PTO", "Dental insurance"], R["gh:aaa:0"])
check("no key: 0 government jobs, no state files, and the credit line doesn't name USAJOBS", gov["n"] == 0 and main["gov"] == 0 and "USAJOBS" not in main["credit"] and [p.name for p in (OUT / "gov").iterdir()] == ["index.json"], gov)
new = rows(load("jobs/new.json"))
check("the very first feed: new = posted today or yesterday only", sorted(r["id"] for r in new) == ["gh:aaa:0", "gh:aaa:1", "gh:bbb:0", "gh:bbb:1"], new)
check("files.json lists every file there is", sorted(load("jobs/files.json")["files"]) == sorted(["jobs.json"] + ["jobs/" + p.relative_to(OUT).as_posix() for p in OUT.rglob("*.json") if p.name != "files.json"]))

os.environ["USAJOBS_KEY"], os.environ["USAJOBS_EMAIL"] = "made-up-key", "someone@example.com"
check("a build with a key works", build() == 0, logs)
main2, gov = load("jobs.json"), load("jobs/gov/index.json")
check("government jobs never change the main list", [r[0] for r in main2["m"]] == [r[0] for r in main["m"]] and main2["gov"] == 5 and "USAJOBS" in main2["credit"], main2["credit"])
check("one file per state, and one for remote", sorted(gov["st"]) == ["AR", "MO", "TN"] and gov["us"] == 1 and gov["st"]["AR"][0] == 3, gov)
ar = {r["id"]: r for r in rows(load("jobs/gov/AR.json"))}
tn = {r["id"]: r for r in rows(load("jobs/gov/TN.json"))}
check("a job in two states is in both files, each with its own place and map point", ar["us:2"]["state"] == "AR" and ar["us:2"]["geo"] == [[34.75, -92.29]] and tn["us:2"]["loc"] == "Memphis, Tennessee" and tn["us:2"]["geo"] == [[35.15, -90.05]], (ar["us:2"], tn["us:2"]))
check("the index has each state's box for the phone", gov["st"]["TN"][1:] == [35.15, -90.05, 35.15, -90.05], gov["st"])
check("benefits, the closing date and the source are in the row", ar["us:1"]["ben"] == "v13hk" and ar["us:1"]["close"] == day(-20) and ar["us:1"]["src"] == "USAJOBS", ar["us:1"])
det = load(f"jobs/gov/detail_{ar['us:1']['shard']:02d}.json")["d"]["us:1"]
check("its text, requirements and benefits page are in jobs/gov/detail_NN.json", det["req"] == ["U.S. citizen", "Drug test"] and det["burl"].endswith("/benefits") and "13 days of annual leave" in det["ben"][0], det)
check("says what it is", "USAJOBS.gov" in gov["credit"] and "not run, sponsored or approved" in gov["credit"] and gov["made"][:10] == B.NOW.strftime("%Y-%m-%d"))
check("first federal feed: only what was posted since yesterday is new", ar["us:2"]["day"] == B.NOW.strftime("%Y-%m-%d") and ar["us:1"]["day"] == "", ar)
check("the key is in no file", not any("made-up-key" in p.read_text(encoding="utf-8") or "someone@example.com" in p.read_text(encoding="utf-8") for p in TMP.rglob("*.json")))

ITEMS.insert(0, ann(10, "New Nurse", (AR,), posted=5))
ORIG = board
B.FETCHERS["greenhouse"] = lambda e: ((lambda js: (js + [B.make_job(**{**js[0], "id": "gh:aaa:new", "title": "Packer", "posted": day(4), "fresh": B.NOW - timedelta(days=4)}),
                                                         B.make_job(**{**js[0], "id": "gh:aaa:back", "title": "Old Packer", "posted": day(30), "fresh": B.NOW - timedelta(days=30)})], None) if e["token"] == "aaa" else (js, None))(ORIG(e)[0]))
check("the next build works", build() == 0, logs)
new = {r["id"]: r["day"] for r in rows(load("jobs/new.json"))}
check("new = not in the last feed and posted this week; what came back from a month ago is not new", "gh:aaa:new" in new and "gh:aaa:back" not in new and "gh:aaa:0" in new, new)
ar = {r["id"]: r for r in rows(load("jobs/gov/AR.json"))}
check("the same for federal jobs", ar["us:10"]["day"] == B.NOW.strftime("%Y-%m-%d") and ar["us:1"]["day"] == "", {k: v["day"] for k, v in ar.items()})
d = load("jobs/new.json")
k = d["fields"].index("day")
for r in d["m"]:
    r[k] = day(1) if r[0] == "gh:aaa:0" else day(2)
(OUT / "new.json").write_text(json.dumps(d), encoding="utf-8")
build()
new = {r["id"]: r["day"] for r in rows(load("jobs/new.json"))}
check("a job stays new for two days, then drops off", new == {"gh:aaa:0": day(1)}, new)

# One bad day at a source: its jobs leave the list and come back the next day.
build()
was = {r["id"]: r["day"] for r in rows(load("jobs/new.json"))}
good = B.FETCHERS["greenhouse"]
B.FETCHERS["greenhouse"] = lambda e: (None, "HTTP 503") if e["token"] == "bbb" else good(e)
check("a board down for a day: its jobs are gone from the list, and remembered", build() == 0 and not any(r[0].startswith("gh:bbb") for r in load("jobs.json")["m"]) and "gh:bbb:0" in load("jobs/gone.json")["d"], load("jobs/gone.json"))
B.FETCHERS["greenhouse"] = good
build()
new = {r["id"]: r["day"] for r in rows(load("jobs/new.json"))}
check("...and the day after, they are back without being called new", "gh:bbb:0" in [r["id"] for r in rows(load("jobs.json"))] and not any(i.startswith("gh:bbb") for i in new) and not any(i.startswith("gh:bbb") for i in load("jobs/gone.json")["d"]), (was, new))
(OUT / "gone.json").write_text(json.dumps({"d": {"gh:x:old": day(9), "gh:x:late": day(2)}}), encoding="utf-8")
build()
check("a job gone for more than a week is forgotten", list(load("jobs/gone.json")["d"]) == ["gh:x:late"], load("jobs/gone.json"))
check("no alert key = alert.json says so", load("jobs/alert.json") == {"key": ""})
os.environ["ALERT_KEY_PUBLIC"] = "B" + "a" * 86
build()
check("the alert's public key goes out; anything that isn't one doesn't", load("jobs/alert.json") == {"key": "B" + "a" * 86})
os.environ["ALERT_KEY_PUBLIC"] = "oops this is a sentence"
build()
check("...checked", load("jobs/alert.json") == {"key": ""})
os.environ.pop("ALERT_KEY_PUBLIC")

real = B.get_json
B.get_json = lambda url, **k: (503, None) if url.endswith("Page=2") else real(url, **k)
n0 = load("jobs/gov/index.json")["n"]
check("USAJOBS stops halfway: yesterday's whole list stays, not half of today's", build() == 0 and load("jobs/gov/index.json")["n"] == n0 and any("USAJOBS is down" in x for x in logs), logs)
B.get_json = real
real_gov, calls = B.build_gov, []


def odd_gov(jobs, state, *a, **k):
    calls.append(state)
    if state != "no key":
        raise ValueError("something odd")
    return real_gov(jobs, state, *a, **k)


keep_gov = TMP / "keep_gov"
shutil.copytree(OUT / "gov", keep_gov)
B.build_gov = odd_gov
check("a surprise in the federal jobs never costs the company jobs", build() == 0 and len(load("jobs.json")["m"]) >= 10 and load("jobs.json")["gov"] == 0 and calls == ["ok", "no key"], logs)
B.build_gov = real_gov
shutil.rmtree(OUT / "gov")
shutil.copytree(keep_gov, OUT / "gov")

before = (OUT / "gov" / "AR.json").read_text(encoding="utf-8")
FAIL["on"] = True
check("USAJOBS down: the build still works and yesterday's federal files stay", build() == 0 and (OUT / "gov" / "AR.json").read_text(encoding="utf-8") == before and load("jobs.json")["gov"] == 6, logs)
ix = load("jobs/gov/index.json")
ix["made"] = day(9) + "T10:00:00Z"
(OUT / "gov" / "index.json").write_text(json.dumps(ix), encoding="utf-8")
check("down for more than a week: they go, rather than show closed jobs", build() == 0 and load("jobs/gov/index.json")["n"] == 0 and load("jobs.json")["gov"] == 0, load("jobs/gov/index.json"))
FAIL["on"] = False
build()
keep, ITEMS[:] = list(ITEMS), ITEMS[:1]
fake2 = B.get_json
B.get_json = lambda *a, **k: (200, {"SearchResult": {"SearchResultItems": ITEMS[:1], "UserArea": {"NumberOfPages": "1"}}})
check("under half of yesterday's federal jobs came: yesterday's stay", build() == 0 and load("jobs/gov/index.json")["n"] == 6, load("jobs/gov/index.json"))
ITEMS[:] = keep
B.get_json = fake2

print("room")
small = B.MAX_BYTES
B.FETCHERS["greenhouse"] = ORIG
B.MAX_BYTES = 600 + sum(len(B.dumps(r[:17]).encode()) + 2 for r in main["m"][:7]) + 5
(TMP / "jobs.json").unlink()
build()
got = [r["id"] for r in rows(load("jobs.json"))]
check("a full list keeps the same jobs it would keep without the benefits column", len(got) == 7, got)
B.MAX_BYTES = small
gov_jobs.STATE_BYTES = 1200
build()
check("a full state file leaves out its oldest jobs and says so", 0 < load("jobs/gov/index.json")["st"]["AR"][0] < 4 and any("left out of full state files" in x for x in logs), load("jobs/gov/index.json")["st"])
gov_jobs.STATE_BYTES = 700_000
build()

# ------------------------------------------------------------------------------------------------------ the copy of the live feed
print("the fallback when a build fails")
live = TMP / "live"
shutil.copytree(OUT, live / "jobs")
shutil.copy(TMP / "jobs.json", live / "jobs.json")


FLAKY = {}                       # {path: how many more times it fails}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if FLAKY.get(self.path, 0) > 0:
            FLAKY[self.path] -= 1
            self.send_error(503)
        else:
            super().do_GET()

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(live), **k)

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
threading.Thread(target=srv.serve_forever, daemon=True).start()


def copy(what, wipe=True):
    if wipe:
        shutil.rmtree(OUT, ignore_errors=True)
        (TMP / "jobs.json").unlink(missing_ok=True)
    env = {**os.environ, "JOBHUB_LIVE": f"http://127.0.0.1:{srv.server_address[1]}", "JOBHUB_WAIT": "0"}
    return subprocess.run([sys.executable, str(TMP / "tools" / "live_feed.py"), what], env=env, capture_output=True, text=True)


def have(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.json") if p.is_relative_to(folder / "jobs") or p == folder / "jobs.json")


r = copy("all")
check("every file of the live feed comes back, also the town lists and the federal files", r.returncode == 0 and have(TMP) == have(live), (r.stdout, r.stderr, len(have(TMP)), len(have(live))))
r = copy("before")
check("before a build: only the list, what was new, what left, and the federal files", r.returncode == 0 and (OUT / "new.json").exists() and (OUT / "gone.json").exists() and (OUT / "gov" / "AR.json").exists() and not (OUT / "detail_00.json").exists(), r.stdout)
FLAKY.update({"/jobs/files.json": 2, "/jobs.json": 3, "/jobs/detail_07.json": 1, "/jobs/gov/AR.json": 2})
r = copy("all")
check("a file that fails a few times is tried again", r.returncode == 0 and have(TMP) == have(live), (r.stdout, r.stderr))
for name in ("/jobs/detail_07.json", "/jobs/files.json"):
    FLAKY[name] = 99
    r = copy("all")
    check(f"{name} won't come: an error, so the site that is up stays instead of one with a hole", r.returncode == 1, r.stdout)
    FLAKY.clear()
FLAKY["/jobs.json"] = 99
check("before a build, the old list won't come: stop, rather than lose the half-size guard and call everything new", copy("before").returncode == 1)
FLAKY.clear()
(live / "jobs" / "files.json").unlink()
shutil.rmtree(live / "jobs" / "gov")
(live / "jobs" / "new.json").unlink()
r = copy("all")
check("a live site from before files.json: the list, the details, the words and the towns come back", r.returncode == 0 and (OUT / "detail_63.json").exists() and (OUT / "places" / "AR.json").exists() and (OUT / "vocab.json").exists(), (r.stdout, r.stderr))
(live / "jobs" / "files.json").write_text(json.dumps({"files": ["jobs.json", "../../evil.json", "tools/employers.json", "jobs/../tools/x.json"]}), encoding="utf-8")
r = copy("all")
check("a file list can't name anything outside the feed", r.returncode == 0 and have(TMP) == ["jobs.json", "jobs/files.json"], have(TMP))
(live / "jobs.json").unlink()
check("no live feed at all: before = fine (a first run), all = an error", copy("before").returncode == 0 and copy("all").returncode == 1)
srv.shutdown()

shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{'ALL GOOD' if not BAD else str(len(BAD)) + ' FAILED: ' + '; '.join(BAD)}")
sys.exit(1 if BAD else 0)
