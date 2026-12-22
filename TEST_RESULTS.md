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
