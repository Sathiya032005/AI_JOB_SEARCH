from fastapi.testclient import TestClient

from jobagent.api import app


def test_register_login_and_protected_routes():
    with TestClient(app) as c:
        assert c.get("/me/applications").status_code == 401
        assert c.post("/auth/register", json={"email": "z@x.io", "password": "short"}).status_code == 400
        r = c.post("/auth/register", json={"email": "Z@x.io", "password": "longenough1"})
        assert r.status_code == 200 and r.json()["new"]
        assert c.post("/auth/register", json={"email": "z@x.io", "password": "longenough1"}).status_code == 400
        assert c.post("/auth/login", json={"email": "z@x.io", "password": "wrong-pass"}).status_code == 401
        tok = c.post("/auth/login", json={"email": "z@x.io", "password": "longenough1"}).json()["token"]
        h = {"Authorization": f"Bearer {tok}"}
        assert c.get("/me/applications", headers=h).json() == []
        assert c.get("/me/applications", headers={"Authorization": "Bearer " + tok[:-2] + "xx"}).status_code == 401
        for p in ("/", "/manifest.webmanifest", "/sw.js", "/icon.svg"):
            assert c.get(p).status_code == 200


def test_login_throttle():
    with TestClient(app) as c:
        c.post("/auth/register", json={"email": "t@x.io", "password": "longenough1"})
        codes = [c.post("/auth/login", json={"email": "t@x.io", "password": "bad"}).status_code for _ in range(6)]
        assert codes[-1] == 429
