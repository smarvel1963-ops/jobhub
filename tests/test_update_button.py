# SAVE AS: test_update_button.py · LOCATION: C:/MarvelApps/jobhub/tests/test_update_button.py
"""JOB HUB'S GREEN UPDATE BUTTON (Scott 12/15: "remeber all apps supposed to have big green update button at top to update").

Job Hub has no button of its own on purpose: it runs the Day Hub engine (../dayhub/app.js + ui.js), and the one Update bar in there
(#updBar) is Job Hub's too, with one version number for all the Hubs. A second bar here would show two. This test is what keeps it there:
it fails when Job Hub loses the bar, when the bar isn't at the top of every Job Hub screen, when it covers something, when there are two,
or when the tap, the weak signal or the version number in Settings break.

Made-up jobs, no network. Run from the jobhub folder:  python tests/test_update_button.py [folder for pictures]
DAYHUB_DIR = another copy of the Day Hub repo to test against (it needs jobhub beside it, like C:/MarvelApps).
"""
import os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DAYHUB = Path(os.environ.get("DAYHUB_DIR") or HERE.parent / "dayhub")
sys.path.insert(0, str(DAYHUB / "tests"))
sys.dont_write_bytecode = True
import run_tests as T       # noqa: E402  the made-up phone and network
import test_job as J        # noqa: E402  the made-up job list
from playwright.sync_api import sync_playwright  # noqa: E402

SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
OK, BAD = [], []
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCREENS = (("home", "Home"), ("radar", "Job Radar"), ("resume", "Resume Studio"), ("pipe", "Pipeline"), ("alerts", "Smart Alerts"))
NEW = {"version": "99.9", "notes": {"99.9": ["Made-up note"]}}
BAR = """(() => { const L = document.querySelectorAll('.upd-bar, #updBar'), e = L[0]; if (!e || !e.offsetWidth) return null; const r = e.getBoundingClientRect();
  const open = [...document.querySelectorAll('.sheet:not(.hidden)')].pop(), hit = (x, y) => { const t = document.elementFromPoint(x, y); return !!t && t.closest('#updBar') === e; };
  const under = [...(open || document.body).querySelectorAll('button, a, input, select, h1, h2, h3, b, p, small')].filter(x => !e.contains(x) && !x.closest('#toast, .sheet.hidden') && x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden')
    .filter(x => { const q = x.getBoundingClientRect(); return q.width > 1 && q.height > 1 && Math.min(q.bottom, r.bottom) - Math.max(q.top, r.top) > 2 && Math.min(q.right, r.right) - Math.max(q.left, r.left) > 2; }).map(x => (x.id || x.className || x.tagName) + ': ' + (x.textContent || '').trim().slice(0, 30));
  return { n: L.length, tag: e.tagName, top: Math.round(r.top), bottom: Math.round(r.bottom), left: r.left, right: r.right, w: innerWidth, text: e.innerText.replace(/\\s+/g, ' '),
    whole: hit(r.left + 24, r.top + r.height / 2) && hit((r.left + r.right) / 2, r.top + r.height / 2) && hit(r.right - 24, r.top + r.height / 2), under }; })()"""


def check(name, cond, extra=""):
    (OK if cond else BAD).append(name)
    print(("  PASS  " if cond else "  FAIL  ") + name + (f"  {extra}" if extra != "" and not cond else ""), flush=True)


def good(g):
    return bool(g) and g["n"] == 1 and g["tag"] == "BUTTON" and 0 <= g["top"] <= 20 and g["left"] >= 0 and g["right"] <= g["w"] and g["whole"] and not g["under"]


def screen(a, key):
    a.js("k => { if (k === 'home') { if (JH_OPEN) hideJh(); } else { JH_STACK = []; showJh(k, false); } jhNavEnsure(); scrollTo(0, 0); }", key)
    a.page.wait_for_timeout(250)


def newest(a, v):
    a.ctx._version = v
    a.js("checkUpdate()"); a.page.wait_for_timeout(300)
    return a.js(BAR)


def shot(a, name):
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True); a.page.wait_for_timeout(200); a.page.screenshot(path=str(SHOTS / f"jobhub_{name}.png"))


def main():
    print("\n[Job Hub's own files]")
    page, sw = (HERE / "index.html").read_text(encoding="utf-8"), (HERE / "sw.js").read_text(encoding="utf-8")
    check("the page loads the engine that has the Update bar, and has the place for the version number", all(f'src="../dayhub/{f}"' in page for f in ("app.js", "ui.js")) and 'href="../dayhub/styles.css"' in page and 'id="ver"' in page)
    check("the offline worker never answers the version check or the fresh fetch from its own copy", '"/version.json")' in sw and 'cache === "reload"' in sw)
    srv, base = T.serve()
    with sync_playwright() as p:
        b = p.chromium.launch()
        for width, scheme in ((390, "light"), (390, "dark"), (320, "light")):
            nm = f"{width} wide, {'bright' if scheme == 'light' else 'dark'}"
            print(f"\n[{nm}]")
            a = J.phone(b, base, width=width); a.page.emulate_media(color_scheme=scheme); a.js("render()"); a.page.wait_for_timeout(150)
            v = a.js("VERSION")
            check(f"{nm}: nothing new, no button", newest(a, {"version": v, "notes": {}}) is None)
            check(f"{nm}: an older number, no button", newest(a, {"version": "0.1", "notes": {}}) is None)
            newest(a, NEW)
            for key, label in SCREENS:
                screen(a, key); a.js("paintUpd()"); a.page.wait_for_timeout(120); g = a.js(BAR)
                check(f"{nm}: {label}: one green button, at the top, covering nothing", good(g) and all(x in g["text"] for x in ("Update ready", "Takes a few seconds", "Update now")), g)
                if width == 390 and key in ("home", "radar"): shot(a, f"{key}_{scheme}")
            check(f"{nm}: no sideways scrolling", J.no_sideways(a))
            a.close()
        print("\n[The tap]")
        a = J.phone(b, base); newest(a, NEW)
        a.js("""(() => { window.__old = 1; const f = window.fetch; window.fetch = (u, o) => { if (o && o.cache === 'reload') sessionStorage.setItem('fresh', (sessionStorage.getItem('fresh') || '') + ' ' + String(u)); return f(u, o); }; })()""")
        a.page.click("#updBar", force=True); a.page.wait_for_timeout(1500); a.page.wait_for_function("typeof render === 'function'")
        fresh = a.js("sessionStorage.getItem('fresh') || ''")
        check("the files come fresh (Job Hub's too), then the app opens again", a.js("window.__old === undefined") and all(x in fresh for x in ("/dayhub/app.js", "/dayhub/job.js", "/dayhub/jobmatch.js")), fresh[:300])
        a.js("sessionStorage.setItem('dh.updated', VERSION)"); a.page.reload(); a.page.wait_for_function("typeof render === 'function'"); a.page.wait_for_timeout(1000)
        check("then it says it worked, by Job Hub's name", "Updated: you have the newest Job Hub" in a.page.inner_text("#toast"), a.page.inner_text("#toast"))
        check("what was typed is still there", a.js("S.jh.me.titles.join()") == "Operations Manager", a.js("S.jh.me.titles.join()"))
        a.close()
        a = J.phone(b, base); newest(a, NEW)
        a.js("(() => { window.__old = 1; window.__real = window.fetch; window.fetch = () => Promise.reject(new TypeError('no signal')); })()")
        a.page.click("#updBar", force=True); a.page.wait_for_timeout(400)
        check("a weak signal: the app stays as it was and says so, and the button can be tapped again", a.js("window.__old") == 1 and "Weak signal" in (a.page.inner_text("#toast") + (a.js(BAR) or {}).get("text", "")) and a.js("UPDATING") is False, a.page.inner_text("#toast"))
        a.js("(() => { window.fetch = window.__real; })()")
        a.js("openSettings(); 0"); a.page.wait_for_timeout(200)
        ver = a.page.inner_text("#ver")
        check("Settings shows Job Hub's version number and Update now", re.search(r"Version \d", ver) and a.js("!!document.querySelector('#ver [data-update]')"), ver)
        a.close(); b.close()
    srv.shutdown()
    print(f"\n{len(OK)} passed, {len(BAD)} failed")
    for x in BAD: print("  FAILED:", x)
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
