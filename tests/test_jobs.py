"""Resume reading, matching, and the search API (job sources are faked: no network)."""
import io
import zipfile
from datetime import date

import httpx
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from jobagent import jobsearch
from jobagent.matching import Candidate, location_fit, score_job
from jobagent.resume import ResumeError, extract_text, parse_resume, split_sections, years_of_experience
from jobagent.taxonomy import extract_skills

RESUME = """Ravi Kumar
Python Developer | Hyderabad, India
ravi.kumar@example.com | +91 98765 43210 | linkedin.com/in/ravi-kumar

Summary
Backend developer who builds APIs.

Skills
Languages: Python, SQL, JavaScript
Django, FastAPI, PostgreSQL, Docker, AWS, Git, Kitchen Sink Framework

Experience
Python Developer, Acme Technologies
Jan 2023 - Present
• Built REST APIs in Django and FastAPI.
Software Engineer Intern, Beta Labs
Jun 2022 - Dec 2022

Education
B.Tech in Computer Science, JNTU, 2018 - 2022
"""


def make_docx(text: str) -> bytes:
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;")
    body = "".join(f"<w:p><w:r><w:t>{esc(l)}</w:t></w:r></w:p>" for l in text.splitlines())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')
    return buf.getvalue()


def test_parse_resume(tmp_path):
    f = tmp_path / "cv.docx"
    f.write_bytes(make_docx(RESUME))
    p = parse_resume(extract_text(f))
    assert p["full_name"] == "Ravi Kumar"
    assert p["email"] == "ravi.kumar@example.com"
    assert p["phone"] == "+91 98765 43210"
    assert p["location"] == "Hyderabad"
    assert p["linkedin_url"] == "https://linkedin.com/in/ravi-kumar"
    assert {"Python", "Django", "FastAPI", "PostgreSQL", "AWS", "Kitchen Sink Framework"} <= set(p["skills"])
    assert "Python Developer" in p["job_titles"]
    assert p["education_summary"].startswith("B.Tech")


def test_experience_ignores_education_and_overlaps():
    sec = split_sections("Experience\nJan 2020 - Dec 2021\nJun 2021 - Dec 2021\nEducation\n2010 - 2014")
    assert years_of_experience(sec, date(2026, 1, 1)) == pytest.approx(1.9, abs=0.1)


def test_unreadable_files(tmp_path):
    bad = tmp_path / "x.pdf"
    bad.write_bytes(b"not a pdf")
    for f in (bad, tmp_path / "old.doc"):
        with pytest.raises(ResumeError):
            extract_text(f)


def test_skill_words_are_not_confused_with_english():
    assert extract_skills("We value rest and will spark joy. Java, not JavaScript") == ["Java", "JavaScript"]
    assert "C++" in extract_skills("C++ and C# and .NET")


def test_matching_prefers_relevant_and_reachable_jobs():
    c = Candidate(titles=["Python Developer"], skills=["Python", "Django", "AWS"], years=3, location="Hyderabad")
    good = score_job(c, title="Senior Python Developer", description="Django, AWS, Kubernetes",
                     location="Worldwide", remote=True)
    assert good.score >= 70 and "Django" in good.matched and "Kubernetes" in good.missing
    abroad = score_job(c, title="Python Developer", description="Django AWS", location="USA Only", remote=True)
    assert not abroad.location_ok and abroad.score < good.score
    unrelated = score_job(c, title="Nurse", description="Patient care", location="Hyderabad", remote=False)
    assert unrelated.score < 35
    assert location_fit("Bangalore", "Bengaluru, India", False) == (1.0, True)


def test_search_links_and_boards():
    links = jobsearch.search_links(Candidate(titles=["Data Analyst"], location="Pune"),
                                   [{"name": "Mine", "url": "https://x.io/?q={query}&l={location}"},
                                    {"name": "Bad", "url": "javascript:alert(1)"}])
    urls = {l["name"]: l["url"] for l in links[0]["links"]}
    assert urls["Mine"] == "https://x.io/?q=Data+Analyst&l=Pune" and "Bad" not in urls
    assert "keywords=Data+Analyst" in urls["LinkedIn"]
    assert jobsearch.parse_board("https://jobs.lever.co/acme/123") == ("lever", "acme")
    assert jobsearch.parse_board("https://evil.example/acme") is None


def fake_web(request: httpx.Request) -> httpx.Response:
    host = request.url.host
    if host == "remotive.com":
        return httpx.Response(200, json={"jobs": [
            {"title": "Python Developer", "company_name": "Acme", "url": "https://remotive.com/j/1",
             "candidate_required_location": "Worldwide", "description": "<p>Django and AWS</p>"},
            {"title": "Python Developer", "company_name": "Evil", "url": "javascript:alert(1)",
             "candidate_required_location": "Worldwide", "description": "Django"}]})
    if host == "boards-api.greenhouse.io":
        return httpx.Response(200, json={"jobs": [
            {"title": "Backend Python Developer", "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/2",
             "location": {"name": "Hyderabad"}, "content": "&lt;p&gt;FastAPI, PostgreSQL&lt;/p&gt;"}]})
    return httpx.Response(503)  # one broken source must not stop the search


@pytest.mark.django_db
def test_search_flow(monkeypatch):
    real = httpx.AsyncClient
    monkeypatch.setattr(jobsearch.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(fake_web), **kw))
    jobsearch._cache.clear()
    c = Client()
    as_json = {"content_type": "application/json"}

    def login(email):
        r = c.post("/auth/register", {"email": email, "password": "longenough1"}, **as_json)
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def upload(h, content, name="cv.docx"):
        return c.post("/me/resume", {"file": SimpleUploadedFile(name, content)}, headers=h)

    h = login("ravi@x.io")
    assert c.post("/me/jobs/search", headers=h).status_code == 400  # nothing to search for yet

    r = upload(h, make_docx(RESUME)).json()
    assert not r["warning"] and r["parsed"]["full_name"] == "Ravi Kumar"
    assert upload(h, b"x" * (5 * 1024 * 1024 + 1), "big.pdf").status_code == 400
    assert c.put("/me/profile", r["parsed"], headers=h, **as_json).status_code == 200
    nul = c.put("/me/profile", {"full_name": "a\x00b"}, headers=h, **as_json)
    assert nul.status_code == 400  # PostgreSQL can't store NUL: a clear error, not a crash

    prefs = "/me/search/preferences"
    assert c.put(prefs, {"companies": ["https://evil.example/x"]}, headers=h, **as_json).status_code == 400
    assert c.put(prefs, {"companies": ["https://job-boards.greenhouse.io/acme"]}, headers=h,
                 **as_json).status_code == 200

    out = c.post("/me/jobs/search", headers=h).json()
    assert out["found"] == 2, out
    assert any(not s["ok"] for s in out["sources"])
    jobs = c.get("/me/jobs", headers=h).json()
    assert {j["company"] for j in jobs} == {"Acme"}
    assert jobs[0]["score"] >= jobs[1]["score"]
    assert "greenhouse" in {j["platform"] for j in jobs}

    c.post(f"/me/jobs/{jobs[0]['id']}/status", {"status": "applied"}, headers=h, **as_json)
    assert c.post("/me/jobs/search", headers=h).json()["found"] == 2  # searching again keeps what was applied to
    after = c.get("/me/jobs", headers=h).json()
    assert len(after) == 2 and [j["status"] for j in after].count("applied") == 1

    other = login("other@x.io")
    assert c.get("/me/jobs", headers=other).json() == []
    assert c.post(f"/me/jobs/{jobs[0]['id']}/status", {"status": "hidden"}, headers=other,
                  **as_json).status_code == 404
    # another user's resume, or any server file, can't be attached to an application
    for path in (r["path"], __file__):
        res = c.post("/me/applications", {"company": "A", "title": "B", "url": "https://example.com/j",
                                          "resume_path": path}, headers=other, **as_json)
        assert res.status_code == 400
    assert c.post("/me/applications", {"company": "A", "title": "B", "url": "file:///etc/passwd"},
                  headers=other, **as_json).status_code == 400
    made = c.post("/me/applications", {"company": "A" * 600, "title": "B", "url": "https://example.com/j"},
                  headers=other, **as_json)
    assert made.status_code == 200 and made.json()["status"] == "queued"
    assert c.get("/me/applications", headers=other).json()[0]["status"] == "queued"
    assert c.get("/me/applications").status_code == 401
    assert c.delete("/me/jobs", headers=other).status_code == 405
    # job boards never get a password: the request is refused and nothing is recorded
    board = c.post("/me/platforms/linkedin/connect", {"login_url": "https://www.linkedin.com/login", "username": "a",
                                                      "password": "secret"}, headers=other, **as_json)
    assert board.status_code == 400 and "own browser" in board.json()["detail"]
    assert c.get("/me/platforms", headers=other).json() == []
    # only Workday has a sign-in we can use, and every company site is its own entry
    other_site = c.post("/me/platforms/x/connect", {"login_url": "https://job-boards.greenhouse.io/acme",
                                                    "username": "a", "password": "secret"}, headers=other, **as_json)
    assert other_site.status_code == 400 and "Workday" in other_site.json()["detail"]
    from jobagent.adapters import adapter_for
    keys = {adapter_for(u).session_key(u) for u in ("https://acme.wd1.myworkdayjobs.com/en-US/x/job/1",
                                                    "https://acme.wd1.myworkdayjobs.com/other",
                                                    "https://globex.wd5.myworkdayjobs.com/x")}
    assert keys == {"workday:acme.wd1.myworkdayjobs.com", "workday:globex.wd5.myworkdayjobs.com"}
    assert adapter_for("https://jobs.lever.co/acme/1").session_key("https://jobs.lever.co/acme/1") == "lever"


def test_font_and_shell_are_served(client):
    r = client.get("/fonts/sora.woff2")
    assert r.status_code == 200 and r["Content-Type"] == "font/woff2"
    assert client.get("/fonts/../settings.py").status_code == 404
