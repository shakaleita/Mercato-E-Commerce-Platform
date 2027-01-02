"""Single-owner demo authentication. Not a multi-tenant authorization system."""
from __future__ import annotations
import hashlib, hmac, os, secrets, sqlite3, threading, time
from contextlib import contextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

COOKIE_NAME = "portfolio_session"
SESSION_TTL = 12 * 60 * 60
LOGIN_WINDOW = 5 * 60
LOGIN_LIMIT = 10

def same_secret(a: str, b: str) -> bool:
    """Constant-time comparison that also accepts non-ASCII text."""
    return hmac.compare_digest(a.encode("utf-8", "surrogatepass"), b.encode("utf-8", "surrogatepass"))

def secure_cookie_required() -> bool:
    return os.getenv("APP_ENV","").lower()=="production" or os.getenv("COOKIE_SECURE","0")=="1"

@contextmanager
def connect(path: Path):
    """Commit or roll back like sqlite3's own context manager, then close."""
    con=sqlite3.connect(path, timeout=10)
    try:
        con.row_factory=sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        with con:
            yield con
    finally:
        con.close()

def initialize(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with connect(path) as con:
        con.execute("CREATE TABLE IF NOT EXISTS app_users (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at INTEGER NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS app_sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES app_users(id) ON DELETE CASCADE, expires_at INTEGER NOT NULL)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_app_session_expiry ON app_sessions(expires_at)")
        con.execute("""CREATE TABLE IF NOT EXISTS app_audit (
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
            method TEXT NOT NULL, path TEXT NOT NULL,
            status_code INTEGER NOT NULL, recorded_at INTEGER NOT NULL
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_app_audit_owner ON app_audit(user_id,id)")
        con.commit()

def digest(password: str, salt: bytes | None = None):
    salt = salt if salt is not None else secrets.token_bytes(16)
    return salt.hex()+":"+hashlib.scrypt(password.encode(),salt=salt,n=2**14,r=8,p=1,dklen=32).hex()

def verify(password: str, encoded: str):
    try:
        salt, expected = encoded.split(":", 1)
        actual=digest(password,bytes.fromhex(salt)).split(":",1)[1]
        return hmac.compare_digest(actual,expected)
    except (ValueError,TypeError):
        return False

def session_user(path:Path, token:str|None):
    if not token or len(token)!=64:return None
    hashed=hashlib.sha256(token.encode("ascii", errors="ignore")).hexdigest()
    with connect(path) as con:
        user=con.execute("SELECT u.id,u.username FROM app_sessions s JOIN app_users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?",(hashed,int(time.time()))).fetchone()
        return dict(user) if user else None

class Credentials(BaseModel):
    username:str=Field(min_length=3,max_length=64,pattern=r"^[A-Za-z0-9_.-]+$")
    password:str=Field(min_length=10,max_length=128)

class BootstrapCredentials(Credentials):
    setup_token:str=Field(default="",max_length=512)

class PasswordChange(BaseModel):
    current_password:str=Field(min_length=1,max_length=128)
    new_password:str=Field(min_length=12,max_length=128)

def install_input_errors(app:FastAPI):
    """Answer bad input with a readable 422 instead of crashing with a 500."""
    def reject(message:str):
        return JSONResponse({"detail":message},status_code=422)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request:Request,error:RequestValidationError):
        # The default response echoes the input back, which itself fails for Infinity or broken text.
        problems=[]
        for item in error.errors()[:5]:
            field=".".join(str(part) for part in item["loc"][1:]) or "request"
            problems.append(f"{field}: {item['msg']}")
        return reject("; ".join(problems).encode("utf-8","replace").decode())

    @app.exception_handler(OverflowError)
    async def number_too_large(request:Request,error:OverflowError):
        return reject("A number is too large")

    @app.exception_handler(UnicodeError)
    async def unreadable_text(request:Request,error:UnicodeError):
        return reject("Text contains invalid characters")

def install_auth(app:FastAPI, path:Path):
    initialize(path)
    install_input_errors(app)
    origins={x.strip() for x in os.getenv("CORS_ORIGINS","http://localhost:5173").split(",") if x.strip()}
    allowed={"/api/health","/api/auth/setup","/api/auth/register","/api/auth/login"}
    failures={}
    failures_lock=threading.Lock()
    # Checked when the username is unknown, so both cases do the same work.
    unused_hash=digest(secrets.token_urlsafe(32))

    def reserve_login_attempt(client:str):
        """Count the attempt before checking the password, so parallel requests cannot exceed the limit."""
        now=time.time()
        with failures_lock:
            for key in [k for k,v in failures.items() if now-v[-1]>=LOGIN_WINDOW]:
                del failures[key]
            attempts=[t for t in failures.get(client,[]) if now-t<LOGIN_WINDOW]
            if len(attempts)>=LOGIN_LIMIT:
                raise HTTPException(429,"Too many attempts")
            failures[client]=attempts+[now]

    @app.middleware("http")
    async def auth_guard(request:Request,call_next):
        route=request.url.path
        if route.startswith("/api/"):
            origin=request.headers.get("origin")
            if request.method not in ("GET","HEAD","OPTIONS"):
                if request.headers.get("sec-fetch-site")=="cross-site":
                    return JSONResponse({"detail":"Cross-site API request blocked"},status_code=403)
                if origin and origin not in origins:
                    return JSONResponse({"detail":"Origin not allowed"},status_code=403)
            if request.method!="OPTIONS" and route not in allowed:
                user=session_user(path,request.cookies.get(COOKIE_NAME))
                if not user:return JSONResponse({"detail":"Authentication required"},status_code=401)
                request.state.user=user
        response=await call_next(request)
        if route.startswith("/api/"):
            response.headers["Cache-Control"]="no-store"
            response.headers["X-Content-Type-Options"]="nosniff"
            response.headers["Referrer-Policy"]="no-referrer"
            response.headers["X-Frame-Options"]="DENY"
            if secure_cookie_required():
                response.headers["Strict-Transport-Security"]="max-age=31536000"
            if (request.method not in ("GET","HEAD","OPTIONS")
                    and not route.startswith("/api/auth/")
                    and hasattr(request.state,"user")):
                with connect(path) as con:
                    con.execute("INSERT INTO app_audit(user_id,method,path,status_code,recorded_at) VALUES(?,?,?,?,?)",
                        (request.state.user["id"],request.method,route[:255],response.status_code,int(time.time())))
                    con.commit()
        return response

    @app.get("/api/auth/setup")
    def setup():
        with connect(path) as con:
            return {"needs_setup":con.execute("SELECT COUNT(*) FROM app_users").fetchone()[0]==0,
                    "bootstrap_enabled":len(os.getenv("OWNER_SETUP_TOKEN",""))>=24}

    @app.post("/api/auth/register",status_code=201)
    def register(data:BootstrapCredentials):
        expected=os.getenv("OWNER_SETUP_TOKEN","")
        if len(expected)<24 or not same_secret(data.setup_token,expected):
            raise HTTPException(403,"Owner setup requires a server-configured setup token")
        with connect(path) as con:
            con.execute("BEGIN IMMEDIATE")
            if con.execute("SELECT COUNT(*) FROM app_users").fetchone()[0]:
                raise HTTPException(403,"First owner account already exists")
            con.execute("INSERT INTO app_users(username,password_hash,created_at) VALUES(?,?,?)",(data.username.lower(),digest(data.password),int(time.time())))
            con.commit()
        return {"username":data.username.lower(),"message":"Owner account created"}

    @app.post("/api/auth/login")
    def login(data:Credentials, request:Request,response:Response):
        client=request.client.host if request.client else "unknown"
        reserve_login_attempt(client)
        now=time.time()
        with connect(path) as con:
            user=con.execute("SELECT * FROM app_users WHERE username=?",(data.username.lower(),)).fetchone()
            password_ok=verify(data.password,user["password_hash"] if user else unused_hash)
            if user is None or not password_ok:
                raise HTTPException(401,"Invalid credentials")
            with failures_lock:
                failures.pop(client,None)
            token=secrets.token_hex(32)
            con.execute("DELETE FROM app_sessions WHERE expires_at<=?",(int(now),))
            con.execute("INSERT INTO app_sessions(token_hash,user_id,expires_at) VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),user["id"],int(now)+SESSION_TTL))
            con.commit()
        response.set_cookie(COOKIE_NAME,token,max_age=SESSION_TTL,httponly=True,secure=secure_cookie_required(),samesite="strict",path="/")
        return {"id":user["id"],"username":user["username"]}

    @app.post("/api/auth/change-password")
    def change_password(data:PasswordChange,request:Request,response:Response):
        """Rotate the owner password, invalidating *all* active sessions."""
        if same_secret(data.current_password,data.new_password):
            raise HTTPException(422,"Choose a different new password")
        with connect(path) as con:
            con.execute("BEGIN IMMEDIATE")
            user=con.execute("SELECT password_hash FROM app_users WHERE id=?",
                             (request.state.user["id"],)).fetchone()
            if user is None or not verify(data.current_password,user["password_hash"]):
                raise HTTPException(403,"Current password is incorrect")
            con.execute("UPDATE app_users SET password_hash=? WHERE id=?",
                        (digest(data.new_password),request.state.user["id"]))
            con.execute("DELETE FROM app_sessions WHERE user_id=?",
                        (request.state.user["id"],))
        response.delete_cookie(COOKIE_NAME,path="/")
        response.headers["Cache-Control"]="no-store"
        return {"password_changed":True,"sessions_revoked":True}

    @app.get("/api/auth/me")
    def current_user(request:Request):
        return request.state.user

    @app.get("/api/auth/audit")
    def audit_log(request:Request,limit:int=50):
        """Owner-visible mutation audit; no passwords, tokens, or request bodies."""
        if limit<1 or limit>200:
            raise HTTPException(422,"Limit must be between 1 and 200")
        with connect(path) as con:
            rows=con.execute("SELECT id,method,path,status_code,recorded_at FROM app_audit WHERE user_id=? ORDER BY id DESC LIMIT ?",
                (request.state.user["id"],limit)).fetchall()
            return [dict(row) for row in rows]

    @app.post("/api/auth/logout")
    def logout(request:Request,response:Response):
        token=request.cookies.get(COOKIE_NAME)
        if token:
            with connect(path) as con:
                con.execute("DELETE FROM app_sessions WHERE token_hash=?",(hashlib.sha256(token.encode()).hexdigest(),))
                con.commit()
        response.delete_cookie(COOKIE_NAME,path="/")
        return {"signed_out":True}

    @app.post("/api/auth/logout-all")
    def logout_all(request:Request,response:Response):
        with connect(path) as con:
            cur=con.execute("DELETE FROM app_sessions WHERE user_id=?",(request.state.user["id"],))
            con.commit()
        response.delete_cookie(COOKIE_NAME,path="/")
        return {"sessions_revoked":cur.rowcount}
