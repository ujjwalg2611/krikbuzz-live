"""SQLite event log and materialized state. All mutation blocks are atomic."""
import json
import os
import sqlite3
import zlib
from pathlib import Path
from .engine import initial_state

SCHEMA = '''
CREATE TABLE IF NOT EXISTS matches(id TEXT PRIMARY KEY, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS balls(match_id TEXT NOT NULL, seq INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(match_id,seq));
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('fan','admin')));
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS predictions(id INTEGER PRIMARY KEY, match_id TEXT NOT NULL, user_id TEXT NOT NULL REFERENCES users(id), cycle INTEGER NOT NULL, innings INTEGER NOT NULL, over INTEGER NOT NULL, bucket TEXT NOT NULL, points INTEGER, actual TEXT, status TEXT NOT NULL DEFAULT 'pending', UNIQUE(match_id,user_id,cycle,innings,over));
CREATE TABLE IF NOT EXISTS chat(id INTEGER PRIMARY KEY AUTOINCREMENT, match_id TEXT NOT NULL, user_id TEXT NOT NULL REFERENCES users(id), text TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS chat_attempts(user_id TEXT NOT NULL, match_id TEXT NOT NULL, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS chat_attempt_idx ON chat_attempts(user_id,match_id,created);
CREATE INDEX IF NOT EXISTS chat_match_idx ON chat(match_id,id);
CREATE INDEX IF NOT EXISTS prediction_over_idx ON predictions(match_id,cycle,innings,over,status);
CREATE TABLE IF NOT EXISTS ai_requests(scope TEXT NOT NULL, requested REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ai_request_idx ON ai_requests(scope,requested);
CREATE TABLE IF NOT EXISTS ai_cooldowns(scope TEXT PRIMARY KEY, until REAL NOT NULL);
CREATE TABLE IF NOT EXISTS ai_choices(scope TEXT NOT NULL, cache_key TEXT NOT NULL, choice TEXT NOT NULL, updated REAL NOT NULL, PRIMARY KEY(scope,cache_key));
CREATE INDEX IF NOT EXISTS ai_choice_updated_idx ON ai_choices(scope,updated);
CREATE TABLE IF NOT EXISTS summaries(match_id TEXT NOT NULL, cycle INTEGER NOT NULL, innings INTEGER NOT NULL, highlights TEXT NOT NULL, PRIMARY KEY(match_id,cycle,innings));
'''

def pack_ball(payload):
    # Compression keeps the continuously running demo's replay log affordable.
    return zlib.compress(json.dumps(payload, separators=(',', ':')).encode(), level=3)

def unpack_ball(payload):
    return json.loads(zlib.decompress(payload) if isinstance(payload, bytes) else payload)

class Store:
    def __init__(self, path=None):
        path = path or os.getenv("DATABASE_PATH", "krikbuzz.sqlite3")
        self.persistent = path != ':memory:'
        if self.persistent:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute('PRAGMA foreign_keys=ON')
        self.conn.execute('PRAGMA journal_mode=WAL')
        self.conn.execute('PRAGMA busy_timeout=5000')
        self.conn.executescript(SCHEMA)
        self.conn.execute('INSERT OR IGNORE INTO matches VALUES (?,?)', ('demo', json.dumps(initial_state())))

    def get_state(self):
        return json.loads(self.conn.execute('SELECT state FROM matches WHERE id=?', ('demo',)).fetchone()[0])

    def replay(self, since=0, until=None, limit=None):
        sql = 'SELECT payload FROM balls WHERE match_id=? AND seq>?'
        args = ['demo', since]
        if until is not None:
            sql += ' AND seq<=?'; args.append(until)
        sql += ' ORDER BY seq'
        if limit is not None:
            sql += ' LIMIT ?'; args.append(limit)
        return [unpack_ball(x[0]) for x in self.conn.execute(sql, args)]

    def chat(self, limit=80):
        return [dict(x) for x in reversed(self.conn.execute('SELECT c.id,c.text,c.created,u.name,u.id AS userId FROM chat c JOIN users u ON u.id=c.user_id WHERE c.match_id=? ORDER BY c.id DESC LIMIT ?', ('demo', limit)).fetchall())]

    def leaderboard(self):
        return [dict(x) for x in self.conn.execute('''SELECT u.id AS userId,u.name,COALESCE(SUM(p.points),0) AS points,COUNT(p.id) AS predictions,SUM(CASE WHEN p.points=10 THEN 1 ELSE 0 END) AS correct FROM predictions p JOIN users u ON u.id=p.user_id WHERE p.match_id=? GROUP BY u.id ORDER BY points DESC,correct DESC,u.name LIMIT 100''', ('demo',))]

    def predictions(self, user_id):
        return [dict(x) for x in self.conn.execute('SELECT cycle,innings,over,bucket,points,actual,status FROM predictions WHERE match_id=? AND user_id=? ORDER BY cycle DESC,innings DESC,over DESC LIMIT 100', ('demo',user_id))]

    def summaries(self):
        return [{**dict(x), 'highlights': json.loads(x['highlights'])} for x in self.conn.execute('SELECT cycle,innings,highlights FROM summaries WHERE match_id=? ORDER BY cycle DESC,innings DESC LIMIT 6', ('demo',))]

    def load_ai_budget(self, scope, now):
        self.conn.execute('DELETE FROM ai_requests WHERE requested<=?',(now-86400,))
        rows=self.conn.execute('SELECT requested FROM ai_requests WHERE scope=? ORDER BY requested',(scope,))
        requests=[r[0] for r in rows]
        cooldown=self.conn.execute('SELECT until FROM ai_cooldowns WHERE scope=?',(scope,)).fetchone()
        return requests, cooldown[0] if cooldown else 0.0

    def record_ai_request(self, scope, now):
        # Reserve before sending HTTP, even if the process crashes afterwards.
        self.conn.execute('DELETE FROM ai_requests WHERE scope=? AND requested<=?',(scope,now-86400))
        self.conn.execute('INSERT INTO ai_requests VALUES (?,?)',(scope,now))

    def record_ai_cooldown(self, scope, until):
        self.conn.execute('INSERT INTO ai_cooldowns VALUES (?,?) ON CONFLICT(scope) DO UPDATE SET until=max(ai_cooldowns.until,excluded.until)',(scope,until))

    def load_ai_choices(self, scope):
        return [(r[0],r[1]) for r in self.conn.execute('SELECT cache_key,choice FROM (SELECT cache_key,choice,updated FROM ai_choices WHERE scope=? ORDER BY updated DESC LIMIT 256) ORDER BY updated',(scope,))]

    def save_ai_choice(self, scope, key, choice, now):
        self.conn.execute('INSERT INTO ai_choices VALUES (?,?,?,?) ON CONFLICT(scope,cache_key) DO UPDATE SET choice=excluded.choice,updated=excluded.updated',(scope,key,choice,now))
        self.conn.execute('DELETE FROM ai_choices WHERE scope=? AND cache_key NOT IN (SELECT cache_key FROM ai_choices WHERE scope=? ORDER BY updated DESC LIMIT 256)',(scope,scope))
