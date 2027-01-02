"""Regression tests for the login, session and connection handling in security.py."""
import os,sqlite3,sys,tempfile,threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
import security

TOKEN="unit-test-only-setup-token-123456789012"
OWNER={"username":"hardeningowner","password":"DemoPassword123!"}


@pytest.fixture
def app(tmp_path,monkeypatch):
    monkeypatch.setenv("OWNER_SETUP_TOKEN",TOKEN)
    application=FastAPI()
    security.install_auth(application,tmp_path/"auth.db")
    with TestClient(application) as client:
        assert client.post("/api/auth/register",json={**OWNER,"setup_token":TOKEN}).status_code==201
    return application


def test_non_ascii_password_can_be_set_and_used(app):
    new_password="كلمة-مرور-قوية-2027"
    with TestClient(app) as client:
        assert client.post("/api/auth/login",json=OWNER).status_code==200
        changed=client.post("/api/auth/change-password",
            json={"current_password":OWNER["password"],"new_password":new_password})
        assert changed.status_code==200
        assert client.post("/api/auth/login",json={**OWNER,"password":new_password}).status_code==200


def test_non_ascii_setup_token_is_rejected_not_crashed(app):
    with TestClient(app) as client:
        response=client.post("/api/auth/register",json={**OWNER,"setup_token":"é"*30})
        assert response.status_code==403


def test_parallel_guesses_cannot_exceed_the_login_limit(app):
    attempts=30
    def guess(_):
        with TestClient(app) as client:
            return client.post("/api/auth/login",json={**OWNER,"password":"wrong-password-1"}).status_code
    with ThreadPoolExecutor(max_workers=attempts) as pool:
        codes=list(pool.map(guess,range(attempts)))
    assert codes.count(401)==10
    assert codes.count(429)==attempts-10


def test_changing_username_does_not_reset_the_login_limit(app):
    with TestClient(app) as client:
        codes=[client.post("/api/auth/login",
            json={"username":f"guess{n}","password":"wrong-password-1"}).status_code for n in range(12)]
    assert codes==[401]*10+[429]*2


def test_unknown_username_still_costs_a_password_check(app,monkeypatch):
    calls=[]
    real=security.verify
    monkeypatch.setattr(security,"verify",lambda *a:calls.append(a) or real(*a))
    with TestClient(app) as client:
        client.post("/api/auth/login",json={"username":"nobody","password":"wrong-password-1"})
    assert len(calls)==1


def test_database_connections_are_closed(tmp_path):
    with security.connect(tmp_path/"closed.db") as con:
        con.execute("SELECT 1")
    with pytest.raises(sqlite3.ProgrammingError):
        con.execute("SELECT 1")


def test_signed_out_browser_can_read_the_rejection():
    """Without CORS headers on the 401, a separate frontend can never reach the sign-up screen."""
    import importlib
    previous=sys.modules.pop("main",None)
    os.environ["APP_DB"]=str(Path(tempfile.mkdtemp(prefix="cors-"))/"test.db")
    try:
        application=importlib.import_module("main").app
    finally:
        if previous is not None:
            sys.modules["main"]=previous
    response=TestClient(application).get("/api/auth/me",headers={"Origin":"http://localhost:5173"})
    assert response.status_code==401
    assert response.headers["access-control-allow-origin"]=="http://localhost:5173"
