"""Resume reading, matching, and the search API (job sources are faked: no network)."""
import io
import zipfile
from datetime import date

import httpx
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from jobagent.career.resume import ResumeError, extract_text, parse_resume, split_sections, years_of_experience
from jobagent.jobs import jobsearch
from jobagent.jobs.matching import Candidate, location_fit, score_job
from jobagent.jobs.taxonomy import extract_skills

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
    from jobagent.applications.adapters import adapter_for
    keys = {adapter_for(u).session_key(u) for u in ("https://acme.wd1.myworkdayjobs.com/en-US/x/job/1",
                                                    "https://acme.wd1.myworkdayjobs.com/other",
                                                    "https://globex.wd5.myworkdayjobs.com/x")}
    assert keys == {"workday:acme.wd1.myworkdayjobs.com", "workday:globex.wd5.myworkdayjobs.com"}
    assert adapter_for("https://jobs.lever.co/acme/1").session_key("https://jobs.lever.co/acme/1") == "lever"


def test_font_and_shell_are_served(client):
    import re
    r = client.get("/fonts/inter.woff2")
    assert r.status_code == 200 and r["Content-Type"] == "font/woff2"
    # every file the page and the offline cache ask for must exist, or the app opens without styles or not at all
    page, worker = client.get("/").content.decode(), client.get("/sw.js").content.decode()
    asked = set(re.findall(r'(?:href|src)="(/[\w./-]+)"', page)) | set(re.findall(r"'(/[\w./-]*)'", worker.split("SHELL = [")[1].split("]")[0]))
    asked |= set(re.findall(r"url\((/[^)]+)\)", client.get("/app.css").content.decode()))
    assert {"/app.css", "/fonts/inter.woff2", "/app.js"} <= asked
    assert {p: client.get(p).status_code for p in asked} == dict.fromkeys(asked, 200)
    assert client.get("/fonts/../settings.py").status_code == 404


def test_screens_are_joined_compressed_and_sent_once(client):
    import gzip

    from jobagent.api import screens
    on_disk = {f.relative_to(screens.STATIC).as_posix() for f in screens.STATIC.rglob("*") if f.suffix in (".js", ".css")} - {"sw.js"}
    assert on_disk == set(screens.SCRIPTS + screens.STYLES)  # a new file must be added to the list, or it never loads
    plain = client.get("/app.js")
    packed = client.get("/app.js", headers={"Accept-Encoding": "gzip, br"})
    assert "Content-Encoding" not in plain and packed["Content-Encoding"] == "gzip"
    assert gzip.decompress(packed.content) == plain.content and len(packed.content) < len(plain.content) / 2
    assert packed["Cache-Control"] == "no-cache" and "Accept-Encoding" in packed["Vary"]
    again = client.get("/app.js", headers={"Accept-Encoding": "gzip, br", "If-None-Match": packed["ETag"]})
    assert again.status_code == 304 and not again.content
    assert client.get("/me/jobs")["Cache-Control"] == "no-store"


# ------------------------------------------------ normalisation and sources
@pytest.mark.parametrize("text,lo,hi,cur", [
    ("$80,000 - $100,000", 80000, 100000, "USD"), ("80k-120k USD", 80000, 120000, "USD"),
    ("₹10-15 LPA", 1000000, 1500000, "INR"), ("£50/hour", 104000, 104000, "GBP"),
    ("$5,000/month", 60000, 60000, "USD"), ("3-5 years experience", None, None, ""),
    ("Up to 2020 candidates", None, None, ""), ("competitive", None, None, ""), ("", None, None, "")])
def test_normalize_salary(text, lo, hi, cur):
    assert jobsearch.normalize_salary(text) == {"min": lo, "max": hi, "currency": cur}


def test_type_remote_date_helpers():
    assert jobsearch.detect_job_type("Software Engineer Intern") == "internship"
    assert jobsearch.detect_job_type("Part-time barista") == "part_time"
    assert jobsearch.detect_job_type("Engineer") == ""
    assert jobsearch.detect_remote(False, "Remote - EU") and not jobsearch.detect_remote(False, "Pune")
    assert not jobsearch.detect_remote(False, "Hybrid, Pune")
    assert jobsearch.parse_date("Mon, 05 Jan 2026 10:00:00 +0000") == "2026-01-05"
    assert jobsearch.parse_date(1767600000) == "2026-01-05" and jobsearch.parse_date(1767600000000) == "2026-01-05"
    assert jobsearch.parse_date("2026-02-03T10:00:00Z") == "2026-02-03" and jobsearch.parse_date("garbage") == ""


def test_rss_parser_is_defensive():
    assert jobsearch.parse_rss("not xml") == [] and jobsearch.parse_rss("") == []
    assert jobsearch.parse_rss('<!DOCTYPE x [<!ENTITY a "b">]><rss><channel><item><title>&a;</title></item></channel></rss>') == []
    rows = jobsearch.parse_rss("<rss><channel><item><title>A: B</title><link>https://x.io/1</link></item></channel></rss>")
    assert rows == [{"title": "A: B", "link": "https://x.io/1"}]


RSS = """<?xml version="1.0"?><rss xmlns:dc="x"><channel>
<item><title>Globex: Python Developer</title><region>Anywhere in the World</region><category>Programming</category>
<type>Full-Time</type><pubDate>Mon, 05 Jan 2026 10:00:00 +0000</pubDate>
<description>&lt;p&gt;Django, AWS and Docker&lt;/p&gt;</description><link>https://weworkremotely.com/j/1</link></item>
<item><title>no company title</title></item></channel></rss>"""


def source_web(request):
    host = request.url.host
    if host == "himalayas.app":
        return httpx.Response(200, json={"jobs": [
            {"title": "Python Developer", "companyName": "Initech", "applicationLink": "https://himalayas.app/j/1",
             "minSalary": 90000, "maxSalary": 120000, "currency": "USD", "locationRestrictions": [],
             "description": "<p>Django AWS</p>", "pubDate": 1767600000, "employmentType": "Full Time"},
            {"title": None, "companyName": None}, "junk"]})
    if host == "www.themuse.com":
        return httpx.Response(200, json={"results": [
            {"name": "Python Developer", "company": {"name": "Hooli"}, "refs": {"landing_page": "https://themuse.com/j/1"},
             "locations": [{"name": "Flexible / Remote"}], "levels": [{"name": "Internship"}],
             "contents": "Django and PostgreSQL", "publication_date": "2026-01-05T00:00:00Z", "categories": [None]}]})
    if host == "weworkremotely.com":
        return httpx.Response(200, text=RSS)
    return httpx.Response(404)


def run_search(handler, **kw):
    jobsearch._cache.clear()

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            c = Candidate(titles=["Python Developer"], skills=["Python", "Django", "AWS"], years=3, location="Hyderabad")
            return await jobsearch.search(c, {}, client=client, **kw)
    import asyncio
    return asyncio.run(go())


def test_new_sources_parse_and_normalise():
    out = run_search(source_web)
    by_company = {p.company: (p, m) for p, m in out["results"]}
    assert {"Initech", "Hooli", "Globex"} <= set(by_company)
    himalayas = by_company["Initech"][0]
    assert (himalayas.salary_min, himalayas.salary_max, himalayas.salary_currency) == (90000, 120000, "USD")
    assert himalayas.job_type == "full_time" and himalayas.posted == "2026-01-05" and himalayas.remote
    assert by_company["Hooli"][0].job_type == "internship" and by_company["Hooli"][0].remote
    wwr = by_company["Globex"][0]
    assert wwr.title == "Python Developer" and wwr.job_type == "full_time" and wwr.remote
    ok = {s["name"]: s["ok"] for s in out["sources"]}
    assert ok["Himalayas"] and ok["The Muse"] and ok["Weworkremotely"] and not ok["Remotive"]


def test_failure_isolation_timeout_and_garbage(monkeypatch):
    monkeypatch.setattr(jobsearch, "RETRY_DELAY", 0)
    monkeypatch.setattr(jobsearch, "SOURCE_TIMEOUT", 0.2)

    def handler(request):
        if request.url.host == "remotive.com":
            raise httpx.ConnectTimeout("slow")
        if request.url.host == "himalayas.app":
            return httpx.Response(200, text="<html>not json</html>")
        return source_web(request)

    out = run_search(handler)
    status = {s["name"]: s for s in out["sources"]}
    assert not status["Remotive"]["ok"] and status["Remotive"]["error"] == "timeout"
    assert not status["Himalayas"]["ok"] and status["The Muse"]["ok"]
    assert {p.company for p, _ in out["results"]} >= {"Hooli", "Globex"}


def test_retries_then_succeeds(monkeypatch):
    monkeypatch.setattr(jobsearch, "RETRY_DELAY", 0)
    calls = {"n": 0}

    def handler(request):
        if request.url.host == "himalayas.app":
            calls["n"] += 1
            if calls["n"] < 3:
                return httpx.Response(503)
        return source_web(request)

    out = run_search(handler)
    assert calls["n"] == 3 and {s["name"]: s["ok"] for s in out["sources"]}["Himalayas"]

    calls["n"] = -10  # never recovers: gives up after the retries, 4xx is not retried
    seen = []
    out = run_search(lambda r: (seen.append(r.url.host), httpx.Response(404))[1])
    assert seen.count("himalayas.app") == 1


def test_slow_source_is_cut_off(monkeypatch):
    monkeypatch.setattr(jobsearch, "SOURCE_TIMEOUT", 0.05)

    async def never(client, c, prefs):
        import asyncio
        await asyncio.sleep(5)

    monkeypatch.setattr(jobsearch, "active_sources", lambda: [never])
    out = run_search(source_web)
    assert out["sources"][0]["ok"] is False and out["sources"][0]["error"] == "timeout"


def test_dedupe_across_sources_and_ranking():
    c = Candidate(titles=["Python Developer"], skills=["Python", "Django", "AWS"], location="Hyderabad")
    P = jobsearch.Posting
    old = P("A", "Python Developer", "Acme Inc.", "https://x.io/j/1?utm=1", "Remote", "Django AWS", True, "2020-01-01")
    new = P("B", "Python Developer (m/f/d)", "ACME", "https://x.io/j/1", "Remote", "Django AWS", True, date.today().isoformat())
    twin_url = P("C", "Django Engineer", "Acme", "https://x.io/j/1/", "Remote", "Django AWS Python", True, "")
    other = P("D", "Python Developer", "Globex", "https://x.io/j/2", "Remote", "Django", True, "",
              salary="$90k-$110k")
    junk = P("E", "Python Developer", "Evil", "ftp://x.io", "Remote", "Django", True, "")
    out = jobsearch.rank(c, [old, new, twin_url, other, junk], False, 0, 10)
    companies = [p.company for p, _ in out]
    assert len(out) == 2 and "Evil" not in companies
    assert out[1][0].salary_max == 110000 or out[0][0].salary_max == 110000
    assert [p for p, _ in out if p.company == "Globex"][0].job_type == ""
    assert jobsearch.rank(c, [old, new], False, 0, 10)[0][0].source == "B"  # fresher copy wins


def test_keyword_query_filters_postings():
    from jobagent.jobs.jobsearch import Posting, _matches_query, _query_terms
    terms = _query_terms("Robotics engineer")
    mk = lambda t, d="": Posting(source="test", title=t, company="Acme", url="https://x.example/1", description=d)
    assert _matches_query(mk("Robotics Software Engineer"), terms)
    assert _matches_query(mk("Engineer", "build robotics systems"), terms)
    assert not _matches_query(mk("Accountant", "ledger work"), terms)
    assert _matches_query(mk("Robot Engineer"), _query_terms("robot"))  # prefix match
