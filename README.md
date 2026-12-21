# Job Hub
Save path: C:/MarvelApps/jobhub/README.md

Live (once pushed): https://smarvel1963-ops.github.io/jobhub/ - app #12 of the Marvel Corp Hub family (Scott 2026-11-14 "ad job hunt
hub to list of aps", 11/15 his 6-screen board, 11/17 "Job Hub"). Board + plan: C:/MarvelApps/docs/jobhub_design_2026-11-15/.

This repo is Job Hub's OWN shell plus its daily job feed: index.html, manifest.json, icons, sw.js, privacy.html, jobs.json +
jobs/ (built by tools/build_jobs.py) and the GitHub robot that rebuilds them. The app itself is the shared Hub engine in the Day Hub
repo, run with window.DH_MODE = "job" plus job.js, jobmatch.js (the matching rules, also
read by sw.js), jobkit.js (share in, usual answers, PDFs), jobalert.js, jobdone.js (Done for you), jobtiles.css and jobmatch.css (loaded only here).

- Screens (the board): Career Command Center (Home), Job Radar, Is This Job Right for Me?, Resume Studio, Your Opportunity Pipeline,
  Smart Alerts. Plus What I'm Looking For (the weights), Check a Job I Found (paste any job from any site), More.
- The jobs: free, legal sources only - companies' own job boards (Greenhouse, Lever, Ashby), Jobicy remote jobs (credited, links go
  to Jobicy) and USAJOBS federal jobs (needs a free key: GitHub secrets USAJOBS_KEY + USAJOBS_EMAIL; without them the robot skips
  USAJOBS and says so). No LinkedIn / Indeed bots. Remotive and The Muse were checked and left out (terms / blocked).
- Benefits (12/12): the robot reads what each posting itself says - vacation (days, unlimited, or only mentioned), health, 401(k),
  parental leave - before the benefits lines are dropped for the skill words (tools/benefits.py). Last column "ben" in jobs.json
  ("v15hk"; "" = not said) + the posting's own words in the detail file. More than one number = the lowest
  counts; "interns are not eligible" = nothing for an intern's job. Real run 12/13: 493 of 8,139 jobs give a number of vacation days,
  310 say unlimited, 3,814 mention time off, 2,662 say nothing about any of the four.
- Federal jobs (12/12): in jobs/gov/, one file per state + US.json (remote) + their own detail files (tools/gov_jobs.py). Never in
  jobs.json, which is full (MAX_BYTES). No key = jobs/gov/index.json says 0. USAJOBS down = yesterday's files stay, up to a week.
- jobs/new.json (12/12): jobs first seen in the last two days, for the morning alert. jobs/gone.json: jobs that left the list in the
  last 8 days, so a source that was down for a day doesn't come back as "new". jobs/files.json: every feed file, for the fallback
  (tools/live_feed.py) when a build fails; if one of them won't come, nothing is published and the site that is up stays.
- The morning alert (12/13, NOT switched on): an EMPTY message at 7 AM on the person's clock; the phone does the matching by itself
  (sw.js push -> dayhub/jobmatch.js). tools/send_alert.py + .github/workflows/alert.yml; tools/make_alert_key.py makes the key pair.
  How it works and the set-up: C:/MarvelApps/docs/hub_improvement/jobmatch/MORNING_ALERT.md. ⚠ 12/21: GitHub's own clock starts it hours
  late, so the sender stops when it's over 3 hours late; it needs an on-time start before it is switched on (same page).
- Done for you: the job search (12/21, job 1 of docs/hub_improvement/AI_DOES_THE_WORK_PLAN_2026-12-16.md): off until the person turns it on.
  Once a day, when the morning alert is tapped or the app is opened, the best new job gets a cover letter and one card says so: Look, or
  Not for me. One AI letter a day, 30 a month, never sends or applies. The rules are at the top of dayhub/jobdone.js; test: the Day Hub
  repo, python tests/test_jobdone.py. It works without the morning alert.
- Share a job in (12/13): manifest.json share_target -> sw.js answers from the phone -> "Check a Job I Found" filled in (jobkit.js).
- Robot checks, no network: python tests/test_feed.py and python tests/test_alert.py
- Rules kept from the plan: never invent experience; the match score shows its evidence (the job's words on the resume, and the ones
  missing); unknown stays unknown; Apply always opens the employer's own posting; resume tips are plain rules, no AI.
- Matching runs on the phone. Weights start at Scott's: pay 30, qualifications 25, remote 20, experience 15, industry 10.
- Own data on the phone (jobhub.v1, S.jh), in the normal backup. Current pay is never sent to Ask.
- Reminders: an interview the evening before (6 PM) and 2 hours before; a follow-up date at 10 AM.
- Icons: gold briefcase over the sunset city, drawn in code - docs/jobhub_design_2026-11-15/make_jobhub_icons.py.
- The feed (11/17 first run): 7,948 US / US-remote jobs from 245 employers (tools/employers.json, 250 boards) + Jobicy, 79% with
  pay, newest first, jobs.json capped at 3 MB (608 KB over the wire; MAX_BYTES in build_jobs.py). Arkansas is thin (6 jobs) until
  USAJOBS is on. About 2-3 minutes a run. Safety: under half of yesterday's total, or zero, stops the build.
- Publishing: .github/workflows/jobs.yml builds the feed and publishes the WHOLE site to Pages from the run (daily, on every push to
  main, and by hand). The feed is never committed (.gitignore) - it changes about 13 MB a day. A failed build still publishes, with
  yesterday's live feed, and the run shows as failed. Needs Settings -> Pages -> Source = "GitHub Actions".
- Release order: the Day Hub repo first (the app's code), then this one: sw.js keeps the engine files for offline use, so they must be live already.
- The green update button (Scott 12/15: every app has one, at the top): the Day Hub engine's own Update bar (#updBar), so Job Hub has no
  second one and no second number - ⚙ shows the engine's version. It shows when ../dayhub/version.json goes up. A change to THIS repo's page alone
  tells nobody: ship it with a Day Hub version. Test: python tests/test_update_button.py
- Tests: the Day Hub repo (python tests/test_job.py; plus tests/run_tests.py for the whole engine).
