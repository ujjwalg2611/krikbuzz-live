# AI usage log — development and runtime

## Development (22 December 2026)

ChatGPT was used for implementation support throughout the initial project build. The project was generated with substantial AI assistance; the candidate must review and understand it before certifying the submission. The initial commits were made on 22 December, not spread over different days.

| Area | AI assistance | Verification and limitations |
|---|---|---|
| Architecture and scoring engine | Suggested single-process event-log design and implemented a simplified five-over state machine. | Unit tests check illegal deliveries, legal-ball count, transitions, chase, monotonic sequences and points. |
| API, auth, prediction and chat | Generated FastAPI routes, password hashing, token handling, transactional constraints and moderation flow. | Tests exercised signup, login, authorization, revocation, lock/duplicate prevention, scoring, abuse, rate limit and chat. Full public security audit not performed. |
| Realtime feed | Implemented per-client queues, durable replay and sequence-boundary catch-up. | Real local load test: 50 simultaneous sockets, 150 expected deliveries, all received; ordered reconnect replay. Public-network performance not yet measured. |
| Frontend | Generated mobile-first scorecard, tabs, prediction interaction, chat, Ask and PWA files. | JavaScript syntax and served assets checked; visual browser QA could not run because Chromium was missing. |
| Runtime LLM adapter | Generated closed-choice prompts, factual answer extraction, output validation and failure handling. | Tests use mocked provider responses; no live provider credentials were available. |
| Deployment and documentation | Generated Docker, Render blueprint, test scripts, README, architecture, walkthrough and submission template. | Host/account access, paid plan choice, real LLM credentials and public uptime remain the candidate's responsibility. |
| Refinement | Adjusted handling of proxy environments, commentary-source labels, event compression and streaming replay; enhanced submission documentation. | Tests rerun locally after implementation changes. |

## Day 2 — 23 December 2026: AI reliability update

AI assistance was used to check current provider documentation, migrate the suggested model to GPT-OSS 20B, implement compatible reasoning-token settings, exact-input commentary caching, rolling request caps, provider cooldown and sanitized counters. Five additional automated tests check payload shape, cache correctness, rate-limit backoff, budget enforcement, invalid output handling and non-blocking delivery. The update restores ARCHITECTURE.md and AI_USAGE.md and provides an end-to-end smoke test. Local tests use mocked provider responses; no claim is made that a real provider key was used by the assistant. The candidate should run the real-provider smoke test and record the actual outcome below, never commit credentials, and review the implementation before certifying it.

## Day 2 follow-up — interactive AI capacity

The candidate reported genuine real-provider status and Q&A output, followed by a strict smoke-test failure on clean chat. ChatGPT reviewed the actual adapter and added interactive quota headroom, separate concurrency pools, task-level status diagnostics and a distinct HTTP 503 response for unavailable moderation. No abuse guardrail was removed. Three new tests and a complete mock-provider smoke test passed locally. The candidate must rerun with the real provider and personally review the changes; reserved app capacity cannot guarantee provider availability.

## Day 2 follow-up — schema-constrained provider output

The candidate reran the real smoke test after the quota fix. The moderation-specific diagnostic was `invalid_model_choice`, with six requests, five valid responses, one failure, zero skipped and zero cooldown. This indicates invalid output rather than the application quota. ChatGPT consulted [Groq Structured Outputs](https://console.groq.com/docs/structured-outputs), then implemented strict JSON-schema choices for the supported GPT-OSS models on Groq, with local shape/membership/completion validation and legacy interoperability. The actual invalid response body was intentionally not logged; its exact contents are unknown. Updated unit tests and a local mock-provider smoke test exercise the schema path. The real Groq retest remains the candidate's responsibility.

## Day 3 — 24 December 2026: persistent AI optimisation

The candidate's Groq dashboard confirmed 10 requests/minute, 100/day, 8K tokens/minute and 200K/day for GPT-OSS 20B. ChatGPT redesigned the commentary cache around the nine finite abstract delivery outcomes and three summary contexts, rendering current player names and statistics in code. The validated template IDs, rolling request reservations and cooldown deadlines now survive process restarts in SQLite. The default caps are 5/minute and 80/day. Automated tests verify persistence, accurate fresh facts, concurrency deduplication, strict output and quota enforcement. The benchmark and strict smoke use mocked responses; this does not imply an unlimited real provider or a verified public deployment. See DAY3_TEST_RESULTS.md. The candidate should record their actual Windows tests, real-provider smoke and hosted URL once verified.

## Runtime

The app optionally sends delivery facts, computed match answers, chat text and computed highlights to the configured LLM provider for the constrained tasks described in ARCHITECTURE.md. It never sends user credentials or bearer tokens to the model. The model is not the source of truth for cricket statistics, which are determined by the scoring engine.

A real provider key is required to demonstrate the actual model-assisted features on the live link. Without it, the README and UI explicitly label the local deterministic fallback; this is not evidence of real LLM operation.

## Candidate review log (add genuine entries during the remaining days)

Record the actual date, exact file/change, any AI assistance, how you personally verified it and the resulting commit SHA. For example, add entries only when you complete a real test, bug fix or improvement.

| Actual date | Change made / AI tool used | Candidate's verification | Commit SHA |
|---|---|---|---|
| | | | |

Do not backdate commits, manufacture verification, or claim that you wrote the implementation without AI help. Review the actual code and explain its design and limitations during the interview.

## Day 4 — 25 December 2026: quality review

ChatGPT inspected the existing FastAPI and browser client, implemented bounded request guards and replay rendering improvements, added mobile navigation and keyboard accessibility, and wrote regression checks. The assistant observed 34 passing Python tests, Node checks, 150 local WebSocket deliveries and the existing mock AI benchmark. The browser executable was unavailable, so real viewport, keyboard, PWA and live Azure retesting must be performed by the candidate; see DAY4_QA.md. No actual provider calls or production changes were made by the assistant.

## Day 5 — Final documentation and submission preparation

### AI tools used
- ChatGPT: Development assistance, code review, debugging,
  automated testing, documentation and deployment guidance.
- Groq Cloud: Runtime LLM inference.
- Model: openai/gpt-oss-20b.

### Final improvements
- Prepared final submission documentation.
- Added a read-only deployment verification script.
- Reviewed project architecture and API contracts.
- Consolidated automated testing evidence.
- Prepared the technical demonstration and interview guide.

### AI optimisation
- Persistent commentary-template caching.
- Strict structured output validation.
- Grounded cricket question answering.
- AI-assisted fan chat moderation.
- Persistent request-budget management.
- Local request caps of 5 requests per minute and 80 per day.
- Graceful fallback during provider unavailability.

### Verification
Assistant-side testing confirmed 34 passing Python tests,
JavaScript syntax validation and a 5,000-event replay test.

The mocked AI cache benchmark demonstrated 1,033 cache
hits with no additional provider calls after warm-up.

The candidate configured the Groq integration, tested the
real provider locally and deployed the application on Azure.

### Transparency
ChatGPT substantially assisted with implementation,
optimisation, debugging, testing and documentation.
The runtime LLM operates within validated constraints.
All cricket statistics are calculated by the application,
rather than generated freely by the language model.
