import asyncio
import contextlib
import hashlib
import json
import logging
import os
import re
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .ai import AI
from .auth import authenticate, check_password, hash_password, seed_admin, session, public_user
from .engine import next_delivery, public_state, prediction_target, points
from .store import Store, pack_ball
from .limits import SlidingWindow

log = logging.getLogger('krikbuzz')
ROOT = Path(__file__).resolve().parents[1]

class Hub:
    """One ordered event stream per client; slow clients reconnect from last seq."""
    def __init__(self): self.clients = set()
    def subscribe(self):
        queue = asyncio.Queue(maxsize=1024); self.clients.add(queue); return queue
    def unsubscribe(self, queue): self.clients.discard(queue)
    def emit(self, event):
        for queue in tuple(self.clients):
            if queue.full():
                self.unsubscribe(queue)
                while not queue.empty(): queue.get_nowait()
                queue.put_nowait(None)
            else: queue.put_nowait(event)

class Runtime:
    def __init__(self,store):
        self.db=store; self.hub=Hub(); self.ai=AI(store); self.tasks=set()
        self.ask_limit=SlidingWindow(6)
        self.login_limit=SlidingWindow(60)
        self.login_account_limit=SlidingWindow(10)
        self.signup_limit=SlidingWindow(60)
    def background(self,coro):
        task=asyncio.create_task(coro); self.tasks.add(task)
        def done(t):
            self.tasks.discard(t)
            if not t.cancelled() and t.exception(): log.error('Background error: %s',t.exception())
        task.add_done_callback(done)
    async def enhance(self,ball):
        line, source=await self.ai.commentary(ball)
        ball['commentary']=line; ball['commentarySource']=source
        self.db.conn.execute('UPDATE balls SET payload=? WHERE match_id=? AND seq=?',(pack_ball(ball),'demo',ball['seq']))
        self.hub.emit({'type':'commentary','seq':ball['seq'],'commentary':line,'source':source})
        if ball['inningsEnded']:
            highlights=await self.ai.highlights(ball['score']['score'])
            self.db.conn.execute('INSERT OR REPLACE INTO summaries VALUES (?,?,?,?)',('demo',ball['cycle'],ball['innings'],json.dumps(highlights)))
            self.hub.emit({'type':'summary','cycle':ball['cycle'],'innings':ball['innings'],'highlights':highlights})
    def advance(self):
        # No await between the transaction, persisted sequence, and fan-out.
        c=self.db.conn; c.execute('BEGIN IMMEDIATE')
        try:
            state, ball=next_delivery(self.db.get_state())
            ball['commentary']=self.ai.commentary_options(ball)[0]; ball['commentarySource']='local fallback'
            c.execute('INSERT INTO balls VALUES (?,?,?)',('demo',ball['seq'],pack_ball(ball)))
            c.execute('UPDATE matches SET state=? WHERE id=?',(json.dumps(state),'demo'))
            if (over:=ball['settledOver']):
                rows=c.execute('SELECT id,bucket FROM predictions WHERE match_id=? AND cycle=? AND innings=? AND over=? AND status=?',('demo',ball['cycle'],ball['innings'],over['over'],'pending')).fetchall()
                for row in rows:
                    c.execute('UPDATE predictions SET points=?,actual=?,status=? WHERE id=?',(points(row['bucket'],over['bucket']),over['bucket'],'scored',row['id']))
            if ball['inningsEnded']:
                c.execute('UPDATE predictions SET status=? WHERE match_id=? AND cycle=? AND innings=? AND status=?',('void','demo',ball['cycle'],ball['innings'],'pending'))
                c.execute('INSERT OR REPLACE INTO summaries VALUES (?,?,?,?)',('demo',ball['cycle'],ball['innings'],json.dumps(self.ai.summary(ball['score']['score']))))
            c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK'); raise
        self.hub.emit(ball)
        if ball['settledOver'] or ball['inningsEnded']: self.hub.emit({'type':'leaderboard','leaderboard':self.db.leaderboard()})
        # LLM calls happen outside the scoring transaction and WS hot path.
        if self.ai.key: self.background(self.enhance(dict(ball)))
        elif ball['inningsEnded']: self.hub.emit({'type':'summary','cycle':ball['cycle'],'innings':ball['innings'],'highlights':self.ai.summary(ball['score']['score'])})
        return ball
    async def simulate(self):
        interval=min(3.0,max(0.2,float(os.getenv('BALL_INTERVAL','2.5'))))
        while True:
            started=time.monotonic()
            try: self.advance()
            except Exception: log.exception('Simulator error')
            await asyncio.sleep(max(0,interval-(time.monotonic()-started)))

class Signup(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=8,max_length=128)
    name:str=Field(min_length=1,max_length=60)
class Login(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=1,max_length=128)
class Prediction(BaseModel):
    innings:int=Field(ge=1,le=2)
    over:int=Field(ge=1,le=5)
    bucket:Literal['0-5','6-10','11+']
    cycle:int|None=Field(None, ge=1)
class Chat(BaseModel): text:str=Field(min_length=1,max_length=400)
class Ask(BaseModel): question:str=Field(min_length=1,max_length=300)

def create_app(db_path=None,auto_sim=True):
    @asynccontextmanager
    async def lifespan(app):
        rt=Runtime(Store(db_path)); app.state.rt=rt; seed_admin(rt.db)
        simulator=asyncio.create_task(rt.simulate()) if auto_sim else None
        try: yield
        finally:
            if simulator: simulator.cancel(); await asyncio.gather(simulator,return_exceptions=True)
            for task in tuple(rt.tasks): task.cancel()
            await asyncio.gather(*rt.tasks,return_exceptions=True)
            await rt.ai.client.aclose(); rt.db.conn.close()
    app=FastAPI(title='Krikbuzz Live API',version='1.0.0',lifespan=lifespan)
    def rt(): return app.state.rt
    def match(id):
        if id!='demo': raise HTTPException(404,'Match not found')
    def user(auth,role=None): return authenticate(rt().db,auth,role)
    def client_ip(request):
        return request.client.host if request.client else 'unknown'
    @app.middleware('http')
    async def response_headers(request:Request, call_next):
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='no-referrer'
        if request.url.path.startswith('/api/'):
            response.headers['Cache-Control']='no-store'
        return response
    @app.get('/api/health')
    async def health(): return {'status':'ok'}
    @app.get('/api/status')
    async def status(): return {'aiMode':rt().ai.mode,'connectedFans':len(rt().hub.clients),'aiProvider':rt().ai.status()}
    @app.post('/api/auth/signup',status_code=201)
    async def signup(body:Signup,request:Request):
        rt().signup_limit.check(client_ip(request))
        email=body.email.strip().lower(); name=body.name.strip()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not name: raise HTTPException(422,'Valid email and name required')
        hashed=await asyncio.to_thread(hash_password,body.password)
        new={'id':uuid.uuid4().hex,'email':email,'name':name,'password':hashed,'role':'fan'}
        try: rt().db.conn.execute('INSERT INTO users VALUES (:id,:email,:name,:password,:role)',new)
        except sqlite3.IntegrityError: raise HTTPException(409,'Email already registered')
        return session(rt().db,new)
    @app.post('/api/auth/login')
    async def login(body:Login,request:Request):
        ip=client_ip(request)
        rt().login_limit.check(ip)
        rt().login_account_limit.check((ip,body.email.strip().lower()))
        row=rt().db.conn.execute('SELECT * FROM users WHERE email=?',(body.email.strip().lower(),)).fetchone()
        if not row or not await asyncio.to_thread(check_password,body.password,row['password']): raise HTTPException(401,'Invalid email or password')
        return session(rt().db,row)
    @app.post('/api/auth/logout')
    async def logout(authorization:str|None=Header(None)):
        user(authorization)
        rt().db.conn.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(authorization[7:].encode()).hexdigest(),))
        return {'status':'ok'}
    @app.get('/api/auth/me')
    async def me(authorization:str|None=Header(None)): return {'user':public_user(user(authorization))}
    @app.get('/api/matches')
    async def matches(): return {'matches':[public_state(rt().db.get_state())]}
    @app.get('/api/matches/{id}')
    async def snapshot(id): match(id); return public_state(rt().db.get_state())
    @app.get('/api/matches/{id}/balls')
    async def balls(id,since:int=Query(0,ge=0)):
        match(id)
        # Snapshot a high-water mark and stream the complete JSON contract in bounded batches.
        high=rt().db.get_state()['seq']
        async def stream():
            last=since; first=True
            yield '{"balls":['
            while last<high:
                batch=rt().db.replay(last,high,256)
                if not batch: break
                for ball in batch:
                    yield ('' if first else ',')+json.dumps(ball,separators=(',',':'))
                    first=False; last=ball['seq']
                await asyncio.sleep(0)
            yield ']}'
        return StreamingResponse(stream(),media_type='application/json')
    @app.get('/api/matches/{id}/recent')
    async def recent(id,limit:int=Query(30,ge=1,le=100)):
        match(id); s=rt().db.get_state(); return {'balls':rt().db.replay(max(0,s['seq']-limit)),'match':public_state(s)}
    @app.post('/api/matches/{id}/simulate')
    async def simulate(id,authorization:str|None=Header(None)):
        match(id); user(authorization,'admin'); return rt().advance()
    @app.get('/api/matches/{id}/leaderboard')
    async def leaderboard(id): match(id); return {'leaderboard':rt().db.leaderboard()}
    @app.get('/api/matches/{id}/predictions')
    async def my_predictions(id,authorization:str|None=Header(None)):
        match(id); return {'predictions':rt().db.predictions(user(authorization)['id'])}
    @app.post('/api/matches/{id}/predictions',status_code=201)
    async def predict(id,body:Prediction,authorization:str|None=Header(None)):
        match(id); u=user(authorization); c=rt().db.conn; c.execute('BEGIN IMMEDIATE')
        try:
            target=prediction_target(rt().db.get_state())
            if (body.innings,body.over)!=(target['innings'],target['over']) or (body.cycle is not None and body.cycle!=target['cycle']): raise HTTPException(409,'Prediction locked or not the next over')
            c.execute('INSERT INTO predictions(match_id,user_id,cycle,innings,over,bucket) VALUES (?,?,?,?,?,?)',(id,u['id'],target['cycle'],body.innings,body.over,body.bucket))
            c.execute('COMMIT')
        except sqlite3.IntegrityError:
            c.execute('ROLLBACK'); raise HTTPException(409,'One prediction per fan per over')
        except Exception:
            c.execute('ROLLBACK'); raise
        return {'prediction':{**target,'bucket':body.bucket,'status':'pending'}}
    @app.get('/api/matches/{id}/chat')
    async def chat_history(id): match(id); return {'messages':rt().db.chat()}
    @app.post('/api/matches/{id}/chat',status_code=201)
    async def chat(id,body:Chat,authorization:str|None=Header(None)):
        match(id); u=user(authorization); msg=body.text.strip()
        if not msg: raise HTTPException(422,'Message cannot be blank')
        c=rt().db.conn; now=time.time(); c.execute('BEGIN IMMEDIATE')
        try:
            c.execute('DELETE FROM chat_attempts WHERE created<=?',(now-10,))
            count=c.execute('SELECT COUNT(*) FROM chat_attempts WHERE user_id=? AND match_id=? AND created>?',(u['id'],id,now-10)).fetchone()[0]
            if count>=5: raise HTTPException(429,'Limit: 5 messages per 10 seconds',headers={'Retry-After':'10'})
            c.execute('INSERT INTO chat_attempts VALUES (?,?,?)',(u['id'],id,now)); c.execute('COMMIT')
        except Exception:
            c.execute('ROLLBACK'); raise
        moderation=await rt().ai.moderate(msg)
        if moderation is None:
            raise HTTPException(503,'AI moderation is temporarily unavailable. Please try again later.',headers={'Retry-After':'10'})
        if not moderation: raise HTTPException(422,'Message blocked by moderation.')
        cursor=c.execute('INSERT INTO chat(match_id,user_id,text,created) VALUES (?,?,?,?)',(id,u['id'],msg,now))
        data={'id':cursor.lastrowid,'text':msg,'created':now,'name':u['name'],'userId':u['id']}
        rt().hub.emit({'type':'chat','message':data}); return {'message':data}
    @app.post('/api/matches/{id}/ask')
    async def ask(id,body:Ask,request:Request):
        match(id); rt().ask_limit.check(client_ip(request)); state=rt().db.get_state(); answer,source=await rt().ai.ask(body.question,state)
        return {'answer':answer,'source':source,'asOfSeq':state['seq']}
    @app.get('/api/matches/{id}/summaries')
    async def summaries(id): match(id); return {'summaries':rt().db.summaries()}
    @app.websocket('/ws')
    async def ws(websocket:WebSocket,matchId:str='demo',since:int=0):
        if matchId!='demo' or since<0: await websocket.close(code=1008); return
        await websocket.accept()
        r=rt(); q=r.hub.subscribe(); snapshot=public_state(r.db.get_state()); high=snapshot['seq']; last=min(since,high)
        async def sender():
            nonlocal last
            while last<high:
                if q not in r.hub.clients:
                    await websocket.close(code=1013); return
                batch=r.db.replay(last,high,256)
                if not batch: break
                for event in batch:
                    await websocket.send_json(event); last=event['seq']
            await websocket.send_json({'type':'ready','seq':high,'match':snapshot})
            while True:
                event=await q.get()
                if event is None:
                    await websocket.close(code=1013); return
                if event['type']=='ball':
                    if event['seq']<=last: continue
                    last=event['seq']
                await websocket.send_json(event)
        async def reader():
            while True:
                await websocket.receive_text()
        tx=asyncio.create_task(sender()); rx=asyncio.create_task(reader())
        try:
            done,pending=await asyncio.wait((tx,rx),return_when=asyncio.FIRST_COMPLETED)
            for t in pending:t.cancel()
            await asyncio.gather(*done,*pending,return_exceptions=True)
        finally:
            r.hub.unsubscribe(q)
            tx.cancel();rx.cancel()
    @app.get('/')
    async def home():return FileResponse(ROOT/'static'/'index.html')
    @app.get('/sw.js')
    async def sw():return FileResponse(ROOT/'static'/'sw.js',media_type='application/javascript',headers={'Cache-Control':'no-cache'})
    app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
    return app

app=create_app()
