# Actual local verification results

Date: 22 December 2026 (build window). Tests ran against the local Python/FastAPI implementation; they do not represent hosted performance.

| Check | Result |
|---|---|
| Engine tests: legal balls, extras, rate, over transitions, scoring and looping | Passed |
| API contract, role enforcement and token revocation | Passed |
| Prediction uniqueness, lock and scoring | Passed |
| Chat fan-out, abuse and sliding rate limit | Passed |
| Grounded questions and refusal | Passed |
| WebSocket sequence and replay | Passed |
| Persistence across DB connections | Passed |
| LLM simulated-provider choice validation and guardrails | Passed (mock provider, not live API) |
| Python test suite | 13 passed |
| JS syntax | Passed |
| HTTP app shell, CSS, JS, service worker, manifest and health/matches/replay routes | HTTP 200 |
| 50 concurrent WebSocket clients × 3 balls | 150 deliveries, same sequences, under 1 second |
| Measured local max / mean delivery latency | 9.19 ms / 5.19 ms (final retest; first test 12.73 ms / 7.67 ms) |
| Reconnected client | Replayed missed seq 5 and 6 in order |
| Real LLM provider end-to-end | Not executed; key/model and external provider access required |
| Visual desktop/mobile browser tests | Not executed; environment Chromium executable missing |
| Public deployment, real external load/uptime | Not executed; hosting account required |

The test fixture ran on loopback; the numbers are not a hosted performance promise. Rerun the tests against your own actual public URL before submission. The load harness rejects any missed/reordered ball or observed delay exceeding one second. A non-blocking model path was tested using constrained/mock responses, not a paid or external model call.

## Submission-checklist revision

- All 13 automated tests rerun: passed.
- Local public-URL smoke test with a running simulator: all seven checks passed (health, public home, new fan signup and login, admin role enforcement, advancing simulator/ordered replay, grounded local question, logout revocation).
- A basic repository-history scan for tracked .env/database files and common API key/private-key patterns found no matches. This is not a comprehensive secret audit; review the full history and use a dedicated scanner before making the repo public.
- Three-line submission text verified at 389 characters, below the 600-character limit.
- Public hosting and real LLM provider verification remain pending; `scripts/smoke_test.py --require-llm` checks real model-selected outcomes once configured.

## Day 2 — 23 December 2026: AI reliability and quota update

- 18/18 automated tests passed, including five new checks covering GPT-OSS request payloads, exact-fact cache hits, 429 cooldown, rolling request caps, invalid output rejection and non-blocking ball delivery.
- Local fallback smoke test: seven checks passed with no provider requests.
- End-to-end **mock HTTP provider** smoke test: nine checks passed, including provider-selected answers/commentary, model-mediated chat and the deterministic abuse gate. Runtime counters showed four valid mocked responses and zero failures. This is not a real Groq call.
- Local 50-client WebSocket retest: all 150 deliveries received; max observed 32.11 ms, mean 15.33 ms, replayed missed sequences 6 and 7. This is loopback performance, not a public-network guarantee.
- JavaScript syntax checks passed.
- Actual Groq provider test: **pending candidate credentials and execution**. Run `scripts/smoke_test.py --require-llm` on the real-configured server and record the observed result rather than reporting a mock response as live-provider evidence.

## Day 2 follow-up — 23 December 2026

- Candidate's reported real-provider status: GPT-OSS 20B, 59 requests, 38 valid responses, 21 failures, 17 skipped, 63 cache hits, no active cooldown at the time of inspection. Direct Q&A returned `source: llm grounded` at sequence 303. These are observed screenshots rather than an independent provider audit.
- First strict real-provider smoke run failed the grounded-Q&A assertion; a later run progressed through Q&A and commentary but failed on a clean chat submission (HTTP 422). The actual provider failure category for that chat was not captured.
- Follow-up fix: reserve background quota headroom and separate concurrency; return 503 instead of 422 for unavailable moderation, and never publish an unmoderated message. Add per-purpose diagnostics; keep original abuse filtering.
- Full automated local suite on the follow-up revision: **21/21 tests passed** (including three new quota/moderation tests).
- Complete strict smoke test using a local mock HTTP provider: **9/9 checks passed**, with four valid provider responses, zero failures, and zero skipped. This is not a real Groq call.
- Strict smoke test on the real-configured server after the follow-up: **pending**. Record the actual result before claiming complete real-provider verification.

## Day 2 follow-up — strict schema output

- Candidate's real-provider retest: grounded Q&A and commentary passed; safe chat failed with HTTP 503. The per-purpose moderation diagnostic was `invalid_model_choice` (6 requests, 5 valid responses, 1 failure, 0 skipped, no cooldown). The actual returned content is unknown. This is not a rate-limit failure.
- Fix: request a strict, one-field JSON schema for Groq GPT-OSS 20B/120B, with exact ID membership enforced independently and explicit truncated/refused response handling. No permissive fallback is used for configured moderation.
- Local automated suite: **23/23 passed on rerun**. The initial run had one WebSocket TestClient cancellation at teardown in an existing chat test; the second run completed all tests. No claim is made that the intermittent teardown issue has been eliminated.
- Strict schema mock HTTP provider smoke test: **9/9 checks passed**, 4 valid responses, 0 failures, 0 skipped. This fixture explicitly enables the schema on a loopback provider; production Groq model/host selection is tested separately in unit tests. No external Groq call was made by the assistant.
- Real Groq strict smoke test after this change: **pending**.

## Candidate verification - 23 December 2026

- All 23 automated tests passed on Windows.
- Real Groq connectivity and grounded Q&A verified.
- A valid structured AI response was observed.
- Groq repeatedly returned HTTP 429.
- Local request caps adjusted to 5 per minute and 80 per day.
- Complete real-provider smoke test remains pending.
- Verified that .env is excluded from Git.
