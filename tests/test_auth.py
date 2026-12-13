import hashlib

import pytest
from django.test import Client

from jobagent.models import User

pytestmark = pytest.mark.django_db


def post(c, url, data):
    return c.post(url, data, content_type="application/json")


def test_register_login_and_protected_routes():
    c = Client()
    assert c.get("/me/applications").status_code == 401
    assert post(c, "/auth/register", {"email": "z@x.io", "password": "short"}).status_code == 400
    r = post(c, "/auth/register", {"email": "Z@x.io", "password": "longenough1"})
    assert r.status_code == 200 and r.json()["new"]
    assert post(c, "/auth/register", {"email": "z@x.io", "password": "longenough1"}).status_code == 400
    assert post(c, "/auth/login", {"email": "z@x.io", "password": "wrong-pass"}).status_code == 401
    tok = post(c, "/auth/login", {"email": "z@x.io", "password": "longenough1"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert c.get("/me/applications", headers=h).json() == []
    assert c.get("/me/applications", headers={"Authorization": "Bearer " + tok[:-2] + "xx"}).status_code == 401
    for p in ("/", "/manifest.webmanifest", "/sw.js", "/icon.svg"):
        assert c.get(p).status_code == 200


def test_login_throttle():
    c = Client()
    post(c, "/auth/register", {"email": "t@x.io", "password": "longenough1"})
    codes = [post(c, "/auth/login", {"email": "t@x.io", "password": "bad"}).status_code for _ in range(6)]
    assert codes[-1] == 429


def test_password_from_the_sqlite_version_still_works():
    salt = bytes(range(16))
    digest = hashlib.pbkdf2_hmac("sha256", b"old-password-1", salt, 310_000).hex()
    User.objects.create(email="old@x.io", password=f"legacy_pbkdf2$310000${salt.hex()}${digest}")
    c = Client()
    assert post(c, "/auth/login", {"email": "old@x.io", "password": "wrong-one"}).status_code == 401
    assert post(c, "/auth/login", {"email": "old@x.io", "password": "old-password-1"}).status_code == 200
    assert User.objects.get(email="old@x.io").password.startswith("pbkdf2_sha256$")  # upgraded
