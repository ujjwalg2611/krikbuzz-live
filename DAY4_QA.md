# Day 4 quality assurance — 25 December 2026

This update builds on the Day 3 Azure deployment and persistent AI quota work. The candidate reported that the Day 3 public HTTPS site worked and that the public checks and SSH-disconnect check were completed. The assistant did not receive the exact hosted smoke/load-test logs or independently verify the host after Day 4.

## Changes and reasons

| Area | Day 4 improvement |
|---|---|
| Realtime M3 | The browser applies replay deliveries in sequence, but defers DOM redraw and local cache writes until the WebSocket ready barrier; live deliveries render normally. A sequence gap forces reconnect, duplicates are ignored, and a lower server high-water mark clears stale client data. |
| Mobile M7 | Sticky quick navigation exposes match centre, predictions and community on smaller screens; the feed initially shows 12 deliveries and can expand to 35. |
| Accessibility M7 | Arrow/Home/End tab navigation, selected tab and panel associations, focus support, concise new-delivery announcements instead of reliving the entire feed, chat announcements, and reduced-motion-aware navigation. |
| Robustness M4/M5/M6 | Pending prediction and question requests cannot be submitted twice from the UI; stale authenticated prediction responses are discarded; chat and summaries are deduplicated and bounded; offline/reconnecting state is explicit. |
| Public abuse protection M1/M6 | Six asks/minute/IP, 60 signup and login attempts/minute/IP, plus ten login attempts/minute for a client/email pair. Rate limits use an in-memory bounded sliding window and send HTTP 429 with Retry-After. A trusted reverse proxy is necessary for correct client IPs. |
| HTTP hygiene | API responses have no-store; security response headers are set. PWA v2 updates the shell, caches only public shell resources, preserves other apps' cache namespaces, and never caches API/auth responses. |

All required paths and request bodies remain unchanged; no storage schema change is introduced. The simulator and Groq ledger remain single-process and persistent. The additional request counters reset on process restart (unlike the SQLite AI budget and chat rate limit). Shared IPs can hit these limits; distributed abuse needs an upstream gateway. The UI still uses bearer tokens in local storage, so XSS remains a security consideration; no penetration test is claimed.

## Actual assistant-side checks

| Test | Outcome |
|---|---|
| Python unit/contract tests | 34/34 passed (28 existing + 6 new) |
| JS syntax checks | app.js and sw.js passed |
| Node client logic harness | 5,000 ordered replay events applied with no per-ball redraw until ready; 100-ball bounded feed; duplicate/gap/ready barrier handling; server reset; 80-message bounded chat; summary sorting |
| Local HTTP smoke test (no LLM) | Passed 7 checks, including auth, roles, replay, grounded fallback and logout |
| Local WebSocket load test | 50 clients × 3 balls = 150 deliveries; max 19.79 ms, mean 10.42 ms; missed sequences 7 and 8 replayed; passed |
| Persistent AI benchmark (mock provider) | 12 warm-up calls; 1,000 deliveries + 33 innings summaries after DB reopen; 1,033 hits, no additional provider calls; passed |
| Browser QA | Not executed: Chromium executable missing in assistant environment. Optional Playwright script supplied; candidate must verify locally or on live link. |
| Live Azure retest after update | Pending candidate verification |

Local timings used loopback and an accelerated simulator, not the public internet. The AI mock and no-key tests consume no real provider quota. A public strict smoke test remains necessary after deployment, when provider budget permits.

## Apply safely and test locally

Extract the Day 4 ZIP into the existing repository, not a new repository. Do not overwrite your private .env, database, Git history or Day 3 handwritten results; those files are not in this ZIP.

On your Windows repo:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
node --check static/app.js
node --check static/sw.js
node tests/frontend_day4.test.cjs
.\.venv\Scripts\python.exe scripts/ai_budget_test.py
```

Optional automated browser test (isolated temporary SQLite DB and no real LLM key):

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts/browser_qa.py
```

If browser installation is unavailable, perform the manual acceptance below.

## Manual acceptance on the deployed site

- [ ] Incognito desktop: public health, live scoreboard, login + logout, load time, no errors.
- [ ] Mobile viewport 320/390/768 px: no horizontal overflow, quick navigation to predictions and fan zone, show more/fewer feed entries, scorecard readable.
- [ ] Keyboard only: Tab to match tabs, Arrow Right/Left, Home/End, focus visible; dialog closes with Escape.
- [ ] Two tabs: identical new ball sequences; disconnect one (DevTools offline), reconnect, verify missing events catch up; reload offline after service worker installation and check last saved score.
- [ ] Sign up fan, predict next over, duplicate rejected; wait over completion, check own history and leaderboard.
- [ ] With available Groq quota, send benign chat and observe it in second tab; abusive message blocked; strict smoke passes. Chat may return 503 during provider outage by design.
- [ ] Ask top scorer and run rate; compare with scorecard, ask an unrelated question and check refusal. Avoid repeatedly consuming the free provider quota.
- [ ] Run the existing public 50-client load test before submission. Keep actual output in your verification log.
- [ ] Check disk space, service uptime, student credit and auto-shutdown settings.

## Candidate review and verification log

Record what you actually verified, including the deployment revision and any failures. Do not fill passing results until you observe them. Keep the existing Day 3 results; this file supplements them.

| Date | Candidate check | Observed result / metric |
|---|---|---|
| | | |

Development AI: ChatGPT reviewed the Day 3 code, proposed and implemented these fixes, wrote regression tests, and ran the listed local checks. Candidate should personally review the diff, run the browser and hosted tests, and explain how the replay barrier, rate limits, and UI state work. No real provider call or Azure action was executed by the assistant on Day 4.
