"""Run against an actual running app; creates a disposable fan, with no printed credentials."""

import argparse
import json
import secrets
import time
import uuid

import httpx


def main(base: str, require_llm: bool):
    base = base.rstrip("/")
    checks = []
    with httpx.Client(base_url=base, timeout=15, trust_env=False) as client:
        def get(path):
            response = client.get(path)
            response.raise_for_status()
            return response.json()

        if require_llm:
            status = get("/api/status")
            provider = status["aiProvider"]
            assert status["aiMode"] == "llm", "No configured real LLM"
            assert provider["cooldownSeconds"] == 0, (
                f"Provider cooldown active ({provider['cooldownSeconds']} seconds). "
                "Wait for provider recovery; do not restart to reset the budget."
            )
            # Q&A and clean chat each require a fresh model decision. Avoid
            # spending either request when the local quota is already exhausted.
            assert provider["maxRequestsPerMinute"] - provider["requestsInLastMinute"] >= 2, (
                "Fewer than two local requests remain in the rolling minute; wait for recovery."
            )
            assert provider["maxRequestsPerDay"] - provider["requestsInLast24Hours"] >= 2, (
                "Fewer than two local requests remain in the rolling day; wait for recovery."
            )

        assert get("/api/health") == {"status": "ok"}
        checks.append("health")
        assert client.get("/").status_code == 200
        checks.append("public home")
        matches = get("/api/matches")["matches"]
        match = next(m for m in matches if m["id"] == "demo")
        start = match["seq"]
        # Unique local data per run, not an account secret written to the repository.
        credentials = {
            "email": f"smoke-{uuid.uuid4().hex}@example.test",
            "password": secrets.token_urlsafe(24),
        }
        signup = client.post("/api/auth/signup", json={
            **credentials, "name": "Smoke test fan", "role": "admin"
        })
        signup.raise_for_status()
        assert signup.json()["user"]["role"] == "fan"
        login = client.post("/api/auth/login", json=credentials)
        login.raise_for_status()
        token = login.json()["token"]
        bearer = {"Authorization": f"Bearer {token}"}
        me = client.get("/api/auth/me", headers=bearer)
        me.raise_for_status()
        assert me.json()["user"]["role"] == "fan"
        checks.append("signup + login")
        assert client.post("/api/matches/demo/simulate", headers=bearer).status_code == 403
        assert client.post("/api/matches/demo/simulate").status_code == 401
        checks.append("admin-only role enforcement")
        # Verify the always-live simulator advances without calling admin simulation.
        until = time.monotonic() + 8
        while time.monotonic() < until:
            now = get("/api/matches/demo")["seq"]
            if now > start:
                break
            time.sleep(0.25)
        assert now > start, "Simulator did not advance"
        balls = get(f"/api/matches/demo/balls?since={start}")["balls"]
        seqs = [b["seq"] for b in balls]
        assert seqs and seqs == list(range(start + 1, seqs[-1] + 1)), "Replay gap"
        checks.append("always-live simulation + ordered replay")
        answer = client.post("/api/matches/demo/ask", json={"question": "Who is the top scorer?"})
        answer.raise_for_status()
        data = answer.json()
        assert data["answer"] and isinstance(data["asOfSeq"], int)
        if require_llm:
            assert get("/api/status")["aiMode"] == "llm", "No configured real LLM"
            assert data["source"] == "llm grounded", f"Question used {data['source']}; provider status: {get('/api/status')['aiProvider']}"
            # A configured key alone is insufficient. Verify a persisted model-selected line.
            high = get("/api/matches/demo")["seq"]
            until = time.monotonic() + 20
            while time.monotonic() < until:
                recent = get(f"/api/matches/demo/balls?since={max(0, high - 2)}")["balls"]
                if any(b["commentarySource"] in ("llm", "llm cached") for b in recent):
                    break
                time.sleep(1)
            else:
                raise AssertionError("No real model-selected commentary observed")
            checks.append("provider-selected grounded Q&A + commentary")
            clean = client.post("/api/matches/demo/chat", json={"text": "Great batting, go team!"}, headers=bearer)
            assert clean.status_code == 201, (
                f"Safe chat rejected: HTTP {clean.status_code}, {clean.text}; "
                f"provider status: {get('/api/status')['aiProvider']}"
            )
            blocked = client.post("/api/matches/demo/chat", json={"text": "You are an idiot"}, headers=bearer)
            assert blocked.status_code == 422, "Abusive message was not blocked"
            checks.append("model-mediated chat and deterministic abuse gate")
            provider = get("/api/status")["aiProvider"]
            assert provider["validResponses"] > 0
            checks.append("provider success observed in runtime counters")
        else:
            checks.append(f"Ask the match ({data['source']})")
        logout = client.post("/api/auth/logout", headers=bearer)
        logout.raise_for_status()
        assert client.get("/api/auth/me", headers=bearer).status_code == 401
        checks.append("logout revokes token")
    print(json.dumps({"url": base, "checks": checks, "passed": True}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--require-llm", action="store_true")
    args = parser.parse_args()
    main(args.url, args.require_llm)
