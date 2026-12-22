"""Password hashing and opaque, revocable bearer sessions."""
import hashlib
import hmac
import secrets
import time
import uuid
import os
from fastapi import HTTPException

ITERATIONS = 310_000

def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex()
    return f'{salt}${digest}'

def check_password(password, saved):
    salt, expected = saved.split('$')
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex()
    return hmac.compare_digest(digest, expected)

def public_user(user):
    return {k:user[k] for k in ('id','email','name','role')}

def session(store,user):
    token = secrets.token_urlsafe(32)
    store.conn.execute('DELETE FROM sessions WHERE expires<=?',(int(time.time()),))
    store.conn.execute('INSERT INTO sessions VALUES (?,?,?)', (hashlib.sha256(token.encode()).hexdigest(),user['id'],int(time.time())+604800))
    return {'token':token,'user':public_user(user)}

def authenticate(store,authorization,role=None):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(401,'Bearer token required')
    digest = hashlib.sha256(authorization[7:].encode()).hexdigest()
    user = store.conn.execute('SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?', (digest,int(time.time()))).fetchone()
    if not user: raise HTTPException(401,'Invalid or expired token')
    if role and user['role']!=role: raise HTTPException(403,'Admin access required')
    return user

def seed_admin(store):
    email = os.getenv('ADMIN_EMAIL','').strip().lower(); password = os.getenv('ADMIN_PASSWORD','')
    if not email or not password: return
    if len(password)<12 or password.startswith('replace-with'): raise ValueError('ADMIN_PASSWORD must be unique and at least 12 characters')
    # Do not elevate a pre-existing fan account through the startup seed.
    user = store.conn.execute('SELECT role FROM users WHERE email=?',(email,)).fetchone()
    if user and user['role']!='admin': raise ValueError('ADMIN_EMAIL belongs to an existing fan')
    if not user: store.conn.execute('INSERT INTO users VALUES (?,?,?,?,?)',(uuid.uuid4().hex,email,'Match administrator',hash_password(password),'admin'))
