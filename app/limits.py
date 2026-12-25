"""Bounded, process-local sliding-window guards for public endpoints.

The persistent AI ledger and database-backed chat limit remain authoritative.
Use the ASGI client address (from Uvicorn's trusted proxy handling), never an
arbitrary X-Forwarded-For value read directly from a request.
"""
import math
import time
from collections import deque
from fastapi import HTTPException


class SlidingWindow:
    def __init__(self, limit, seconds=60, max_clients=4096, clock=time.monotonic):
        self.limit = limit
        self.seconds = seconds
        self.max_clients = max_clients
        self.clock = clock
        self.clients = {}

    def _prune(self, history, now):
        while history and history[0] <= now - self.seconds:
            history.popleft()

    def check(self, client):
        now = self.clock()
        history = self.clients.get(client)
        if history is None:
            if len(self.clients) >= self.max_clients:
                for key, entries in list(self.clients.items()):
                    self._prune(entries, now)
                    if not entries:
                        del self.clients[key]
                if len(self.clients) >= self.max_clients:
                    raise HTTPException(429, 'Too many active clients; try again shortly.',
                                        headers={'Retry-After': str(self.seconds)})
            history = self.clients[client] = deque()
        self._prune(history, now)
        if len(history) >= self.limit:
            retry = max(1, math.ceil(history[0] + self.seconds - now))
            raise HTTPException(429, 'Too many requests; please try again shortly.',
                                headers={'Retry-After': str(retry)})
        history.append(now)
