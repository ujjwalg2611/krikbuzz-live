# Final technical walkthrough — 18-minute rehearsal

Read this alongside WALKTHROUGH.md and the implementation, not as a memorized
script. AI assistance is allowed in the competition; describe it accurately.
The candidate reported a working Azure URL and a successful local real-provider
strict smoke on Day 3. Day 4 public results and browser verification must be
backed by the candidate's own evidence. Do not claim unobserved hosted results.

## Practical demo and time budget

Spend roughly half the demo on AI design, reliability, and your own review of
AI-assisted code, with the remainder on the application and system design.

| Time | Live demo and code | Key explanation |
|---|---|---|
| 0–2 min | Open live site without login; two tabs; signup as a fan | Original T5 simulation (not external sports data). Score and seq update every ~2.5s. |
| 2–4 min | DevTools Network > WS; reconnect one tab; app/main.py, app/store.py | Subscribe, high-water mark, replay in order, ready, then queued live data. |
| 4–6 min | Predict upcoming over; leaderboard and code in app/engine.py | 10/3/0 scoring, lock on first delivery including illegal balls, SQL uniqueness, transaction. |
| 6–8 min | app/auth.py, chat and mobile layout | Salted password hash, hashed bearer tokens, role checks, 5 chat attempts per 10s, bounded UI, keyboard and reconnect. |
| 8–11 min | Ask top scorer and show scorecard; app/ai.py | Facts are computed from captured match state. LLM returns an enumerated fact ID, not invented stats. Show source and asOfSeq. |
| 11–14 min | Commentary, /api/status, Day 3 cache benchmark | Validated template IDs; live ball broadcast never waits on AI. Persisted cache, quota ledger and cooldown; 5/min and 80/rolling day. |
| 14–16 min | Explain moderation and model-error tests | Model classifies allowed chat; deterministic abuse gate; 503 if configured moderation unavailable. Explain 404, 429 and invalid_model_choice fixes. |
| 16–18 min | Git log, evidence records, deployment and limitations | Actual results; show where ChatGPT assisted, what you personally tested and understood. Proposed Redis/Postgres scale-out; no server push. |

Prepare one disposable fan account and open the code files **before** the demo;
never screen-share credentials, API keys, private SSH keys, or bearer tokens.
Check provider status once. Avoid repeatedly calling Q&A/chat on a limited Groq
account; the read-only preflight can be repeated without direct model requests.
If quota is unavailable in the demo, show previously captured genuine results,
explain the truthful fallback, and don't pretend a mock result is live.

## Questions to practice in your own words

**Why use SQLite and one worker?** It is sufficient for this single-instance
prototype, gives transactional updates and persists replay across restarts.
Multiple independent simulators would generate conflicting events; production
needs a single writer, shared durable event log and fan-out broker.

**How can a reconnecting user avoid missing deliveries?** The hub subscribes
before taking the high-water snapshot; sends stored deliveries up to it, emits
ready, then drains the queue. The client detects sequence gaps, discards
duplicates, and reconnects from its last applied seq. Slow clients disconnect
and replay rather than accumulating an unlimited queue.

**What if the first ball is a wide?** It scores an extra, doesn't increase legal
ball count, but starts and locks that over. The server enforces the deadline
inside a transaction and the uniqueness constraint rejects duplicates. Exact
bucket gets 10, adjacent 3, otherwise 0.

**What exactly does the AI do?** It chooses a valid commentary or summary ordering
ID, selects a calculated fact for Q&A, and classifies safe/unsafe chat. Strict
schema choices are requested for the configured Groq GPT-OSS model; output is
validated again locally. It doesn't author the score, predict real match outcomes,
or make up player statistics.

**How did you reduce API requests?** At 2.5 seconds per ball, naive commentary
would need 34,560 requests/day. Nine delivery shapes plus three summary contexts
warm the persisted cache, reusing validated IDs while rendering fresh player
names and numbers. The mocked benchmark warmed 12 choices, then had 1,033 cache
hits for 1,000 deliveries and 33 summaries with zero further calls. That benchmark
is not real-provider throughput or token usage. Interactive Q&A and moderation
still need fresh requests; real upstream token/rate limits can be tighter.

**Why not let chat through during a provider outage?** Unmoderated text could be
published. With a configured provider, unknown classification returns 503 and
is not stored or broadcast; known abuse returns 422. No-key local fallback is
explicitly not equivalent to LLM moderation.

**How did AI help development, and what did you do yourself?** ChatGPT assisted
substantially with architecture, code, tests, bug fixes, documentation and
deployment instructions. The candidate configured and tested the real Groq
integration and Azure host, pushed commits, and must describe only personal
review/testing that actually occurred. Refer to AI_USAGE.md and the candidate's
verification records, including failures and subsequent passes.

**How would this scale?** Separate the simulator from workers; commit each event
to PostgreSQL with a monotonic sequence and transactional outbox, distribute
events through Redis to multiple WebSocket hubs and replay gaps from the durable
log. Add rate limiting, metrics, backups, retention policy, and load tests at
each realistic scale. This is design work, not a completed two-instance demo.

**What's still incomplete?** No Redis multi-instance deployment or true
background push; foreground wicket alerts and browser-dependent voice and PWA
features are implemented. Free LLM quota constrains fresh interactive calls.
The cricket model simplifies some real rules. Do not claim security audit,
unlimited scalability or perfect real-world coverage.

## AI transparency and final review

Open these files and trace one successful and one failing scenario:
- app/engine.py: legality, score, over settlement and bucket points.
- app/store.py: transactions, persistent schema, sequenced replay and AI ledger.
- app/main.py: simulator, fan-out, WebSocket replay, auth and request handling.
- app/ai.py: grounding, validated choices, caching, cooldowns and moderation.
- app/auth.py and app/limits.py: credentials, sessions, authorization and rate limits.
- static/app.js: ordered replay, ready barrier, reconnection and bounded UI.
- tests/test_project.py and tests/test_day4.py: regression coverage.
- AI_USAGE.md: development assistance, runtime model usage and limitations.

Be ready to explain a small function without AI. If asked to change code,
describe the intended behavior and add a test before modifying it.

## Suggested honest project introduction

"Krikbuzz Live is a real-time simulated cricket match centre built for the
competition. I used FastAPI, SQLite and native WebSockets to deliver ordered
ball updates, predictions and fan interaction. With substantial ChatGPT
assistance during development, I integrated a constrained Groq LLM and worked
through the real provider and deployment problems. The score stays deterministic,
and the AI selects grounded content without delaying the live feed."

Adapt this to your actual work. Do not imply that you wrote the entire
implementation manually or personally executed the assistant-side tests.
