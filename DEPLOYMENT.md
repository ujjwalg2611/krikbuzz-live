# Publish the project and obtain the actual submission links

The brief requires both a repository URL and a working public live URL, not a ZIP alone. The supplied fresh repository runs locally and contains a deployment blueprint. Hosting accounts, external GitHub access, and model credentials were not available during this build, so no public URL is claimed.

## 1. Publish the fresh Git history

Extract the archive. Open the terminal within `krikbuzz-live/`. The archive preserves actual Git history (`git log --oneline`). Create a **new, empty** repository on GitHub (no generated README, license or .gitignore) under your account. In the local project:

```sh
git status
git log --oneline
git remote add origin https://github.com/YOUR-USERNAME/krikbuzz-live.git
git push -u origin main
```

If GitHub requires authentication, use its supported account login/token mechanism privately. Do not paste credentials into the repository. Change future commit identity to your own Git config and make genuine reviewed changes in your own name. Do not rewrite the existing history to disguise AI use. Make the repository accessible to the evaluators if required.

If you receive source only without `.git`, clone the included `krikbuzz-live.bundle` using `git clone krikbuzz-live.bundle krikbuzz-live` to preserve actual history.

## 2. Always-on hosting

Use a host with HTTPS/WSS, long-running Python processes, an always-on plan, and persistent storage. Avoid a static HTML host or a sleeping/free web service: the simulator must be active even when nobody is connected. Use a single instance and a persistent disk/volume. Check the provider's current plan costs and limits before committing to a paid plan.

### Option A: Render blueprint (provided)

1. Sign in to [Render](https://dashboard.render.com/) and select **New > Blueprint**, connect your existing GitHub repository and choose the main branch. Review the supplied `render.yaml` and total price before approval: it selects Starter compute and a 5 GB persistent disk. Free web services sleep when idle and cannot attach a persistent disk, so they do not satisfy this always-live SQLite demo. Use an always-on paid plan or an already available always-on server; do not approve charges without checking cost. See [Render free limits](https://render.com/docs/free) and [disk documentation](https://render.com/docs/disks).
2. Set the environment variables listed below (the blueprint prompts for secret values), using the existing Groq URL and model, your key and a unique admin password. Do not commit real values. Keep the request caps 5/80 unless verified account limits justify a change.
3. Stop the local simulator before deploying so it does not compete for the same Groq quota. Deploy. The service uses the platform-provided `PORT` and `/api/health` health check. SQLite persists in `/opt/render/project/data/krikbuzz.sqlite3`.
4. Open the HTTPS URL provided by your host. Verify the home page and the required health route. If the service does not start, check the deployment logs, Python dependency installation, admin password and disk path.

### Option B: Docker on your VPS / another container host

Set `.env`, then from the project root use:

```sh
docker compose up -d --build
docker compose logs -f krikbuzz
```

Configure public HTTPS with your reverse proxy and a valid certificate. Forward `/ws` with WebSocket upgrade headers, preserve requests to `/api`, and keep the service running. Mount the persistent volume at `/data`; do not run two app replicas against a non-shared data file. Use the platform's assigned port and proper network configuration. The included Dockerfile runs one process as an unprivileged user; ensure the mounted data volume is writable by UID 10001. Use a trusted reverse proxy configuration.

## Environment values

| Variable | Value / purpose |
|---|---|
| `DATABASE_PATH` | Host-provided persistent disk path (not ephemeral checkout) |
| `BALL_INTERVAL` | `2.5` seconds; server caps at 3 seconds |
| `ADMIN_EMAIL` | Your private admin account email |
| `ADMIN_PASSWORD` | Unique password, at least 12 characters; not a placeholder |
| `LLM_BASE_URL` | Your chosen OpenAI-compatible provider endpoint |
| `LLM_MODEL` | A currently available chat model, e.g. `openai/gpt-oss-20b` on Groq |
| `LLM_API_KEY` | Set via host secret management, never in Git |
| `LLM_MAX_REQUESTS_PER_MINUTE` | Default 5; set to an account-appropriate cap |
| `LLM_MAX_REQUESTS_PER_DAY` | Default 80 rolling 24h requests, persisted on the same SQLite disk; not an account-wide token or billing limit |

A genuine LLM provider is necessary for M6 and model moderation. Configure provider-side spending and rate limits; the app uses a persistent bounded template selection cache plus a durable rolling request ledger and cooldown. Confirm quotas for always-on operation. Do not run the local simulator and the hosted simulator simultaneously against the same limited provider account. Local and hosted databases have separate ledgers; upstream account limits still apply. The free account is not unlimited for fresh questions/chat, and a live deployment needs actual provider verification. Never share the admin password as public demo credentials. Fans can sign up themselves.

## 3. Production acceptance checklist

- [ ] `https://YOUR-LIVE-HOST/api/health` returns exactly `{ "status": "ok" }`.
- [ ] Home page is publicly accessible on mobile and desktop, without any host-only login.
- [ ] Open 2 tabs: balls update with the same seq. Test disconnect/reconnect and observe missed events.
- [ ] Register a fan, log in, place a prediction and wait until the over is scored. Duplicate/late submissions are rejected.
- [ ] Chat: clean message works realtime, abuse returns 422, sixth attempted message within ten seconds returns 429.
- [ ] Ask `Who is the top scorer?`; answer matches stored scorecard. Ask unrelated question; answer refuses. With an LLM key check the UI's AI mode and that a commentary update has `commentarySource: llm`; check provider usage/logs privately.
- [ ] Run `python scripts/load_test.py --url https://YOUR-LIVE-HOST --clients 50 --balls 3` from your own machine.
- [ ] Leave the app idle for a while and verify the sequence continued. Restart the process and verify persisted game state/history and fan accounts survive.
- [ ] Confirm disk capacity and provider/model quota; keep the service active through **31 January**.

## 4. Submit

The submission portal confirms **Sunday 27 December 2026, 11:59 PM IST**. The links lock when submitted; a single correction opportunity is stated only for inaccessible links. Do not rely on that exception.

- Repository must be public, newly created after 21 Dec, 12 AM, and contain actual commits spread across the build period.
- Verify README.md, .env.example, test login steps, feature status, AI usage log and ARCHITECTURE.md.
- Do not commit secrets, even temporarily. Verify tracked files and Git history. If a real credential ever enters history, rotate it immediately and clean the history before publishing.
- Run the public smoke test with the actual deployed HTTPS URL: `python scripts/smoke_test.py --url https://YOUR-LIVE-HOST --require-llm`.
- Open the GitHub repository and live solution in an incognito browser; verify real provider calls, public accessibility and the 50-client load test. Make genuine commits as you review and improve the project on subsequent days, rather than altering timestamps.
- Keep the actual deployment up through 31 January 2027.

Submit actual repository URL, actual deployed URL, and the three-line description in SUBMISSION.md (limit 600 characters). Mandatory features score only when they work on the live link. The project and AI walkthrough each contribute 50% of the final score. Confirm the declaration only after your personal review and understanding.

## Production deployment

The application is deployed on Azure using Ubuntu,
systemd, Uvicorn with a single worker, Caddy HTTPS
reverse proxy and persistent SQLite storage.

Live URL:
https://krikbuzz-live-ujjwal.indiasouthcentral.cloudapp.azure.com

Azure for Students credits cover eligible infrastructure
consumption. Groq free-tier usage is controlled through
persistent caching and request limits.