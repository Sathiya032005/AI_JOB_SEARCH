import json
import logging

import pytest
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from jobagent.api import auth
from jobagent.models import Application, Job, User, UserApplicationAnswer
from jobagent.security import is_public_url, password_problem, redact

pytestmark = pytest.mark.django_db
PW = "correct-horse-9"


def post(c, url, data, **kw):
    return c.post(url, data, content_type="application/json", **kw)


def signup(c, email="a@x.io", pw=PW):
    r = post(c, "/auth/register", {"email": email, "password": pw}).json()
    return {"Authorization": f"Bearer {r['token']}"}


# ---------------------------------------------------------------- password rules
@pytest.mark.parametrize("pw", ["short", "password123", "aaaaaaaaaa", "12345678901", "x" * 200])
def test_weak_passwords_rejected(pw):
    assert post(Client(), "/auth/register", {"email": "w@x.io", "password": pw}).status_code == 400


def test_password_similar_to_email_rejected():
    assert password_problem("johnsmith1", "johnsmith@x.io")
    assert password_problem(PW, "johnsmith@x.io") is None


# ---------------------------------------------------------------- rate limiting
def test_login_limit_is_per_ip_and_email():
    c = Client()
    signup(c, "v@x.io")
    for _ in range(5):
        assert post(c, "/auth/login", {"email": "v@x.io", "password": "nope-nope"}).status_code == 401
    assert post(c, "/auth/login", {"email": "v@x.io", "password": PW}).status_code == 429  # even the right one
    other_ip = post(c, "/auth/login", {"email": "v@x.io", "password": PW}, REMOTE_ADDR="9.9.9.9")
    assert other_ip.status_code == 200  # a different attacker/network is not locked out


def test_login_ip_limit_across_emails():
    c = Client()
    for i in range(40):
        post(c, "/auth/login", {"email": f"u{i}@x.io", "password": "bad-pass-1"})
    assert post(c, "/auth/login", {"email": "new@x.io", "password": "bad-pass-1"}).status_code == 429


def test_register_rate_limit(monkeypatch):
    monkeypatch.setattr(auth.register_throttle, "limit", 3)
    c = Client()
    codes = [post(c, "/auth/register", {"email": f"r{i}@x.io", "password": PW}).status_code for i in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_forwarded_for_ignored_unless_trusted(monkeypatch):
    c = Client()
    for i in range(5):
        post(c, "/auth/login", {"email": "q@x.io", "password": "bad-pass-1"}, HTTP_X_FORWARDED_FOR=f"1.1.1.{i}")
    assert post(c, "/auth/login", {"email": "q@x.io", "password": "bad-pass-1"},
                HTTP_X_FORWARDED_FOR="8.8.8.8").status_code == 429  # spoofing the header doesn't help


# ---------------------------------------------------------------- tokens
def test_token_expiry_and_tamper(monkeypatch):
    c = Client()
    h = signup(c)
    assert c.get("/me/profile", headers=h).status_code == 200
    monkeypatch.setattr(auth, "TOKEN_TTL", -1)
    assert c.get("/me/profile", headers=h).status_code == 401


def test_token_without_password_stamp_rejected():
    c = Client()
    h = signup(c)
    uid = User.objects.get(email="a@x.io").id
    legacy = signing.dumps({"uid": uid}, salt="jobpilot.auth")
    assert c.get("/me/profile", headers={"Authorization": f"Bearer {legacy}"}).status_code == 401
    assert c.get("/me/profile", headers=h).status_code == 200


# ---------------------------------------------------------------- headers / health
def test_security_headers_and_request_id():
    r = Client().get("/", headers={"X-Request-ID": "abc-123\r\nx"})
    assert r["X-Content-Type-Options"] == "nosniff" and r["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in r["Content-Security-Policy"]
    assert r["X-Request-ID"] == "abc-123x"
    assert Client().get("/me/jobs")["Cache-Control"] == "no-store"


def test_cors_allowlist(monkeypatch):
    monkeypatch.setenv("JOBAGENT_CORS_ORIGINS", "https://app.example.com")
    c = Client()
    ok = c.options("/me/jobs", headers={"Origin": "https://app.example.com"})
    assert ok.status_code == 204 and ok["Access-Control-Allow-Origin"] == "https://app.example.com"
    assert "Access-Control-Allow-Origin" not in c.get("/healthz", headers={"Origin": "https://evil.com"})
    assert c.get("/healthz", headers={"Origin": "https://app.example.com"})["Access-Control-Allow-Origin"]


def test_healthz_checks_database(monkeypatch):
    r = Client().get("/healthz")
    assert r.status_code == 200 and r.json() == {"ok": True, "db": "up"}
    from django.db import connection

    def boom(*a, **k):
        raise RuntimeError("db password=secret down")
    monkeypatch.setattr(connection, "cursor", boom)
    r = Client().get("/healthz")
    assert r.status_code == 503 and "secret" not in r.content.decode()


def test_json_log_redacts_secrets():
    from jobagent.security import JsonFormatter
    rec = logging.LogRecord("jobagent", logging.INFO, "f", 1, "login password=hunter2 ok", None, None)
    out = json.loads(JsonFormatter().format(rec))
    assert "hunter2" not in out["msg"] and "REDACTED" in out["msg"]
    assert "hunter2" not in redact('{"password": "hunter2"}')


# ---------------------------------------------------------------- SSRF
@pytest.mark.parametrize("url", [
    "http://127.0.0.1/admin", "http://localhost:8000/", "http://169.254.169.254/latest/meta-data/",
    "http://10.0.0.5/x", "http://192.168.1.1/", "http://[::1]/", "http://[::ffff:127.0.0.1]/",
    "http://2130706433/", "http://0x7f000001/", "http://intranet/", "http://db.internal/",
    "http://user:pw@example.com/", "file:///etc/passwd", "javascript:alert(1)", "ftp://example.com/"])
def test_ssrf_blocked(url):
    assert not is_public_url(url)


def test_public_urls_allowed():
    assert is_public_url("https://boards.greenhouse.io/acme/jobs/1")
    assert is_public_url("http://8.8.8.8/x")


def test_dns_resolution_check(monkeypatch):
    import socket
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("10.1.2.3", 0))])
    assert not is_public_url("https://rebind.example.com/", resolve=True)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(2, 1, 6, "", ("93.184.216.34", 0))])
    assert is_public_url("https://example.com/", resolve=True)


def test_endpoints_refuse_internal_urls():
    c = Client()
    h = signup(c)
    r = post(c, "/me/applications", {"company": "A", "title": "B", "url": "http://169.254.169.254/"}, headers=h)
    assert r.status_code == 400
    r = post(c, "/me/platforms/x/connect", {"login_url": "http://localhost/login", "username": "a",
                                           "password": "p"}, headers=h)
    assert r.status_code == 400


# ---------------------------------------------------------------- uploads
def upload(c, h, name, content):
    return c.post("/me/resume", {"file": SimpleUploadedFile(name, content)}, headers=h)


def test_upload_validation():
    c = Client()
    h = signup(c)
    assert upload(c, h, "cv.pdf", b"<html>not a pdf</html>").status_code == 400
    assert upload(c, h, "cv.docx", b"%PDF-1.4 hi").status_code == 400
    assert upload(c, h, "cv.exe", b"MZ").status_code == 400
    r = upload(c, h, "../../evil<>:?.pdf", b"%PDF-1.4\nhello")
    assert r.status_code == 200
    assert r.json()["name"] == "evil____.pdf" and ".." not in r.json()["path"].replace("\\", "/").split("/")[-1]


# ---------------------------------------------------------------- account features
def test_change_password_invalidates_old_tokens():
    c = Client()
    h = signup(c)
    assert post(c, "/me/password", {"current_password": "wrong-pass-1", "new_password": "new-pass-word-7"},
                headers=h).status_code == 403
    assert post(c, "/me/password", {"current_password": PW, "new_password": "password123"},
                headers=h).status_code == 400
    assert post(c, "/me/password", {"current_password": PW, "new_password": PW}, headers=h).status_code == 400
    r = post(c, "/me/password", {"current_password": PW, "new_password": "new-pass-word-7"}, headers=h)
    assert r.status_code == 200
    assert c.get("/me/profile", headers=h).status_code == 401  # old token dead
    fresh = {"Authorization": f"Bearer {r.json()['token']}"}
    assert c.get("/me/profile", headers=fresh).status_code == 200
    assert post(c, "/auth/login", {"email": "a@x.io", "password": PW}).status_code == 401
    assert post(c, "/auth/login", {"email": "a@x.io", "password": "new-pass-word-7"}).status_code == 200


def test_password_confirmation_is_throttled():
    c = Client()
    h = signup(c)
    codes = [post(c, "/me/password", {"current_password": "bad", "new_password": "whatever-123"},
                  headers=h).status_code for _ in range(6)]
    assert codes[:5] == [403] * 5 and codes[5] == 429


def seed(email):
    c = Client()
    h = signup(c, email)
    u = User.objects.get(email=email)
    job = Job.objects.create(canonical_key=f"k-{email}", company="Acme", title="Dev", url="https://x.io/j",
                             platform="generic")
    Application.objects.create(user=u, job=job)
    UserApplicationAnswer.objects.create(user=u, question="q", category="c", answer="a", source="manual_edit")
    c.post("/me/resume", {"file": SimpleUploadedFile("cv.pdf", b"%PDF-1.4 x")}, headers=h)
    return c, h, u


def test_export_contains_own_data_only():
    c, h, u = seed("e1@x.io")
    seed("e2@x.io")
    data = c.get("/me/export", headers=h).json()
    assert data["account"]["email"] == "e1@x.io"
    assert len(data["applications"]) == 1 and data["applications"][0]["job"]["company"] == "Acme"
    assert data["user_application_answers"][0]["answer"] == "a"
    assert data["resume_files"] == ["cv.pdf"]
    text = json.dumps(data)
    assert "e2@x.io" not in text and "pbkdf2" not in text and "encrypted_state" not in text
    assert Client().get("/me/export").status_code == 401


def test_delete_account_removes_everything():
    c, h, u = seed("d1@x.io")
    _, _, other = seed("d2@x.io")
    from jobagent.api.views import resume_dir
    assert resume_dir(u.id).exists()
    assert c.delete("/me", {"password": "nope-nope-1"}, content_type="application/json", headers=h).status_code == 403
    assert User.objects.filter(pk=u.id).exists()
    r = c.delete("/me", {"password": PW}, content_type="application/json", headers=h)
    assert r.status_code == 200
    assert not User.objects.filter(pk=u.id).exists()
    assert not Application.objects.filter(user_id=u.id).exists()
    assert not UserApplicationAnswer.objects.filter(user_id=u.id).exists()
    assert not resume_dir(u.id).exists()
    assert c.get("/me/profile", headers=h).status_code == 401
    assert post(c, "/auth/login", {"email": "d1@x.io", "password": PW}).status_code == 401
    assert User.objects.filter(pk=other.id).exists() and Application.objects.filter(user=other).exists()


# ---------------------------------------------------------------- cross-user isolation (IDOR)
def test_cannot_touch_other_users_objects():
    a, ha, ua = seed("i1@x.io")
    b, hb, ub = seed("i2@x.io")
    app_id = Application.objects.get(user=ua).id
    ans_id = UserApplicationAnswer.objects.get(user=ua).id
    for method, url in [("get", f"/me/applications/{app_id}/review"), ("get", f"/me/applications/{app_id}/questions"),
                        ("post", f"/me/applications/{app_id}/submit"), ("post", f"/me/applications/{app_id}/prepare")]:
        assert getattr(b, method)(url, headers=hb).status_code == 400, url
    assert b.patch(f"/me/applications/{app_id}", json.dumps({"cover_letter": "x"}), content_type="application/json",
                   headers=hb).status_code == 400
    b.delete(f"/me/answers/{ans_id}", headers=hb)
    assert UserApplicationAnswer.objects.filter(pk=ans_id).exists()
    r = post(b, "/me/applications", {"company": "A", "title": "B", "url": "https://x.io/z",
                                    "resume_path": str(__import__("jobagent.api.views", fromlist=["x"]).resume_dir(ua.id) / "cv.pdf")},
             headers=hb)
    assert r.status_code == 400  # can't attach another user's resume
