# benefits.py
# Save to: C:\MarvelApps\jobhub\tools\benefits.py
# Reads what a job posting itself says about benefits: vacation (a number of days, unlimited, or only mentioned),
# health insurance, a retirement plan (401k) and parental leave. Nothing is guessed: no words in the posting = no code.
# (Scott 11/25: "match jobs to the seeker's settings (where, type, pay, vacation, benefits)"; plan approved 12/12/2026.)
#
#   code, words = read(lines, heads, title)
#     lines = build_jobs.html_lines() / plain_lines() output, ALL of it (before the benefits lines are dropped for skills)
#     heads = build_jobs.heading_flags(lines)
#     title = the job's title (a posting that says "interns are not eligible for benefits" gives an intern nothing)
#     code  = the short code in the job's row:  "v15" = 15 days of vacation, "vu" = unlimited, "vm" = mentioned, no number;
#             then "h" health insurance, "k" 401(k) or another retirement plan, "p" parental leave.  "" = the posting says nothing.
#     words = up to 3 of the posting's own sentences that say so (for the job's detail file).
#
# When a posting gives more than one number, the LOWEST counts: never promise days the person may not get (reviewed 12/13).
# The phone reads the same codes in dayhub/jobmatch.js (jmBen).  Python 3.12+, standard library only.

import re

WORDS_MAX = 3            # the posting's own sentences kept per job
WORD_CHARS = 220         # longest sentence kept
SENT_CHARS = 2500        # a "sentence" longer than this is a wall of text: only its start is read (the patterns get slow on one)

_N = (r"(?<![\w.$,])(?:(\d{1,3}(?:\.\d+)?)|(one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty))"
      r"(?:\s*\(\s*\d{1,3}\s*\))?")
_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "twelve": 12, "fifteen": 15, "twenty": 20}
_TO = r"(?:\s*(?:-|–|—|to)\s*(?:\d{1,3}|[a-z]+)\b)?\s*\+?"
_UNIT = r"(business days?|work(?:ing)? days?|calendar days?|days?|weeks?|wks?|hours?|hrs?)"
_LEAVE = (r"(?:paid time off|paid[- ]time[- ]off|\bpto\b|\bpaid vacations?\b|\bvacations?\b(?! (?:rentals?|homes?|propert|planning|ownership|club|travel))(?: time| days?| leave| pay)?|\bannual leave\b|"
          r"\bpaid annual leave\b|\bpaid days off\b|\bvacation grant\b|\bflexible time off\b|\bflex(?:ible)? pto\b|\bpaid leave\b(?! of absence)|\bpersonal time off\b)")
_LEAVE_RE = re.compile(_LEAVE, re.I)
# words that may sit between the number and the leave word: "15 days of accrued PTO", "3 weeks' paid vacation"
_GAP = (r"(?:['’]s?|\s|of|a|an|per|each|year|annual(?:ly)?|accrued|paid|full(?:y)?|flexible|combined|generous|in|your|first|&|and|"
        r"personal|sick|vacation|/|,|-)*?")
_DAYS_BEFORE = re.compile(_N + _TO + r"[\s-]*" + _UNIT + r"\b" + _GAP + r"\s*" + _LEAVE, re.I)                # "15 days of PTO"
_DAYS_AFTER = re.compile(_LEAVE + r"\s*(?:\([^)]{0,30}\)\s*)?(?::|-|–|—|\bof\b|\(|,)?\s*"
                         r"(?:(?:is|are|includes?|starts?|starting|begins?|beginning|at|with|up to|of|accrues?|accrual|from|a|minimum|"
                         r"at least|equal|to|policy|package)\s+){0,5}"
                         + _N + _TO + r"[\s-]*" + _UNIT + r"\b", re.I)                                       # "PTO: 15 days", "vacation starting at 3 weeks"
_DAYS_PTO = re.compile(_N + _TO + r"\s*(?:(?:pto|paid vacation|vacation|annual leave) days?|paid days off)\b", re.I)   # "15 PTO days", "23 paid days off"
# The number belongs to something else: "PTO after 90 days", "within 30 days", "10 paid holidays", "notice of 2 weeks".
_NOT_AFTER = re.compile(r"\b(after|within|following|until|once|notice|waiting|first|every|per|for each)\b[^.;:(]{0,14}$|"
                        r"\b(carry|carries|roll|rolls|cash|sell|buy|purchase|donate|borrow|bank)\b[^.;:(]{0,24}$", re.I)         # "roll over up to 40 hours"
_NOT_UNIT = re.compile(r"^\s*(?:of\s+)?(?:\d+%\s+)?(?:(?:fully[\s-]+)?paid\s+)?(?:company\s+)?(?:\w+\s+)?(holidays?|work|remote|sick|parental|maternity|paternity|family|bereavement|"
                       r"volunteer|jury|birth|bonding|caregiver|medical|employment|service|notice|sabbatical)", re.I)
# "42 days of paid time off, including: 15 PTO days, holidays..." is a total; "two weeks built into the end of the year" is a shutdown.
_NOT_TOTAL = re.compile(r"^[^.;:]{0,30}(?<!not )\binclud(?:es|ing)\b|^\s*(?:per year\s*)?(?:that (?:is|are) )?built into|^\s*(?:of\s+)?(?:carry|carries|roll)", re.I)
# One line for two kinds of workers: "salaried: discretionary time off; hourly: 15 days". The number is not everyone's.
_SPLIT = re.compile(r"(?=.*\b(?:salaried|exempt)\b)(?=.*\b(?:hourly|non-?exempt)\b)(?=.*\b(?:discretionary|unlimited|flexible|untracked)\b)", re.I | re.S)
_NEW_BABY = re.compile(r"parent|birth|caregiver|adopti|maternity|paternity|new child|bereave|medical leave|disabilit", re.I)
_PER_PAY = re.compile(r"(per|each|every|a)\s+(month|pay\s?(?:period|check|cycle)|week|bi-?week)|/\s?(month|pay|week)|monthly|bi-?weekly", re.I)

# "unlimited" must be about the time off itself: "unlimited sick time and paid leave", "PTO, unlimited access to courses" and
# "uncapped commission, paid vacation" are not.
_UNLIMITED = re.compile(r"\b(?:(?:unlimited|uncapped|untracked|un-?metered|limitless)\b[\s\"'“”‘’)(/&*-]*"
                        r"(?:(?:paid|flexible|flex|annual|responsible|discretionary|personal|accrued|combined|self[- ]managed|non[- ]accrued|incentivized|and|or|"
                        r"take[- ]what[- ]you[- ]need|trust[- ]based|u\.?s\.?)\b[\s\"'“”‘’)(/&*-]*){0,4}|no[- ]cap on (?:your )?)"
                        r"(?:" + _LEAVE + r"|\btime[- ]off\b|\bdays off\b)|"
                        r"(?:" + _LEAVE + r"|\btime[- ]off\b)\s*(?:policy\s*)?(?:\(|:|-|–|—|is|that is|policy is|,)?\s*\b(?:unlimited|uncapped|untracked)\b"
                        r"(?!\s+(?!paid|time|pto|days?|vacation|for|with|per|and|based|policy|plan|in)[a-z])", re.I)
# "flexible/unlimited vacation depending on role and country": true for some of them only, so only "mentioned".
_UNL_MAYBE = re.compile(r"\bdepend(?:s|ing|ent)\b|\bvar(?:y|ies) by\b|\bor\s+(?:a\s+)?(?:flexible\s*/\s*)?unlimited\b", re.I)
_TIME_OFF = re.compile(_LEAVE + r"|\btime[- ]off\b(?!\s+(?:the|request))", re.I)

# time off that isn't vacation: "volunteer time off", "state-mandated paid leave"
_OTHER_OFF = re.compile(r"\b(volunteer(?:ing|ism)?|exam|voting|jury(?: duty)?|bereavement|election|sick|parental|mandated|study)\s+(?:paid\s+)?$", re.I)

_HEALTH = re.compile(r"\b(?:health|medical|dental|vision)(?:care)?\s*(?:,|/|&|\+|and|•|\|)\s*(?:and\s+|&\s*)?(?:health|medical|dental|vision|life(?!\s+sciences?))\b|"
                     r"\b(?:health|medical|healthcare|dental)(?:care)?\s+(?:insurance(?! (?:specialist|agent|advisor|broker|sales))|coverage|benefits?|plans?|premiums?|care coverage)\b|"
                     r"\bhealthcare\b(?=[^.;]{0,30}\b(?:benefit|coverage|premium|plan)s?\b)", re.I)
_RETIRE = re.compile(r"\b40[13]\s?\(?\s?[kb](?![a-z])\s?\)?|\bretirement (?:savings?|plans?|benefits?|contributions?|program|match\w*)\b|\bpension\b|\bthrift savings\b", re.I)
_PARENT = re.compile(r"\b(?:parental|maternity|paternity|new parent|birthing[- ]parent|parent)\s*(?:/\s*\w+\s*|(?:and|&|or)\s+\w+\s+)?(?:leave|bonding)\b|"
                     r"\b(?:family|baby|bonding) (?:bonding )?leave\b|\bpaid family\b|\bparental benefits?\b", re.I)
_FMLA_ONLY = re.compile(r"family (?:and|&) medical leave|\bfmla\b", re.I)

_BEN_HEAD = re.compile(r"(benefit|perk|what we(?:'|’)?(?:ll)? offer|we offer|total rewards|compensation|what(?:'|’)?s in it for you|"
                       r"what you(?:'|’)?ll (?:get|receive|enjoy)|why (?:join|work|you(?:'|’)?ll love)|we(?:'|’)?ll (?:give|provide)|rewards|time off|"
                       r"pay (?:and|&)|taking care of|we(?:'|’)?ve got you|what(?:'|’)?s in store|employee package)", re.I)
_OFFER = re.compile(r"\b(offers?|offering|provides?|providing|benefits?(?: (?:include|package|such)|\s*\()|including|includes?|eligible|enjoy|receive|"
                    r"we cover|covered|premiums?|employer|company[- ](?:paid|sponsored|match\w*)|match(?:ing|ed)?|generous|competitive|comprehensive|"
                    r"your? (?:and your )?(?:family|dependents)|perks?|package|paid|full[- ]time employees?|% )", re.I)
# The sentence is about the WORK, not the pay: "experience selling health insurance", "manage PTO requests", "401(k) recordkeeping".
_WORK = re.compile(r"\b(experience (?:in|with|working|selling|managing)|knowledge of|familiar(?:ity)? with|understanding of|responsible for|"
                   r"administer|process(?:ing)? |manage (?:the |our |employee )|partner(?:s|ing)? with|hipaa|cover(?:age|ing)? for (?:pto|vacations?|time off|leaves?|staff)|track(?:ing)? |customers?|clients?|members?|patients?|claims?|"
                   r"platform|products?|partnerships?|serving|people globally|brokers?|carriers?|licensed?|selling|sales of|our mission|startup|fintech|industry|coordinate|requests?|"
                   r"you(?:'|’)?ll (?:build|design|lead|own|work)|maintain(?:ing)? )", re.I)
_QUICK = ("insur", "medical", "dental", "health", "vision", "pto", "vacation", "leave", "time off", "time-off", "days off", "40", "retire",
          "pension", "parent", "matern", "patern", "family", "bonding", "thrift")      # plain text first: 10 times faster than the patterns
# The posting says NO: "interns are not eligible for benefits", "we do not offer health insurance", "benefits ineligible".
_BW = (r"(?<!relocation )(?<!visa )(?<!immigration )(?<!sponsorship )(?:\bbenefits?\b|\bpto\b|paid time off|\bvacations?\b|\b(?:health|medical|dental) (?:insurance|coverage|plan)|"
       r"\b40[13]\s?\(?\s?[kb]\b|\bretirement\b)")
_DENY = re.compile(r"(?:\bnot\b(?! only| just| limited| to mention)|\bcannot\b|n['’]t\b|\bnever\b)[^.;]{0,25}\b(?:eligible|entitled|qualify|offer(?:ed)?|receive|provided?)\b[^.;]{0,60}?" + _BW +
                   r"|" + _BW + r"[^.;]{0,30}(?:\bineligible\b|\bnot (?:eligible|included|offered|provided|available)\b)"
                   r"|\b(?:position|role|job|internship|contract) (?:does|will) not include\b[^.;]{0,40}?" + _BW +
                   r"|\bineligible for\b[^.;]{0,40}?" + _BW + r"|\bno (?:company |employee )?benefits\b|\bwithout benefits\b|\bnon[- ]?benefits?(?:ed)?[- ](?:eligible|position|role)"
                   r"|\b(?:no|without)\s+(?:any\s+)?(?:paid\s+)?(?:pto|time off|vacations?|(?:health|medical|dental)\s+(?:insurance|coverage|plan)|40[13]\s?\(?\s?[kb]\)?|retirement plan)"      # "no PTO, no 401k"
                   r"(?![\s-]*(?:limits?|caps?|track\w*|accru\w*|blackout\w*|minimum|maximum|polic\w*|premiums?|costs?|deductibles?|wait\w*|vesting|required|days?\s+(?:limit|cap)))"
                   r"|(?:\bpto\b|paid time off|\bvacation|\b(?:health|medical) insurance\b|\b40[13]\s?\(?k\)?)\s*:\s*(?:none|no|n/a)\s*(?:[,.;)]|$)", re.I)
# ... but "this pay range does not include bonus, equity and benefits" and "no visa sponsorship benefits" are not about the benefits.
_NO_DENY = re.compile(r"\bsponsorship\b|\bvisas?\b|\brelocation\b|\b(?:range|salary|salaries|rate|ote)\b[^.;]{0,80}\bnot include", re.I)
_GROUPS = {"intern": r"\bintern(?:s|ships?)?\b|\bco-?ops?\b", "temp": r"\btemp(?:orary|s)?\b|\bseasonal\b|\bfixed[- ]term\b", "contract": r"\bcontract(?:ors?|s)?\b|\bfreelanc\w+\b|\b1099\b",
           "perdiem": r"\bper[- ]diem\b|\bprn\b|\bcasual\b", "part": r"\bpart[- ]time\b"}
_GROUPS = {k: re.compile(v, re.I) for k, v in _GROUPS.items()}
_THIS_JOB = re.compile(r"\bthis (?:[\w-]+ ){0,4}(?:position|role|job|opportunity|internship|contract|assignment)\b|^\W*benefits?[- ]ineligible|\bineligible\W*$", re.I)
_ALL_OF_IT = re.compile(r"\bbenefits?\b", re.I)
_SENT = re.compile(r"(?<=[.!?;])\s+(?=[A-Z0-9•(])")


def _days(m_num, m_word, unit):
    n = float(m_num) if m_num else _NUM.get((m_word or "").lower(), 0)
    u = unit.lower()
    if u.startswith(("week", "wk")):
        n *= 5
    elif u.startswith(("hour", "hr")):
        n = round(n / 8)
    return int(n)                                    # 2.5 weeks = 12 days


def denied(lines, title):
    """True when the posting says THIS job comes without benefits."""
    mine = {k for k, rx in _GROUPS.items() if rx.search(title or "")}
    for _, text in lines:
        low = text.lower()
        if "eligible" not in low and "benefit" not in low:
            continue
        for sent in _SENT.split(text[:SENT_CHARS]):
            if says_no(sent) and _ALL_OF_IT.search(sent):
                who = {k for k, rx in _GROUPS.items() if rx.search(sent)}
                if who & mine or _THIS_JOB.search(sent) or (not who and mine):
                    return True
    return False


def says_no(sent):
    return bool(_DENY.search(sent)) and not _NO_DENY.search(sent)


def vacation_days(s):
    """The number of vacation days a sentence states, or 0. More than one number: the lowest."""
    if _SPLIT.match(s):
        return 0
    best = 0
    for rx in (_DAYS_PTO, _DAYS_BEFORE, _DAYS_AFTER):
        for m in rx.finditer(s):
            g = m.groups()
            unit = g[2] if len(g) > 2 else "days"
            num_at = m.start(1) if m.group(1) else m.start(2)
            if _NOT_AFTER.search(s[max(0, num_at - 30):num_at]):
                continue
            tail = s[m.end(3) if len(g) > 2 else m.end():]
            if _NOT_TOTAL.search(tail if rx is not _DAYS_BEFORE else s[m.end():]):
                continue
            if rx is _DAYS_BEFORE and s[m.end(3):m.end()].lstrip().startswith(","):
                continue                                                          # "full-time, 40 hours, paid vacation"
            if rx is _DAYS_BEFORE and _NOT_UNIT.search(s[m.end(3):m.end()]):
                # "12 weeks parental leave, paid vacation": the number is the parental leave's. "15 vacation/sick days" is fine.
                if not re.match(r"\s*(?:of\s+)?(?:paid\s+)?(?:\w+\s+)?sick", s[m.end(3):m.end()], re.I):
                    continue
            if rx is _DAYS_AFTER and _NOT_UNIT.search(tail):
                continue                                                          # "vacation, 10 days paid holidays"
            if _PER_PAY.match(tail.lstrip()) or re.match(r"\s*(?:of employment|of service|of hire|in advance|notice)", tail, re.I):
                continue                                                          # "8 hours per month": not a year's number
            n = _days(g[0], g[1], unit)
            if _NEW_BABY.search(s) and not re.search(r"\bpto\b|vacation|annual leave", m.group(0), re.I):
                continue                                                          # "12 weeks paid leave for birthing parents"
            if 5 <= n <= 45:                                                      # 2 days or 60 days is a misread, not a vacation
                best = min(best, n) if best else n
    return best


def _off(sent):
    """The first words about vacation or time off in general (not volunteer days, sick time or a law's minimum), or None."""
    for m in _TIME_OFF.finditer(sent):
        if not _OTHER_OFF.search(sent[max(0, m.start() - 30):m.start()]):
            return m
    return None


def _piece(sent, at):
    """The part of a sentence around the first thing it names, at most WORD_CHARS long, cut on a word."""
    s = sent.strip()
    if len(s) <= WORD_CHARS:
        return s
    a = max(0, min(at - WORD_CHARS // 4, len(s) - WORD_CHARS))
    b = a + WORD_CHARS
    out = s[a:b]
    if a > 0:
        out = "…" + out.split(" ", 1)[-1]
    if b < len(s):
        out = out.rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"
    return out


def read(lines, heads, title=""):
    """-> (code, words). See the top of this file."""
    if denied(lines, title):
        return "", []
    under = False                                   # below a "Benefits" / "What We Offer" heading
    vac, vac_at, vac_rank, got = "", None, (-1, -1), {}      # vac_at / got[k] = (the sentence, where in it, said under a benefits heading?)
    for (bullet, text), head in zip(lines, heads):
        if head and len(text) <= 90:
            under = bool(_BEN_HEAD.search(text))
            if not (_LEAVE_RE.search(text) or _HEALTH.search(text) or _RETIRE.search(text)):
                continue                            # a heading that names a benefit itself ("Unlimited PTO") is read like a line
        low = text.lower()
        if not any(q in low for q in _QUICK):
            continue
        for sent in _SENT.split(text) if len(text) > WORD_CHARS else [text]:
            sent = sent[:SENT_CHARS]
            if says_no(sent):
                continue                            # it says what is NOT given
            hits = {}
            m_off = _off(sent)
            if m_off:
                hits["v"] = m_off
            for k, rx in (("h", _HEALTH), ("k", _RETIRE), ("p", _PARENT)):
                m = rx.search(sent)
                if m and not (k == "p" and _FMLA_ONLY.search(sent) and not re.search(r"parental|maternity|paternity", sent, re.I)):
                    hits[k] = m
            if not hits:
                continue
            days = vacation_days(sent) if m_off else 0
            unl = _UNLIMITED.search(sent) if m_off else None
            maybe = bool(unl and _UNL_MAYBE.search(sent))
            # A benefit only counts where the posting is talking about what it gives: under its benefits heading, next to another
            # benefit, with a number of days, or in an offering sentence that is not about the work itself.
            work = bool(_WORK.search(sent))
            says = bool(_OFFER.search(sent))
            offer = bool(under or days or unl or (len(hits) >= 2 and (says or not work)) or (not work and (says or (bullet and len(sent) <= 70))))
            if under and len(hits) == 1 and not days and not unl and work and not says:
                offer = False
            if not offer:
                continue
            if "v" in hits:
                new = "vm" if maybe else "vu" if unl else (f"v{days}" if days else "vm")     # "Unlimited PTO (2 weeks minimum)" is unlimited
                rank = (new != "vm", under)           # a number or "unlimited" beats a bare mention, then the benefits list beats a sentence
                if rank > vac_rank:                   # elsewhere; after that the first one said wins
                    vac, vac_at, vac_rank = new, (sent, (unl or hits["v"]).start()), rank
            for k in "hkp":
                if k in hits and (k not in got or (under and not got[k][2])):
                    got[k] = (sent, hits[k].start(), under)
    # The posting's own words: vacation first, one line per sentence (a long sentence often names all four).
    first = {}
    for at in [vac_at] + [got.get(k) for k in "hkp"]:
        if at:
            first[at[0]] = min(at[1], first.get(at[0], 10 ** 6))
    words = [_piece(sent, i) for sent, i in first.items()][:WORDS_MAX]
    return vac + "".join(k for k in "hkp" if k in got), words
