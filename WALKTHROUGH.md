# Round 2 technical walkthrough (15–20 minutes)

Use this as a study guide, not a memorized script. The rules allow AI tools but require that you understand every line shipped and explain where and why AI helped. Read the actual source, rerun tests, and make any genuine improvements yourself.

## Suggested 18-minute demonstration

| Time | Show | Explain |
|---|---|---|
| 0–2 min | Live two-tab page | Original demo match, T5 cycles, one ball per 2.5s; no external sports-feed dependency |
| 2–5 min | `engine.py`, `store.py` | legal vs illegal balls, over count, run rate, immutable seq, atomic SQLite transaction |
| 5–9 min | `main.py`, WS trace | snapshot high-water, subscribe before replay, ordered queue, reconnect using seq, slow-client pressure |
| 9–11 min | Predictions and leaderboard | exact/adjacent, uniqueness constraint, over lock on first delivery, settlement in the same transaction |
| 11–13 min | Auth and chat | PBKDF2/password salt, hash of opaque bearer token, fan vs admin, sliding rate limit, moderation |
| 13–16 min | `ai.py`, Ask / ball update | no invented number: compute facts, LLM chooses validated ID; commentary never blocks delivery; show actual provider verified on live deployment |
| 16–18 min | Tests, Git, deployment, limitations | explain 50 client measurements, fallback, changes, scale-up plan and AI assistance |

## Questions to expect

### How does a reconnecting fan receive missed balls without gaps or duplicates?

Every delivery is written using `(match_id, seq)` as the primary key. The simulator increments seq across innings, cycles and persisted restarts. The server subscribes the connection to its event queue and obtains high-water `H` synchronously, before any async replay. It sends all stored balls where `lastSeq < seq <= H`, ordered ascending in bounded batches. All newer events queue during replay. It emits `ready`, then drains the queue; duplicate or stale seqs are skipped. The client updates its last cursor only after applying the ball and reconnects using that cursor. If the client falls behind and its queue overflows, the server closes it for a replay-based recovery instead of exhausting memory. A REST replay endpoint offers the same immutable sequence interval.

### Why aren't LLM requests blocking score updates?

`Runtime.advance()` writes and commits the score and ball, emits it immediately, then schedules `enhance()` as a background coroutine. Commentary enrichment is a separate message with the same seq, never a second delivery. LLM requests have finite timeouts, bounded active concurrency, rolling persisted request limits, persisted shared error cooldowns and validated outcome-template caching. The nine abstract delivery outcomes reuse model-approved wording IDs while the actual current batter is inserted in code. Three summary contexts reuse ordering IDs without reusing numerical statistics. Background commentary is limited to 60% of the rolling quota and two dedicated slots, preserving capacity for questions and moderation. Cached AI selections are honestly labeled, and failures are never cached. A known-safe local line is always available; invalid or unavailable model output falls back rather than stalling WebSockets.

### How do you keep a 100-request/day provider sustainable?

The confirmed account limits are 10/minute and 100/day. The app defaults to 5/minute and 80/day; background work stops making new calls when 60% of a cap is used. Each provider request is recorded before sending HTTP. The SQLite cache holds validated selection IDs keyed by provider/model and prompt shape, and the ledger and 429 retry deadline survive a restart on the persistent disk. After warmup, the background simulator uses no extra calls for already-seen delivery/summary templates. The mock benchmark warmed twelve choices and reused them for 1,000 deliveries and 33 summaries across a database reopen. Interactive Q&A and moderation still require fresh model calls and can exhaust the upstream quota; graceful fallback and fail-closed moderation remain necessary.

### How do you stop AI inventing statistics?

`AI.facts()` computes top scorers, run rates, wickets, target, etc. from a captured stored state. The LLM is only allowed to select a fact ID or UNKNOWN. The app validates the returned ID and sends the precomputed answer, not free-form model text. Commentary likewise selects from ball-only valid phrases. Scores and numbers are never authored by the LLM. The response includes the exact sequence used, so the fan knows which match state the answer represents. The local fallback is limited to known question patterns. Unsupported requests receive a refusal. This trades conversational flexibility for correctness.

### How do you enforce a prediction before the over and stop duplicates?

Read the state inside the same database transaction as the prediction insert. Determine the next available over; a wide or no-ball still starts and locks that over because `overDeliveries` increments even when legal balls do not. Accept only the next target. The unique SQL constraint `(match_id,user_id,cycle,innings,over)` prevents duplicate records. On over completion (or shortened final over), resolve actual bucket and award 10/3/0, then update leaderboard. A new cycle has a new identifier, so repeated demo matches do not collide.

### Why use a single instance? What breaks first at 100,000 fans?

Socket memory, network egress, connection lifecycle, and synchronous serialization dominate fan-out. A SQLite write bottleneck and a single simulator process are not appropriate for horizontal replication. For production: use a dedicated simulator writer; Postgres transactional outbox/event table provides ordered sequence and durable replay; Redis pub/sub distributes each committed event to horizontally scaled WebSocket hubs; each hub maintains its own local subscriptions and replays from the database with a high-water bound. Use load balancer WebSocket support, exchange event IDs rather than big snapshots, separate query service and cache aggregates, enforce per-user usage/budget, rate limits and backpressure. Pub/sub alone is not durable, so reconnect always reads the authoritative event log. Deploy two hubs with shared Postgres and verify both receive each ball before claiming G1. This architecture is proposed, not implemented in this Build-level package.

### What broke during development, and what was fixed?

- Startup failed in the execution environment because the HTTP client tried to use an inherited SOCKS proxy without its Python optional dependency. The model client now uses explicit direct HTTP transport (`trust_env=False`) rather than implicit proxy settings.
- In the candidate's real-provider smoke test on 23 December, Q&A succeeded on a retry but a harmless chat message returned 422. The original moderation path conflated provider unavailability with abuse. The follow-up gives interactive requests reserved quota and separate concurrency, and returns 503 when moderation cannot classify a message, without publishing it. A confirmed moderation rejection still returns 422. The exact original provider failure category was not captured. A later real retest exposed `invalid_model_choice` specifically for moderation, so the Groq GPT-OSS adapter now requests strict JSON-schema choices and independently validates the shape, enum and completion status. The local mock strict smoke test passes, but the real-provider retest of the schema change is pending.
- A mocked invalid model choice could incorrectly be labeled as `llm` even if the selected text fell back. The code now checks membership in the permitted choice IDs for both output and source label.
- A long demo could accumulate large historical data. Event payload compression and bounded HTTP stream batches reduce disk and memory pressure, preserving the required full replay contract.
- A browser QA attempt could not launch Chromium because its executable was unavailable. The visual/interaction test is not signed off; perform it yourself on the actual host.

### How was AI used during this build?

This package was generated with ChatGPT assistance: architecture, data model, backend and frontend scaffolding, implementation, tests, fixes, deployment config and documentation. AI also helped design the runtime integration and guardrails. The local automated results and actual network load measurements were executed by tools, not invented. A real provider key/hosting account and a visual browser run were unavailable. Be candid about this, explain your personal verification and any modifications, and never claim that you wrote or tested something independently if you did not.
