# send_alert.py
# Save to: C:\MarvelApps\jobhub\tools\send_alert.py
#
# JOB HUB - THE MORNING ALERT'S SENDER (12/13, step 5 of the matching plan Scott approved 12/12). Runs on GitHub
# (.github/workflows/alert.yml) at each morning hour. It sends every phone that turned the alert on an EMPTY message: no job, no
# name, no number in it. The phone then matches today's new jobs by itself and shows one line (jobhub/sw.js + dayhub/jobmatch.js).
#
# WHAT IT READS: the "jobalerts" list in our free Firebase project (day-hub-510322): one entry per phone = its notification address
# ("ep") and the hour to send, UTC ("h"), under a random number. Nothing else is kept there. An address the phone maker says is gone
# (404 / 410) is deleted here, so a phone that was turned off, lost or reset disappears by itself.
#
# Env:  ALERT_KEY_PRIVATE   our half of the key pair phones check (tools/make_alert_key.py makes it; a GitHub secret)
#       FIREBASE_SA         the Firebase service account, the whole JSON (a GitHub secret) - only it may read the list
#       ALERT_SCHEDULE      which clock line started this run ("7 13 * * *"); empty = started by hand: the hour now
#       ALERT_HOUR          a run by hand: serve this hour's phones (11 to 18) instead - for trying it out (never too late then)
#       ALERT_DRY           "1" = count only, send nothing
# Without the two secrets it says "not set up" and stops, with no error. Addresses, keys and tokens are never printed.
# Uses the "cryptography" package (installed by the workflow) for the two signatures; everything else is plain Python.
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

SITE = "https://smarvel1963-ops.github.io/jobhub/"
UA = "JobHub-Alert/1.0"
TTL = 3 * 3600               # a phone that is off this morning gets it when it wakes within 3 hours, then not at all
HOURS = range(11, 19)        # the hours alert.yml runs at; the app clamps to the same ones (JHA_UTC in jobalert.js)
LATE = timedelta(hours=3)    # 12/21: GitHub started these runs 3 to 21 hours late all week. Later than this = nobody gets it: 7 AM must never ring at midnight
PAGE = 300
# Only the phone makers' own push services. Our rules check the same list when a phone signs up.
PUSH_HOST = re.compile(r"^https://(fcm\.googleapis\.com|[a-z0-9-]+\.push\.services\.mozilla\.com|[a-z0-9-]+\.notify\.windows\.com|web\.push\.apple\.com)/[\x21-\x7e]{1,900}$")


def log(*a):
    print(*a, flush=True)


def b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def http(method, url, body=None, headers=None, timeout=30):
    """-> (status, text). Never raises for an HTTP answer; 0 = no answer."""
    req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:                                  # noqa: BLE001 - a dead line is an answer too
        log(f"  no answer ({type(e).__name__})")
        return 0, ""


# ------------------------------------------------------------ the two signatures
def vapid_private(text):
    from cryptography.hazmat.primitives.asymmetric import ec
    return ec.derive_private_key(int.from_bytes(unb64(text.strip()), "big"), ec.SECP256R1())


def public_b64(key):
    from cryptography.hazmat.primitives import serialization as ser
    return b64(key.public_key().public_bytes(ser.Encoding.X962, ser.PublicFormat.UncompressedPoint))


def vapid_header(key, endpoint, now=None):
    """The signed note a push service asks for: who is sending (our site) and to which service, good for 12 hours."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, utils
    u = urllib.parse.urlsplit(endpoint)
    head = b64(b'{"typ":"JWT","alg":"ES256"}')
    claim = b64(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int(now or time.time()) + 12 * 3600, "sub": SITE}).encode())
    r, s = utils.decode_dss_signature(key.sign(f"{head}.{claim}".encode(), ec.ECDSA(hashes.SHA256())))
    return f"vapid t={head}.{claim}.{b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}, k={public_b64(key)}"


def google_token(sa):
    """The service account's key -> a one-hour pass to the list."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    now = int(time.time())
    aud = "https://oauth2.googleapis.com/token"
    claim = {"iss": sa["client_email"], "scope": "https://www.googleapis.com/auth/datastore", "aud": aud, "iat": now, "exp": now + 3600}
    part = b64(b'{"alg":"RS256","typ":"JWT"}') + "." + b64(json.dumps(claim).encode())
    key = serialization.load_pem_private_key(sa["private_key"].encode(), None)
    sig = b64(key.sign(part.encode(), padding.PKCS1v15(), hashes.SHA256()))
    st, txt = http("POST", aud, urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": f"{part}.{sig}"}).encode(),
                   {"Content-Type": "application/x-www-form-urlencoded"})
    if st != 200:
        raise RuntimeError(f"Google said {st} to the service account")
    return json.loads(txt)["access_token"]


# ------------------------------------------------------------ the list
class Phones:
    def __init__(self, project, token):
        self.base = f"https://firestore.googleapis.com/v1/projects/{project}/databases/(default)/documents"
        self.h = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}

    def at_hour(self, hour):
        """Every phone for this hour, page by page -> [(name, address)]"""
        out, last = [], None
        while True:
            q = {"from": [{"collectionId": "jobalerts"}], "where": {"fieldFilter": {"field": {"fieldPath": "h"}, "op": "EQUAL", "value": {"integerValue": str(hour)}}},
                 "orderBy": [{"field": {"fieldPath": "__name__"}, "direction": "ASCENDING"}], "limit": PAGE}
            if last:
                q["startAt"] = {"values": [{"referenceValue": last}], "before": False}
            st, txt = http("POST", self.base + ":runQuery", json.dumps({"structuredQuery": q}).encode(), self.h)
            if st != 200:
                raise RuntimeError(f"the list answered {st}")
            docs = [x["document"] for x in json.loads(txt) if isinstance(x, dict) and "document" in x]
            out += [(d["name"], d.get("fields", {}).get("ep", {}).get("stringValue", "")) for d in docs]
            if len(docs) < PAGE:
                return out
            last = docs[-1]["name"]

    def drop(self, name):
        return http("DELETE", "https://firestore.googleapis.com/v1/" + urllib.parse.quote(name, safe="/()"), None, self.h)[0]


def feed_is_fresh():
    """Only say "today's list is ready" when it is: the live new-jobs list must be from the last 20 hours."""
    st, txt = http("GET", SITE + "jobs/new.json?v=" + datetime.now(timezone.utc).strftime("%Y%m%d%H"))
    if st != 200:
        return False
    try:
        made = datetime.strptime(str(json.loads(txt).get("made", ""))[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return False
    return datetime.now(timezone.utc) - made < timedelta(hours=20)


def send(phones, key, dry=False, post=None):
    """-> counts. 404 / 410 = that phone's address is gone: the caller deletes it."""
    post, n = post or http, {"sent": 0, "gone": [], "bad": [], "failed": 0}

    def one(p):
        name, ep = p
        if not PUSH_HOST.match(ep):
            return "bad", name
        if dry:
            return "sent", name
        st, _ = post("POST", ep, b"", {"Authorization": vapid_header(key, ep), "TTL": str(TTL), "Urgency": "normal", "Topic": "jobhub-morning",
                                     "Content-Type": "application/octet-stream"})
        return ("sent" if 200 <= st < 300 else "gone" if st in (404, 410) else "failed"), name

    with ThreadPoolExecutor(12) as ex:
        for what, name in ex.map(one, phones):
            if isinstance(n[what], list):
                n[what].append(name)
            else:
                n[what] += 1
    return n


def hour_of(schedule, now=None):
    """The clock line's own hour, so a late start on GitHub's side still serves the right phones."""
    m = re.match(r"^\s*\d+\s+(\d+)\s", schedule or "")
    return int(m.group(1)) if m else (now or datetime.now(timezone.utc)).hour


def lateness(hour, now=None):
    """How long ago this hour's phones were due (7 AM on their clock)."""
    now = now or datetime.now(timezone.utc)
    return (now - now.replace(hour=hour, minute=0, second=0, microsecond=0)) % timedelta(days=1)


def main():
    private, sa_text = os.environ.get("ALERT_KEY_PRIVATE", "").strip(), os.environ.get("FIREBASE_SA", "").strip()
    if not private or not sa_text:
        log("The morning alert isn't set up yet (no ALERT_KEY_PRIVATE / FIREBASE_SA secret) - nothing to do.")
        return 0
    by_hand = os.environ.get("ALERT_HOUR", "").strip()
    hour = int(by_hand) if by_hand.isdigit() else hour_of(os.environ.get("ALERT_SCHEDULE", ""))
    if hour not in HOURS:
        log(f"{hour}:00 UTC isn't a morning hour - nothing to do.")
        return 0
    if not by_hand.isdigit() and lateness(hour) > LATE:
        log(f"GitHub started this {lateness(hour).seconds // 3600} hours late. It isn't morning on those phones any more, so nothing is sent.")
        return 1                     # marked failed, so it shows up
    if not feed_is_fresh():
        log("Today's job list isn't out yet, so nobody is told it is.")
        return 1                     # marked failed, so it shows up
    sa = json.loads(sa_text)
    phones = Phones(sa["project_id"], google_token(sa))
    todo = phones.at_hour(hour)
    n = send(todo, vapid_private(private), dry=os.environ.get("ALERT_DRY") == "1")
    for name in n["gone"] + n["bad"]:
        phones.drop(name)
    log(f"{hour}:00 UTC: {len(todo)} phones, {n['sent']} sent, {len(n['gone'])} gone (deleted), {len(n['bad'])} not a phone address (deleted), {n['failed']} failed")
    return 1 if todo and n["failed"] > len(todo) / 2 else 0


if __name__ == "__main__":
    sys.exit(main())
