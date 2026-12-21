# test_alert.py
# Save to: C:\MarvelApps\jobhub\tests\test_alert.py
# The morning alert's sender (tools/send_alert.py), with made-up phones and a made-up key pair. No network, nothing is sent.
# Needs the "cryptography" package.  Run:  python tests/test_alert.py

import base64
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.dont_write_bytecode = True
for k in ("ALERT_KEY_PRIVATE", "FIREBASE_SA", "ALERT_SCHEDULE", "ALERT_DRY", "ALERT_HOUR"):
    os.environ.pop(k, None)

import send_alert as A                                                           # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization                 # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec, rsa, utils             # noqa: E402



def no_network(*a, **k):
    raise SystemExit("this test tried to use the real network")


A.urllib.request.urlopen = no_network
BAD, LOGS = [], []
A.log = lambda *a: LOGS.append(" ".join(map(str, a)))


def check(what, ok, got=""):
    print(("  ok    " if ok else "  FAIL  ") + what + ("" if ok else f"   got: {str(got)[:300]}"))
    if not ok:
        BAD.append(what)


print("the key and the signed note")
pair = ec.generate_private_key(ec.SECP256R1())
text = A.b64(pair.private_numbers().private_value.to_bytes(32, "big"))
key = A.vapid_private(text)
pub = A.public_b64(key)
check("the public half is the 87 letters the phone expects", len(pub) == 87 and A.unb64(pub)[0] == 4 and len(A.unb64(pub)) == 65, pub)
EP = "https://fcm.googleapis.com/fcm/send/abc:DEF-123"
h = A.vapid_header(key, EP, now=1_800_000_000)
token = h.split("t=")[1].split(",")[0]
head, claim, sig = token.split(".")
d = json.loads(A.unb64(claim))
check("made out to the phone maker's service only, good for 12 hours, signed by our site (no email in it)",
      d == {"aud": "https://fcm.googleapis.com", "exp": 1_800_043_200, "sub": A.SITE} and "@" not in json.dumps(d), d)
raw = A.unb64(sig)
try:
    key.public_key().verify(utils.encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")), f"{head}.{claim}".encode(), ec.ECDSA(hashes.SHA256()))
    ok = len(raw) == 64 and json.loads(A.unb64(head)) == {"typ": "JWT", "alg": "ES256"}
except Exception as e:                                                           # noqa: BLE001
    ok = repr(e)
check("the signature holds, and the header carries the public half", ok is True and h.endswith("k=" + pub), ok)

print("sending")
SENT = []


def post(method, url, body=None, headers=None, timeout=0):
    SENT.append((method, url, body, headers))
    return ({"gone": 410, "lost": 404, "busy": 503}.get(url.rsplit("/", 1)[1], 201)), ""


phones = [("n/1", EP), ("n/2", "https://updates.push.services.mozilla.com/wpush/v2/gone"), ("n/3", "https://web.push.apple.com/lost"),
          ("n/4", "https://wns2-by3p.notify.windows.com/busy"), ("n/5", "https://evil.example.com/x"), ("n/6", "http://fcm.googleapis.com/x"),
          ("n/7", "https://fcm.googleapis.com.evil.com/x"), ("n/8", "https://fcm.googleapis.com/a b"), ("n/9", "")]
n = A.send(phones, key, post=post)
check("sent, gone and busy are told apart; anything that isn't a phone maker's address is never called",
      n == {"sent": 1, "gone": ["n/2", "n/3"], "bad": ["n/5", "n/6", "n/7", "n/8", "n/9"], "failed": 1} and len(SENT) == 4, (n, len(SENT)))
check("the message is EMPTY: no body, nothing about anyone in the headers", all(b == b"" and sorted(hd) == ["Authorization", "Content-Type", "TTL", "Topic", "Urgency"] for _, _, b, hd in SENT), SENT[0])
SENT.clear()
check("a count-only run sends nothing", A.send(phones, key, dry=True, post=post)["sent"] == 4 and not SENT)

print("the list")
ASKED = []
DOCS = [{"document": {"name": f"projects/p/databases/(default)/documents/jobalerts/u{i:04d}", "fields": {"ep": {"stringValue": EP + str(i)}, "h": {"integerValue": "13"}}}} for i in range(650)]


def fake_http(method, url, body=None, headers=None, timeout=30):
    ASKED.append((method, url, body, headers))
    if url.endswith(":runQuery"):
        q = json.loads(body)["structuredQuery"]
        at = next((i + 1 for i, x in enumerate(DOCS) if "startAt" in q and x["document"]["name"] == q["startAt"]["values"][0]["referenceValue"]), 0)
        return 200, json.dumps([{"readTime": "x"}] + DOCS[at:at + q["limit"]])
    if method == "DELETE":
        return 200, "{}"
    if "oauth2" in url:
        return 200, json.dumps({"access_token": "made-up-pass"})
    if "new.json" in url:
        return 200, json.dumps({"made": FEED["made"]})
    return post(method, url, body, headers)


FEED = {"made": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
A.http = fake_http
got = A.Phones("p", "pass").at_hour(13)
check("more phones than one page: every one once", len(got) == 650 and len({g[0] for g in got}) == 650 and len(ASKED) == 3, (len(got), len(ASKED)))
q = json.loads(ASKED[0][2])["structuredQuery"]
check("only this hour's phones are asked for", q["where"]["fieldFilter"]["value"] == {"integerValue": "13"} and q["from"] == [{"collectionId": "jobalerts"}], q)

print("a whole run")
utc = lambda *a: datetime(*a, tzinfo=timezone.utc)
check("on time or a little late: sent", all(A.lateness(h, n) <= A.LATE for h, n in ((13, utc(2026, 12, 21, 13, 7)), (13, utc(2026, 12, 21, 15, 59)), (18, utc(2026, 12, 21, 20, 30)))))
check("hours late, or past midnight: nobody is woken", all(A.lateness(h, n) > A.LATE for h, n in ((13, utc(2026, 12, 21, 18, 17)), (13, utc(2026, 12, 22, 6, 26)), (18, utc(2026, 12, 22, 8, 28)), (11, utc(2026, 12, 21, 10, 59)))))
check("the hour is the clock line's, however late it starts", A.hour_of("7 13 * * *") == 13 and A.hour_of("", datetime(2026, 12, 13, 15, 40)) == 15)
ASKED.clear()
check("no secrets: says so, asks nobody anything, no error", A.main() == 0 and not ASKED and "isn't set up yet" in LOGS[-1], LOGS[-1:])
rs = rsa.generate_private_key(public_exponent=65537, key_size=2048)
pem = rs.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
os.environ["ALERT_KEY_PRIVATE"], os.environ["ALERT_SCHEDULE"] = text, "7 13 * * *"
A.lateness = lambda h, now=None: timedelta(minutes=20)          # these runs are on time, whatever the clock says now
os.environ["FIREBASE_SA"] = json.dumps({"project_id": "p", "client_email": "robot@p.example", "private_key": pem})
DOCS[:] = DOCS[:5]
DOCS[2]["document"]["fields"]["ep"]["stringValue"] = "https://web.push.apple.com/gone"
SENT.clear()
check("sends to each phone once and deletes the one that is gone", A.main() == 0 and len(SENT) == 5 and [a[1] for a in ASKED if a[0] == "DELETE"] == ["https://firestore.googleapis.com/v1/projects/p/databases/(default)/documents/jobalerts/u0002"], (len(SENT), [a[1] for a in ASKED if a[0] == "DELETE"]))
jwt = next(a[2] for a in ASKED if "oauth2" in a[1]).decode().split("assertion=")[1]
c = json.loads(A.unb64(jwt.split(".")[1]))
check("the service account asks for the list and nothing more", c["scope"] == "https://www.googleapis.com/auth/datastore" and c["exp"] - c["iat"] == 3600, c)
check("no address, key or pass in the log", not any(w in " ".join(LOGS) for w in ("https://fcm", "web.push", text, "made-up-pass", "BEGIN PRIVATE", "u0002")), LOGS[-1])
SENT.clear()
FEED["made"] = (datetime.now(timezone.utc) - timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
check("yesterday's list: nobody is told there's a new one, and the run shows as failed", A.main() == 1 and not SENT, LOGS[-1])
FEED["made"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
A.lateness = lambda h, now=None: timedelta(hours=17, minutes=19); n0 = len(ASKED)
check("GitHub 17 hours late: nothing sent, nothing even asked, says so, shows as failed", A.main() == 1 and not SENT and len(ASKED) == n0 and "17 hours late" in LOGS[-1], LOGS[-1])
os.environ["ALERT_SCHEDULE"] = "7 3 * * *"
check("not a morning hour: nothing is sent", A.main() == 0 and not SENT, LOGS[-1])
os.environ["ALERT_HOUR"] = "13"
check("by hand, for one hour's phones: sent, at any time of day", A.main() == 0 and len(SENT) == 5, LOGS[-1])

print("the clock")
yml = (ROOT / ".github" / "workflows" / "alert.yml").read_text(encoding="utf-8")
import re                                                                        # noqa: E402
hours = [int(x) for x in re.findall(r'cron: "7 (\d+) \* \* \*"', yml)]
check("alert.yml runs at exactly the hours the sender serves", hours == list(A.HOURS), hours)
js = ROOT.parent / "dayhub" / "jobalert.js"
if js.exists():
    m = re.search(r"JHA_UTC = \[(\d+), (\d+)\]", js.read_text(encoding="utf-8"))
    check("...and the app picks from the same hours", m and [int(m[1]), int(m[2])] == [hours[0], hours[-1]], m and m[0])
first = re.search(r'cron: "(\d+) (\d+)', (ROOT / ".github" / "workflows" / "jobs.yml").read_text(encoding="utf-8"))
check("the day's list is built before the first alert goes out", int(first[2]) * 60 + int(first[1]) + 25 < hours[0] * 60 + 7, first[0])

print(f"\n{'ALL GOOD' if not BAD else str(len(BAD)) + ' FAILED: ' + '; '.join(BAD)}")
sys.exit(1 if BAD else 0)
