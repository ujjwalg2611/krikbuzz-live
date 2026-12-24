# Krikbuzz Live — architecture

## Goal and boundaries

The Build-level application makes a continuously simulated cricket match available to many fans at once. Every delivery must be durable, orderable and replayable; realtime updates must not depend on the LLM. This document describes the **implemented** single-process architecture, not a claim of multi-instance deployment. The fixture is a simulated five-over exhibition, not an external sports feed.

## System diagram

```mermaid
flowchart LR
    F[Mobile / desktop PWA] <-->|HTTPS REST| A[FastAPI routes]
    F <-->|WebSocket with last seq| H[Per-client queue hub]
    S[2.5-second simulator] --> E[Cricket state engine]
    A -->|Admin advance| E
    E --> T[Atomic delivery and settlement transaction]
    T --> D[(Persistent SQLite WAL)]
    T -->|Commit first, then emit ball| H
    A <-->|Auth, snapshots, replay, predictions, chat| D
    D -->|Read stored state| Q[Grounded Ask the Match]
    A --> Q
    Q <-->|Validated choice IDs| L[Optional external LLM]
    T -->|Background commentary task| C[Commentary / highlights]
    C <-->|Validated choice IDs| L
    C -->|Enriched metadata| D
    C -->|Commentary update| H
    A -->|Rate limit and classify chat| L
```

One Uvicorn worker runs the simulator and hub together. All clients share a match sequence and database. Static assets and API are served from the same origin, with service worker caching of the shell and the client's last score for offline viewing.

## Data model

| Table | Primary key or unique identity | Purpose |
|---|---|---|
| `matches` | `id` | Serialized authoritative cricket state including innings, score, target, cycle and seq |
| `balls` | `(match_id, seq)` | Compressed delivery JSON and score snapshot; commentary metadata may be enriched without changing scores or seq |
| `users` | `id`; unique email | Name, salted password hash and role (fan / admin) |
| `sessions` | `token_hash` | Revocable bearer-session hash, user ID, expiry |
| `predictions` | `id`; unique `(match_id, user_id, cycle, innings, over)` | Run bucket, status, actual bucket and awarded points |
| `chat` | `id` | Moderated messages, match, sender and timestamp |
| `chat_attempts` | Indexed `(user_id, match_id, created)` | Sliding 5-attempts-in-10-seconds limit |
| `summaries` | `(match_id, cycle, innings)` | Three factual highlights per ended innings |
| `ai_requests` | Indexed `(scope, requested)` | Timestamp for each reserved provider attempt; 24-hour pruning |
| `ai_cooldowns` | `scope` | Persisted provider retry deadline |
| `ai_choices` | `(scope, cache_key)` | Versioned template selection ID, not a cached score or fan message |

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : authenticates
    USERS ||--o{ PREDICTIONS : places
    USERS ||--o{ CHAT : sends
    MATCHES ||--o{ BALLS : records
    MATCHES ||--o{ PREDICTIONS : settles
    MATCHES ||--o{ CHAT : displays
    MATCHES ||--o{ SUMMARIES : generates
```

The relationships involving matches are logical associations by match_id; the actual SQLite schema declares foreign keys for sessions, prediction users and chat users. The `demo` ID is validated in every match route.

## Ball delivery and prediction settlement

1. Every simulator tick computes a legal or illegal outcome using the pure scoring engine.
2. An immediate SQLite transaction writes a new monotonically increasing seq, compressed ball payload and updated match state. At over end, it settles pending predictions and stores any innings highlights.
3. Commit precedes fan-out. Each connection receives the same ball event. A database failure rolls back rather than emitting a phantom delivery.
4. Commentary starts with a deterministic factual phrase. An optional asynchronous LLM task later selects a valid alternative, updates the stored ball and emits a separate commentary message referencing the original seq.
5. Ended matches cycle into new matches without resetting the global seq. The cycle number keeps prediction identities separate.

Legal balls alone advance the six-ball over. A wide or no-ball adds extras, does not increment legal-ball count, but locks predictions for that over as its first delivery. The next eligible over is derived from server state. Prediction settlement gives 10/3/0 points for exact/adjacent/other buckets; abandoned predictions for never-started overs become void.

## Race-free WebSocket catch-up

```mermaid
sequenceDiagram
    participant Client
    participant Hub
    participant DB
    participant Simulator
    Client->>Hub: Connect, since=N
    Hub->>Hub: Register queue
    Hub->>DB: Capture high-water H
    Hub->>DB: Fetch N < seq <= H in batches
    par Ordered replay
        DB-->>Hub: Persisted delivery batch
        Hub-->>Client: Replay ball(s)
    and New delivery
        Simulator->>DB: Commit seq H+1
        Simulator->>Hub: Queue new ball
    end
    Hub-->>Client: ready at H
    Hub-->>Client: Queued seq H+1 and onward
```

The queue is registered before the high-water snapshot and before replay yields control. New delivery events wait in the queue while SQLite replay is sent first. Live duplicate sequence numbers are skipped. The client records the last applied seq and detects gaps. The hub caps each queue at 1,024 items; an overloaded connection is closed so that it can recover from durable replay instead of growing memory indefinitely. REST catch-up can stream the full historical interval in bounded batches.

## Authentication, authorization and API

- Signup always creates a fan, ignoring a caller-supplied role. Admin is seeded only with server-side environment variables.
- Passwords use PBKDF2-HMAC-SHA256 with unique salt and 310,000 iterations, and comparisons use constant-time verification.
- Random opaque bearer tokens are stored only as SHA-256 hashes, expire after seven days, and are revocable on logout.
- Simulation endpoint checks admin role on the server; predictions and chat require a valid bearer token.
- Chat checks abuse patterns, enforces attempted-message rate limits in a transaction, then uses model classification when configured. Provider failure fails closed with HTTP 503 rather than publishing unmoderated messages; a moderation rejection returns HTTP 422.
- See README for the exact HTTP and WebSocket route names and request/response shapes.

## Runtime AI guardrails

All match statistics come from stored state and delivery events. The LLM cannot generate a score, execute database operations or call tools; it returns one exact permitted ID, validated by the server.

| Feature | LLM input | Permitted output | Fallback |
|---|---|---|---|
| Commentary | Abstract delivery facts and templates | One valid prepared template ID; actual batter inserted locally | Local factual phrase |
| Ask the match | Question and computed answer candidates | One fact ID or UNKNOWN | Supported local fact or refusal |
| Moderation | Fan message | ALLOW or BLOCK | Configured provider failure blocks; no-key mode uses limited local filtering |
| Innings summary | One of three computed contexts | Valid ordering of freshly computed highlights | Factual stored highlights |

The provider URI, model, key and request-limit settings come from the deployment environment. Four concurrent LLM calls are permitted: two for background work and two for interactive questions/moderation. Background calls have a five-second HTTP timeout and eight-second total deadline; interactive calls have a ten-second HTTP timeout and twelve-second total deadline. The total deadline includes semaphore waiting. New model requests reserve a slot in rolling per-minute and per-24-hour windows before sending. Background requests stop after 60% of either total has been used to reserve capacity for interactive calls. Busy background tasks skip enrichment rather than queue indefinitely. SQLite stores each reservation before sending HTTP and reloads the rolling ledger on startup. The cache stores up to 256 validated abstract template IDs per hashed provider/model scope: nine outcome shapes and three summary contexts are sufficient for the current simulator and prompt version. The cache key hashes the version, task, abstract facts and permitted templates. Both cached choices and retry deadlines survive restarts on the same disk. Concurrent misses for an identical key do not duplicate provider requests. HTTP 429 triggers a shared cooldown respecting numeric Retry-After; errors are categorized without storing credentials or response bodies. LLM errors cannot roll back the scoring transaction. For Groq GPT-OSS 20B/120B, strict JSON Schema constrains decoding to a single required string field, choice, with an enum of known IDs and no extra fields. The server independently checks exact shape, membership and completion status. The provider-specific completion-token ceiling is 1024 to allow reasoning plus final JSON; other providers retain legacy exact-ID responses. Status counters and per-purpose last outcomes are available at /api/status. Runtime counters reset on restart, but rolling reservations, valid template IDs and cooldown deadlines do not. The ledger does not account for other applications or upstream token limits.

## Trade-offs and next steps

| Choice | Reason | Limitation / improvement |
|---|---|---|
| Single FastAPI process and in-memory hub | Small and easy to deploy; ordered commits and fan-out without cross-worker races | Use exactly one worker; future Redis pub/sub plus dedicated simulator leader for multi-instance fan-out |
| SQLite WAL and compressed payloads | Transactional persistence without a separate DB server; compact replay history | Long-running log grows; disk monitoring and backup are required; migrate to PostgreSQL for distributed writes |
| Store score snapshot with each ball | Fast scoreboard and replay reconstruction | Larger records; consider checkpoints and compact event schema at scale |
| Constraint-based LLM, persistent template cache and request ledger | Prevents invented statistics, reduces repeated requests and preserves latency | Fresh interactive requests still consume finite provider quota; exhaustion causes labeled fallback and configured chat fails closed; use a shared budget/metrics store if scaling horizontally |
| PWA caching and voice | Useful mobile/offline experience without native app | Browser capability differences; no background server push yet |
| Simple simulated five-over innings | Produces match transitions and predictions in minutes | Not a complete cricket law simulator; add richer dismissal/extras rules if needed |

## Deployment and verification

Deploy one worker to a host that supports long-running WebSockets, HTTPS, an always-on process and a persistent disk. The provided Render blueprint uses a persistent disk; Docker Compose can run on an existing host. Configure a real LLM provider securely in the host environment. Verify the public link in an incognito window, rerun contract and 50-client tests against the host, and keep the deployment online until 31 January. See DEPLOYMENT and TEST_RESULTS for commands and observed local tests. Public uptime, real provider calls and visual browser QA have not yet been verified.
