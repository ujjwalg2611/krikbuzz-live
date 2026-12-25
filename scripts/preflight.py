"""Read-only release check: no signup, chat, Q&A, or admin requests.

Checks real HTTP and WebSocket traffic. A configured provider and its counters
are diagnostic only, NOT evidence of a fresh successful LLM call.
"""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx
import websockets


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_replay(sequences, cursor, high):
    require(isinstance(high, int) and high >= cursor, "Invalid replay high-water mark")
    require(sequences == list(range(cursor + 1, high + 1)), "Missing, duplicate or unordered replay")


async def check(base, expect_llm=False):
    parsed = urlsplit(base)
    require(parsed.scheme in ("http", "https") and parsed.hostname and
            not parsed.username and not parsed.password and not parsed.query and
            not parsed.fragment and parsed.path in ("", "/"),
            "Supply the complete website origin, e.g. https://example.com")
    base = base.rstrip("/")
    checks = []
    async with httpx.AsyncClient(base_url=base, timeout=15, trust_env=False) as client:
        async def get(path):
            response = await client.get(path)
            response.raise_for_status()
            return response

        home = await get("/")
        require("Krikbuzz Live" in home.text, "Unexpected homepage")
        require((await get("/api/health")).json() == {"status": "ok"}, "Health check failed")
        checks.append("public match centre + health")

        status = await get("/api/status")
        require("no-store" in status.headers.get("cache-control", "").lower(), "API cache-control missing")
        require(status.headers.get("x-content-type-options") == "nosniff", "nosniff missing")
        require(status.headers.get("x-frame-options") == "DENY", "frame protection missing")
        require(status.headers.get("referrer-policy") == "no-referrer", "referrer protection missing")
        checks.append("Day 4 API response headers")

        match = (await get("/api/matches/demo")).json()
        start = match["seq"]
        require(match["id"] == "demo" and match["simulated"] is True and
                isinstance(start, int) and start >= 0 and "score" in match,
                "Invalid demo snapshot")
        matches = (await get("/api/matches")).json()["matches"]
        require(any(m["id"] == "demo" for m in matches), "Demo missing from match list")
        checks.append("match API")

        cursor = max(0, start - 2)
        balls = (await get(f"/api/matches/demo/balls?since={cursor}")).json()["balls"]
        seqs = [b["seq"] for b in balls]
        if seqs:
            check_replay(seqs, cursor, seqs[-1])
        require(start == cursor or (seqs and seqs[-1] >= start), "REST replay ended too early")
        checks.append("ordered bounded REST replay")

        wsbase = ("wss" if parsed.scheme == "https" else "ws") + "://" + parsed.netloc
        # One connection, two prior deliveries plus whatever arrives during setup.
        async with websockets.connect(
            wsbase + f"/ws?matchId=demo&since={cursor}", proxy=None, open_timeout=15
        ) as ws:
            replay = []
            async with asyncio.timeout(20):
                while True:
                    event = json.loads(await ws.recv())
                    if event["type"] == "ball":
                        replay.append(event["seq"])
                    elif event["type"] == "ready":
                        high = event["seq"]
                        break
                require(high >= start, "WebSocket high-water mark regressed")
                check_replay(replay, cursor, high)
                checks.append("WebSocket ordered replay + ready barrier")
                live = []
                while len(live) < 2:
                    event = json.loads(await ws.recv())
                    if event["type"] == "ball":
                        expected = high + len(live) + 1
                        require(event["seq"] == expected, "Live delivery sequence gap or duplicate")
                        live.append(event["seq"])
                checks.append("two consecutive live WebSocket balls")

        provider_status = status.json()
        provider = provider_status["aiProvider"]
        configured = provider_status["aiMode"] == "llm"
        if expect_llm:
            require(configured, "Real LLM not configured on this server")
        info = {key: provider.get(key) for key in (
            "model", "outputFormat", "validResponses", "cacheHits", "cooldownSeconds",
            "requestsInLastMinute", "requestsInLast24Hours", "maxRequestsPerMinute",
            "maxRequestsPerDay", "budgetPersistent"
        )}
    return {
        "checkedAtUTC": datetime.now(timezone.utc).isoformat(),
        "url": base, "checks": checks, "restReplay": seqs,
        "wsReplay": replay, "liveSequences": live,
        "llmConfigured": configured, "aiProvider": info,
        "note": "Read-only; no fresh LLM call. Counters do not prove a fresh provider response.",
        "passed": True
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--expect-llm-configured", action="store_true")
    args = parser.parse_args()
    try:
        result = asyncio.run(check(args.url, args.expect_llm_configured))
    except (RuntimeError, ValueError, KeyError, TypeError, httpx.HTTPError,
            websockets.WebSocketException, TimeoutError) as exc:
        print(json.dumps({"passed": False, "error": str(exc) or type(exc).__name__}, indent=2))
        raise SystemExit(1)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
