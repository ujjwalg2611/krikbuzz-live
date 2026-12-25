"""Day 4 regression tests for abuse controls and HTTP response safety."""
import os
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.limits import SlidingWindow
from app.main import create_app


class SlidingWindowTests(unittest.TestCase):
    def test_boundary_and_client_isolation(self):
        now = [100.0]
        limiter = SlidingWindow(2, seconds=10, clock=lambda: now[0])
        limiter.check('first')
        limiter.check('first')
        limiter.check('second')
        with self.assertRaises(HTTPException) as ctx:
            limiter.check('first')
        self.assertEqual(ctx.exception.status_code, 429)
        self.assertEqual(ctx.exception.headers['Retry-After'], '10')
        now[0] += 10
        limiter.check('first')

    def test_capacity_does_not_evict_busy_clients(self):
        now = [0.0]
        limiter = SlidingWindow(1, max_clients=2, clock=lambda: now[0])
        limiter.check('a')
        limiter.check('b')
        with self.assertRaises(HTTPException):
            limiter.check('c')
        with self.assertRaises(HTTPException):
            limiter.check('a')
        now[0] = 60.0
        limiter.check('c')
        self.assertLessEqual(len(limiter.clients), 2)


class PublicGuardTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'LLM_API_KEY': '', 'ADMIN_EMAIL': '',
                                           'ADMIN_PASSWORD': ''})
        self.env.start()
        self.addCleanup(self.env.stop)
        app = create_app(':memory:', auto_sim=False)
        self.client = TestClient(app)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def test_ask_limit_keeps_anonymous_contract_and_rejects_spoofed_header(self):
        path = '/api/matches/demo/ask'
        for _ in range(6):
            response = self.client.post(path, json={'question': 'Who is the top scorer?'})
            self.assertEqual(response.status_code, 200)
            self.assertIn('answer', response.json())
        response = self.client.post(path, json={'question': 'Who is the top scorer?'},
                                    headers={'X-Forwarded-For': '203.0.113.12'})
        self.assertEqual(response.status_code, 429)
        self.assertIn('Retry-After', response.headers)

    def test_login_attempt_limit(self):
        for _ in range(10):
            response = self.client.post('/api/auth/login', json={'email': 'missing@test.local', 'password': 'invalid'})
            self.assertEqual(response.status_code, 401)
        self.assertEqual(self.client.post('/api/auth/login',
                         json={'email': 'missing@test.local', 'password': 'invalid'}).status_code, 429)

    def test_signup_attempt_limit(self):
        for _ in range(60):
            response = self.client.post('/api/auth/signup',
                       json={'email': 'invalid', 'name': 'Fan', 'password': 'longpassword'})
            self.assertEqual(response.status_code, 422)
        response = self.client.post('/api/auth/signup',
                    json={'email': 'valid@test.local', 'name': 'Fan', 'password': 'longpassword'})
        self.assertEqual(response.status_code, 429)

    def test_no_cache_and_response_headers(self):
        response = self.client.get('/api/health')
        self.assertEqual(response.json(), {'status': 'ok'})
        self.assertEqual(response.headers['cache-control'], 'no-store')
        self.assertEqual(response.headers['x-content-type-options'], 'nosniff')
        self.assertEqual(response.headers['x-frame-options'], 'DENY')
        self.assertEqual(response.headers['referrer-policy'], 'no-referrer')
        self.assertEqual(self.client.get('/').status_code, 200)
