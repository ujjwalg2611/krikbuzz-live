# Round 2 — submission form

**Deadline:** Sunday 27 December 2026, 11:59 PM IST. Links lock on submission. Live link must remain active through 31 January 2027.

**GitHub repository URL:** Paste the actual public GitHub URL after pushing your repository.

**Live link:** Paste the actual deployed HTTPS match-centre URL (not localhost, GitHub source code or a ZIP download).

## What you built, in three lines (under 600 characters)

Krikbuzz Live streams simulated cricket ball by ball, with durable replay, predictions, a leaderboard and fan chat.
Built using FastAPI, SQLite, WebSockets and a mobile-first PWA; a constrained LLM selects verified match facts for commentary and Q&A and assists chat moderation.
Next, I would add Redis/PostgreSQL multi-instance fan-out, broader match coverage and true push notifications.

Use the LLM wording only once real provider operation has been verified; otherwise accurately say "LLM integration with a labeled local fallback."

## Checklist before pressing Submit

- [ ] GitHub repo public, created after 21 Dec, with genuine commits spread across the build days.
- [ ] No real secrets in files or Git history. .env.example has only template values.
- [ ] Live link and repo both open in an incognito window without requiring host/repository login.
- [ ] README has setup, test logins, feature status and AI usage log; .env.example exists.
- [ ] ARCHITECTURE.md has diagrams, data model and trade-offs.
- [ ] Required API / WebSocket endpoint names exactly match brief.
- [ ] Actual real provider tested; public smoke/load tests and browser/device verification completed.
- [ ] Reviewed source, understand the code and can accurately explain substantial AI assistance.

Do not check the declaration before you have personally reviewed and understood the implementation. AI assistance is permitted but should be candidly documented. The initial repository contains real commits created on 22 December; the requirement for commits spread across the five days remains outstanding. Make genuine improvements on later dates; never backdate or fabricate commits.
