# Krikbuzz Live

A mobile-first, real-time cricket match centre for the **Full Stack Developer — Build** Round 2 brief. The `demo` fixture is an original, simulated five-over exhibition between India and Australia. It is not a real sporting feed or official broadcast. A running server produces one delivery every 2.5 seconds, continuously cycles through two innings and new matches, and retains a strictly increasing sequence across cycles and restarts.

## Quick start (Windows/macOS/Linux)

Python 3.12 is recommended. Open a terminal in this folder:

```sh
python -m venv .venv
```

Activate it: Windows PowerShell: `.\.venv\Scripts\Activate.ps1`; macOS/Linux: `source .venv/bin/activate`.

```sh
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Open **http://127.0.0.1:8000/**. Interactive API docs: **http://127.0.0.1:8000/docs**. Sign up in the UI and use predictions, fan chat and Ask the match. No provider key is needed for safe local fallback operation.

### Enable the real LLM and admin

Copy `.env.example` to `.env` (Windows: `Copy-Item .env.example .env`; macOS/Linux: `cp .env.example .env`). Set a unique admin password of at least 12 characters, and the LLM service's compatible API URL, a currently available model ID, and API key. Never commit the `.env` file. Then use:

```sh
python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000 --workers 1
```

`LLM_API_KEY` activates commentary, Q&A and moderation via an OpenAI-compatible endpoint (e.g. Groq or OpenRouter; use a model available in your own account). If omitted, a deterministic fallback is visibly labeled. **A configured, working provider is necessary for the mandatory real-LLM feature.** The project does not include a live provider key. The current suggested Groq model is `openai/gpt-oss-20b`; check model availability and limits in your own account. Older Llama 3.3 may be restricted to enterprise users. The admin account is created only from trusted server environment variables on first startup; public signup always creates a fan. For a fresh local test DB the admin can be set separately; setting an existing fan email as an admin is rejected. Stop and restart to load environment changes. Admin credentials are not exposed to the client.

## Test logins

No credentials for a real user, deployment admin, API key or token are committed. Public signup is enabled so evaluators can test without receiving any secret:

| Role | How to test |
|---|---|
| Fan | Open the app and use Sign up with your own disposable test email, display name and password (at least 8 characters); then log out and log in using those same values. |
| Admin (local only) | In your private .env set ADMIN_EMAIL to a new local test email and ADMIN_PASSWORD to a generated unique value of at least 12 characters. Start a fresh local database, then use /api/auth/login. Admin credentials are never distributed via the public repo. |
| Visitor | Open the live URL in incognito without a login; the live scorecard/feed is public. |

Run `python scripts/smoke_test.py --url http://127.0.0.1:8000` to create a disposable fan, verify signup/login, token revocation, replay and permissions. The script generates its own password and does not print it. For evaluator convenience, public signup avoids a shared account whose predictions might conflict with another evaluator's.

## Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md) for the standalone system and sequence diagrams, data model and trade-offs.


```text
                  HTTPS / REST                     WebSocket /ws?matchId=demo&since=N
  Mobile web UI ────────────────┐                ┌─────────────────────────────┐
                                │                │                             │
                           FastAPI API       Ordered per-client hub            │
                                │                ▲                             │
                                ▼                │                             │
   2.5s simulator ──────► transaction: event + score + prediction settlement ──┘
                                │
                             SQLite WAL
   users / sessions / match state / ball events / predictions / chat / summaries
                                │
                     async LLM commentary enrichments
                     LLM selects grounded factual outputs
```

- **`app/engine.py`**: pure cricket scoring state machine, legal deliveries, innings transitions, targets and prediction buckets.
- **`app/store.py`**: database schema, compressed immutable-delivery payloads, ordered replay, leaderboard history and summaries. Commentary metadata can be enriched without changing the sequence or score.
- **`app/auth.py`**: salted PBKDF2-HMAC-SHA256 passwords, random opaque bearer tokens; only token hashes are stored, with expiry and logout revocation.
- **`app/main.py`**: FastAPI routes, WebSocket replay/fan-out, simulator and atomic prediction/chat data operations.
- **`app/ai.py`**: optional real LLM adapter, selected validated fact/phrase IDs, defensive fallback, moderation and summaries.
- **`static/`**: original responsive client, scorecard, ball-by-ball feed, predictions, leaderboard, chat, voice input and offline app shell/last score.
- **`tests/`**, **`scripts/load_test.py`**: contract tests, state-machine and LLM guardrail tests, real 50-client load and reconnect tests.
- **`Dockerfile`**, **`compose.yaml`**, **`render.yaml`**, **`Procfile`**: deployment options; **`DEPLOYMENT.md`** has detailed instructions.

## Required API contract

All routes are same-origin; POST JSON requests use `Content-Type: application/json`. The `demo` match is public read-only. Authenticated endpoints use `Authorization: Bearer TOKEN`.

| Method | Route | Input / output |
|---|---|---|
| GET | `/api/health` | `{\"status\":\"ok\"}` |
| POST | `/api/auth/signup` | `{email,password,name}` → `{token,user}` (201; role fan) |
| POST | `/api/auth/login` | `{email,password}` → `{token,user}` |
| GET | `/api/matches` | `{matches:[...]}`; demo match includes `score`, `nextPrediction`, `seq` |
| GET | `/api/matches/demo/balls?since=12` | `{balls:[...]}`; every persisted delivery with seq > 12, in sequence order |
| WS | `/ws?matchId=demo&since=12` | JSON events (`type: ball`, monotonically increasing `seq`), ordered catch-up, `ready`, then live events |
| POST | `/api/matches/demo/predictions` | `{innings,over,bucket}`; buckets `0-5`, `6-10`, `11+`; optional `cycle` protects against stale UI |
| GET | `/api/matches/demo/leaderboard` | `{leaderboard:[...]}`; accumulated points |
| POST | `/api/matches/demo/chat` | `{text}`; 201 on success; 422 for blocked abuse; 429 on sixth attempt in 10 seconds; 503 when configured moderation is unavailable |
| POST | `/api/matches/demo/ask` | `{question}` → `{answer,source,asOfSeq}` |
| POST | `/api/matches/demo/simulate` | Admin bearer token only; advances one delivery |

Extra APIs: `/api/matches/demo`, `/recent?limit=35`, `/predictions` (GET, own predictions), `/chat` (GET, recent messages), `/summaries`, `/api/auth/me`, `/api/auth/logout`, `/api/status`.

Example prediction (read `nextPrediction` first):

```json
{"innings":1,"over":2,"bucket":"6-10"}
```

Innings and overs are 1-based. An over is locked on its **first delivery**, whether legal or illegal. At the last over of an innings, fans may predict the next innings/match's opening over. Exact bucket = 10 points, adjacent bucket = 3, otherwise 0. Incomplete final overs are settled with their actual scored runs; predictions for never-started overs become void. Leaderboard points aggregate across demo match cycles. Duplicate rows are prohibited by the database uniqueness constraint, not just browser controls.

### WebSocket delivery shape

A delivery includes `type`, `seq`, `cycle`, `innings`, `over`, `ball`, `runs`, `batRuns`, `extras`, `legal`, `wicket`, `outcome`, `batsman`, `timestamp`, `commentary`, `commentarySource`, and `score` (snapshot after delivery). `type: commentary` updates just the commentary for an existing seq; `type: leaderboard`, `chat` and `summary` provide other realtime updates. `type: ready` marks the replay boundary. A fan should persist the last successfully applied seq and reconnect with it. The browser also detects gaps and reconnects. The JSON replay API streams in chunks to avoid loading a long event log into memory at once.

### AI design and safety

1. The simulator commits a ball, state and settlement, then immediately emits the ball. A valid local one-line commentary exists at commit time.
2. If an LLM is configured, asynchronous enrichment selects a correct commentary template for the nine possible abstract delivery outcomes. The template choice uses only the outcome, runs, legality and wicket facts; the actual player name is inserted from the current ball. SQLite persists model-validated template IDs, so subsequent matching balls and restarts reuse the selection (marked `llm cached`); new successful responses are marked `llm`. Fallback or invalid choices are never cached. The rendered phrase is stored and broadcast as a commentary update. Feed latency does not depend on the provider.
3. Ask the match calculates facts from a captured state and only gives the LLM a list of allowable factual answers; the returned choice ID is validated. The browser displays the exact persisted-data-derived answer and `asOfSeq` for transparency. Unsupported requests are refused. The LLM cannot output raw unvalidated statistics.
4. Chat first checks basic abuse patterns and a database-backed sliding attempt limit; the model then classifies remaining messages. The configured model failing/unavailable does not permit unmoderated messages: it returns 503 without storing or broadcasting the message. Actual abuse returns 422. The no-key fallback has a limited local abuse filter and is not equivalent to model moderation.
5. At innings end the app stores three calculated highlights; the configured model chooses their ordering for one of three abstract innings contexts. Only the ordering is cached, never the numbers or player names.

### AI request budgets and troubleshooting

- At a 2.5-second ball interval, naïvely calling the model for every ball could make 34,560 commentary requests a day, before questions, summaries or chat.
- The adapter lazily warms up to nine delivery template IDs plus three summary-context ordering IDs per model and prompt version, with an upper bound of 256 stored choices per provider/model. Repeated abstract inputs and candidate templates use the persisted selection, so new deliveries do not require new requests simply because a player or innings changes. Each provider attempt is reserved in SQLite before HTTP, and the rolling request ledger and cooldown survive restarts on the same disk. Defaults of 5 requests/minute and 80 per rolling 24 hours leave headroom below the candidate's confirmed 10/minute and 100/day Groq limits. Background work stops attempting uncached variants at 60% of either cap. The ledger is local to one database/provider/model, not an organization-wide token/spending limit; other clients and upstream token quotas can still cause HTTP 429.
- A 429 response triggers a shared cooldown respecting numeric Retry-After. The cooldown deadline is persisted. Other connection/provider errors receive short cooldowns. The timeout covers both queue wait and API call, so live scoring never waits for AI.
- `GET /api/status` includes `aiProvider` counters (requests, valid responses, failures, skipped, cacheHits, cooldownSeconds, lastError, lastByPurpose, current minute usage, persistent-budget flag, cache strategy and background thresholds), without returning API keys or raw provider errors. A configured key alone is not proof of model operation. For Groq GPT-OSS 20B/120B, the adapter requests a strict JSON object with one enumerated choice ID, reports `outputFormat: strict_json_schema`, validates the response locally and rejects truncated, refused or invalid results. Other providers retain exact-ID output for compatibility. See [Groq Structured Outputs](https://console.groq.com/docs/structured-outputs).
- With the provider unavailable or the budget exhausted, new commentary and supported questions use the clearly labeled fallback; cached valid commentary may still be used. Chat with a configured provider fails closed. Summaries still have calculated local highlights. A genuine provider must be configured and working for mandatory AI scoring.
- Run `python scripts/smoke_test.py --url http://127.0.0.1:8000 --require-llm` to test real model-selected answers/commentary and model-mediated safe chat before deploying.

## Verification

```sh
python -m unittest discover -s tests -v
python scripts/ai_budget_test.py
node --check static/app.js
node --check static/sw.js
```

While a dedicated server is running, use:

```sh
python scripts/load_test.py --url http://127.0.0.1:8000 --clients 50 --balls 3
```

See `TEST_RESULTS.md` and `DAY3_TEST_RESULTS.md` for actual observed test results; rerun the load test against the deployed URL before submission. The `scripts/load_test.py` harness opens actual simultaneous WebSockets, verifies 150 deliveries, common sequences, under-one-second local latency, and ordered reconnection replay.

## Feature status (local implementation only)

| Brief requirement | Status |
|---|---|
| M1 Authentication and roles | Implemented; tests passed |
| M2 Live scoring/feed | Implemented; tests passed |
| M3 Realtime delivery, missed-ball replay | Implemented; real local 50-client test passed |
| M4 Over predictions and leaderboard | Implemented; tests passed |
| M5 Fan chat | Implemented; local moderation and rate-limit tests passed. A configured LLM is needed for real model moderation. |
| M6 AI commentary and Q&A | Integrated with validated output, persistent template cache and safe fallback; candidate showed a passing local strict Groq smoke test on Day 3; updated public retest remains pending |
| M7 Product quality | Responsive UI and accessibility basics implemented; browser visual QA outstanding |
| G1 Two-instance Redis scaling | Not implemented; scale-up design in ARCHITECTURE.md |
| G2 Innings summaries | Implemented; optional LLM enrichment requires provider |
| Bonus PWA / voice | Implemented; browser/device capability and offline behavior need real-browser testing |
| Bonus wicket notifications | Local foreground alerts only; server push not implemented |

## AI usage log

Development used ChatGPT with substantial assistance for architecture, code, testing, deployment and documentation. The runtime LLM adapter uses a real external provider only if configured, otherwise a labeled local fallback. See [AI_USAGE.md](AI_USAGE.md) for detailed development and runtime usage, verified checks and remaining limitations. The candidate must review the code and add only genuine personal verification and improvement entries.

## Scope and known limitations

- A single always-on process is intentional for Build level. Use **exactly one worker/replica** with SQLite. The optional Redis 2-instance fan-out is not implemented or claimed. See the walkthrough for a concrete production scale-up design.
- This is a simplified short-format simulator. No-ball free hits, detailed dismissal types, complex extras and real-world scoring laws outside the simulated outcomes are not modeled. Legal-ball counts, runs, extras, wickets, score and run rate for modeled deliveries are tested.
- Browser notification support is a local wicket alert while the page is open, not server push. PWA shell and saved scorecard are implemented; voice recognition availability depends on the browser. Visual browser QA could not be run in the build environment because Chromium was unavailable.
- The assistant tested mocked provider responses; the candidate observed genuine Groq responses and repeated HTTP 429 on Day 2, then showed a successful local strict Groq smoke test on Day 3. A fresh public strict smoke test after Day 4 is still required. The free account cannot provide unlimited interactive AI; when exhausted, cached commentary remains available, supported questions fall back, and configured moderation returns 503 rather than exposing unmoderated messages.
- Persistent storage and replay are unbounded by design to satisfy “every missed ball”. Monitor disk usage and reserve sufficient space. Compression reduces the event log; backups and retention for production belong to an ops plan. Large historical replay requests may still be large.
- The candidate has pushed the project to their existing competition GitHub repository and reported that the Azure HTTPS site works. Retest the updated revision publicly before submission; do not submit a localhost URL.

For a step-by-step deployment use `DEPLOYMENT.md`. For the assessment walkthrough, read `WALKTHROUGH.md`. Review and personally verify your code and explain accurately where AI assisted.

## Day 4 quality and production checks

See [DAY4_QA.md](DAY4_QA.md) for the mobile/keyboard/reconnect improvements, public request guards, 34-test suite, client regression checks, local 50-client measurement and candidate acceptance checklist. The candidate reported successful Day 3 Azure HTTPS deployment at https://krikbuzz-live-ujjwal.indiasouthcentral.cloudapp.azure.com; the Day 4 public retest is still required.

## Final Deployment

- Live Application:
  https://krikbuzz-live-ujjwal.indiasouthcentral.cloudapp.azure.com

- GitHub Repository:
  https://github.com/ujjwalg2611/krikbuzz-live

- Hosting: Microsoft Azure for Students
- Backend: FastAPI and Python
- Database: SQLite
- Real-time Communication: WebSockets
- Reverse Proxy and HTTPS: Caddy
- Process Management: systemd
- AI Provider: Groq
- AI Model: openai/gpt-oss-20b

## Final Verification Summary

| Test | Observed local result |
|---|---|
| Python unit and integration tests | 34/34 Passed |
| JavaScript syntax validation | Passed |
| 5,000-event replay regression | Passed |
| 50-client local WebSocket testing | Passed |
| Persistent AI cache benchmark | Passed |
| Real local LLM smoke testing | Passed |
| AI quota management | Implemented and tested |

Public deployment verification results are documented
in FINAL_SUBMISSION.md.

## Submission Documentation

- [Architecture](ARCHITECTURE.md)
- [AI Usage and Transparency](AI_USAGE.md)
- [Deployment Guide](DEPLOYMENT.md)
- [Quality Assurance](DAY4_QA.md)
- [Final Submission](FINAL_SUBMISSION.md)
- [Technical Walkthrough](FINAL_WALKTHROUGH.md)