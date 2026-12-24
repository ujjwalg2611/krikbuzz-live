# Day 3 verification — 24 December 2026

This file supplements TEST\_RESULTS.md without replacing the candidate's earlier verification log.

## Candidate observations from Day 2

* Commit bae1e40 was pushed to the candidate's GitHub main branch.
* Candidate Windows test output showed 23 tests passed and .env ignored.
* Candidate observed real Groq Q\&A (llm grounded), commentary responses and one valid strict JSON-schema response, but the strict end-to-end smoke test did not pass due to moderation output errors followed by HTTP 429.
* Organization limits screenshot confirmed GPT-OSS 20B: 10 RPM, 100 RPD, 8K TPM and 200K TPD. This revision defaults to 5 RPM and 80 rolling daily requests.

## Actual assistant-side tests of Day 3 update

|Check|Result|
|-|-|
|Full automated suite|28/28 passed|
|New tests|5: fresh batter names, fresh summary stats, persisted template/ledger, persisted 429 cooldown, concurrent miss deduplication|
|Local strict smoke test with mock HTTP provider|9/9 passed; 3 valid responses, 0 failures, 0 skipped at smoke completion; 5/min and 80/day settings|
|1,000-ball mock cache benchmark|12 warmup provider calls, 12 cache entries, 1,000 deliveries and 33 innings summaries after database reopen, 1,033 cache hits, 0 additional provider calls, 12 persisted requests|
|Local WebSocket load test|50 clients × 3 deliveries = 150, all ordered; max 16.84 ms, mean 7.47 ms; missed sequences 6 and 7 replayed|

The benchmark uses accelerated mock warmup; production lazily populates choices within its real rate limits. Mock tests do not call Groq. Loopback latency is not proof of public-network performance.

## Remaining checks

* \[ ] Candidate reruns the automated suite and cache benchmark on Windows.
* \[ ] Real Groq strict smoke test passes when account quota allows.
* \[ ] Public HTTPS deployment verified, including WebSockets, persistent disk, always-live simulator and real provider.
* \[ ] Re-run 50-client load test against deployed URL.

No hosting service or paid plan has been created by the assistant. Use genuine test results and commit history before submission. Keep the live site running through 31 January.

\## Public Azure Deployment - 24 December 2026



\- Hosting: Azure Virtual Machine (Azure for Students)

\- Region: India South Central

\- Reverse proxy: Caddy with HTTPS

\- Process manager: systemd

\- Database: Persistent SQLite

\- AI provider: Groq (openai/gpt-oss-20b)



Live URL:

https://krikbuzz-live-ujjwal.indiasouthcentral.cloudapp.azure.com



\### Live Verification



| Test | Result |

|---|---|

| Public health endpoint | Passed |

| Real AI smoke test | Passed |

| 50-client WebSocket test | Passed |

| Total ball deliveries | 150 |

| Maximum latency | ENTER ACTUAL VALUE |

| Mean latency | ENTER ACTUAL VALUE |

| Reconnect replay | Passed |

| Continuous operation after SSH disconnect | Passed |

