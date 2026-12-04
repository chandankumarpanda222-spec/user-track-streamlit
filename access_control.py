"""Server-side customer account and session storage for Customer Hub."""
from pathlib import Path
import hashlib, hmac, secrets, sqlite3
from datetime import datetime, timedelta, timezone

DB_PATH = Path(__file__).resolve().with_name('customer_accounts.db')
ITERATIONS = 310_000
SESSION_HOURS = 12

def now(): return datetime.now(timezone.utc)
def stamp(dt=None): return (dt or now()).isoformat(timespec='seconds')
def connect():
    c=sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.execute('PRAGMA journal_mode=WAL')
    return c

def hash_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,ITERATIONS)
    return f'{salt.hex()}${digest.hex()}'
def verify_password(password, encoded):
    try:
        salt, expected=encoded.split('$',1)
        actual=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),ITERATIONS).hex()
        return hmac.compare_digest(actual,expected)
    except (ValueError,TypeError): return False

def initialize():
    with connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS customers(
          customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL,
          created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS app_users(
          user_id INTEGER PRIMARY KEY AUTOINCREMENT,
          customer_id INTEGER NOT NULL UNIQUE,
          username TEXT NOT NULL COLLATE NOCASE UNIQUE,
          password_hash TEXT NOT NULL,
          access_enabled INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
          last_login_at TEXT,
          FOREIGN KEY(customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS admin_users(
          admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT NOT NULL COLLATE NOCASE UNIQUE,
          password_hash TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS login_sessions(
          session_id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER NOT NULL, token_hash TEXT NOT NULL UNIQUE,
          created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
          revoked INTEGER NOT NULL DEFAULT 0,
          FOREIGN KEY(user_id) REFERENCES app_users(user_id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS login_events(
          event_id INTEGER PRIMARY KEY AUTOINCREMENT,
          user_id INTEGER, username TEXT NOT NULL,
          event TEXT NOT NULL, event_at TEXT NOT NULL, detail TEXT);
        ''')

def has_admin():
    with connect() as c: return c.execute('SELECT 1 FROM admin_users LIMIT 1').fetchone() is not None
def create_admin(username,password):
    with connect() as c: c.execute('INSERT INTO admin_users(username,password_hash,created_at) VALUES(?,?,?)',(username.strip(),hash_password(password),stamp()))
def authenticate_admin(username,password):
    with connect() as c: row=c.execute('SELECT password_hash FROM admin_users WHERE username=? COLLATE NOCASE',(username.strip(),)).fetchone()
    return bool(row and verify_password(password,row['password_hash']))
def customers():
    with connect() as c: return c.execute('''SELECT c.*,u.user_id,u.username,u.access_enabled,u.last_login_at FROM customers c LEFT JOIN app_users u ON u.customer_id=c.customer_id ORDER BY c.customer_id DESC''').fetchall()
def add_customer(name,email,phone,username,password,enabled=True):
    with connect() as c:
        cur=c.execute('INSERT INTO customers(name,email,phone,created_at) VALUES(?,?,?,?)',(name.strip(),email.strip(),phone.strip(),stamp()))
        cid=cur.lastrowid
        c.execute('INSERT INTO app_users(customer_id,username,password_hash,access_enabled,created_at,updated_at) VALUES(?,?,?,?,?,?)',(cid,username.strip(),hash_password(password),int(enabled),stamp(),stamp()))
        return cid
def update_customer(cid,name,email,phone):
    with connect() as c: c.execute('UPDATE customers SET name=?,email=?,phone=? WHERE customer_id=?',(name.strip(),email.strip(),phone.strip(),int(cid)))
def update_access(uid,enabled):
    with connect() as c:
        c.execute('UPDATE app_users SET access_enabled=?,updated_at=? WHERE user_id=?',(int(enabled),stamp(),int(uid)))
        if not enabled: c.execute('UPDATE login_sessions SET revoked=1 WHERE user_id=?',(int(uid),))
def reset_password(uid,password):
    with connect() as c:
        c.execute('UPDATE app_users SET password_hash=?,updated_at=? WHERE user_id=?',(hash_password(password),stamp(),int(uid)))
        c.execute('UPDATE login_sessions SET revoked=1 WHERE user_id=?',(int(uid),))
def event_rows(limit=200):
    with connect() as c: return c.execute('''SELECT e.*,c.name FROM login_events e LEFT JOIN app_users u ON u.user_id=e.user_id LEFT JOIN customers c ON c.customer_id=u.customer_id ORDER BY event_id DESC LIMIT ?''',(limit,)).fetchall()
def _event(c,uid,username,event,detail=''):
    c.execute('INSERT INTO login_events(user_id,username,event,event_at,detail) VALUES(?,?,?,?,?)',(uid,username,event,stamp(),detail))
def login(username,password):
    with connect() as c:
        row=c.execute('SELECT u.*,c.name FROM app_users u JOIN customers c ON c.customer_id=u.customer_id WHERE username=? COLLATE NOCASE',(username.strip(),)).fetchone()
        if not row or not verify_password(password,row['password_hash']):
            _event(c,row['user_id'] if row else None,username.strip(),'LOGIN_FAILED','Invalid credentials')
            return None,'Invalid username or password.'
        if not row['access_enabled']:
            _event(c,row['user_id'],row['username'],'LOGIN_BLOCKED','Account disabled by administrator')
            return None,'Your access has been disabled. Please contact the administrator.'
        token=secrets.token_urlsafe(40)
        expires=now()+timedelta(hours=SESSION_HOURS)
        c.execute('INSERT INTO login_sessions(user_id,token_hash,created_at,expires_at) VALUES(?,?,?,?)',(row['user_id'],hashlib.sha256(token.encode()).hexdigest(),stamp(),stamp(expires)))
        c.execute('UPDATE app_users SET last_login_at=?,updated_at=? WHERE user_id=?',(stamp(),stamp(),row['user_id']))
        _event(c,row['user_id'],row['username'],'LOGIN_SUCCESS','')
        return {'token':token,'expires_at':stamp(expires),'customer':{'customer_id':row['customer_id'],'name':row['name'],'username':row['username']}},None
def validate(token):
    if not token: return None
    digest=hashlib.sha256(token.encode()).hexdigest()
    with connect() as c:
        row=c.execute('''SELECT s.session_id,u.user_id,u.access_enabled,c.name,u.username FROM login_sessions s JOIN app_users u ON u.user_id=s.user_id JOIN customers c ON c.customer_id=u.customer_id WHERE s.token_hash=? AND s.revoked=0 AND s.expires_at>?''',(digest,stamp())).fetchone()
        if not row or not row['access_enabled']: return None
        return {'user_id':row['user_id'],'name':row['name'],'username':row['username']}
def revoke(token):
    if not token:return
    with connect() as c: c.execute('UPDATE login_sessions SET revoked=1 WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))
def revoke_user_sessions(uid):
    with connect() as c: c.execute('UPDATE login_sessions SET revoked=1 WHERE user_id=?',(int(uid),))
