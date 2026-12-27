"""Tracker, documents, assistant, knowledge, settings. No network and no model."""
import io
import json
import re
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from jobagent.applications import workflow
from jobagent.assist import ai, assistant, rag
from jobagent.career import documents, skillgap
from jobagent.models import Application, ApplicationStageHistory, AppStatus, CareerDocument, Job, JobMatch, KnowledgeChunk, User

JS = {"content_type": "application/json"}
PROFILE = {"full_name": "Asha Rao", "email": "asha@x.io", "phone": "+91 98765 43210", "years_experience": 2, "location": "Bengaluru",
           "job_titles": ["Robotics Engineer"], "skills": ["Python", "ROS", "C++", "Linux", "Git"], "education_summary": "B.Tech in Mechatronics",
           "experience": "Robotics Engineer, Acme\nJan 2023 - Present\n• Wrote the release notes for each sprint\n"
                         "• Built a ROS navigation stack in Python that cut travel time by 20%",
           "projects": "Weather site\n• Made a page with HTML\nLine follower\n• Programmed a robot with ROS and C++"}
DESC = "ROS and Python required. C++ on Linux. Kubernetes. Freshers welcome. We build warehouse robots."


class Me:
    def __init__(self, email="asha@x.io", profile=PROFILE):
        self.c = Client()
        self.h = {"Authorization": "Bearer " + self.c.post("/auth/register", {"email": email, "password": "longenough1"}, **JS).json()["token"]}
        self.user = User.objects.get(email=email)
        if profile:
            self.put("/me/profile", profile)

    def get(self, url): return self.c.get(url, headers=self.h)
    def post(self, url, d=None): return self.c.post(url, d or {}, headers=self.h, **JS)
    def put(self, url, d): return self.c.put(url, d, headers=self.h, **JS)
    def patch(self, url, d): return self.c.patch(url, d, headers=self.h, **JS)
    def delete(self, url): return self.c.delete(url, headers=self.h)

    def match(self, n, score=80, title="Robotics Engineer", company=None, raw=None, **kw):
        job = Job.objects.create(canonical_key=f"{self.user.id}-{n}", company=company or f"Co{n}", title=title, location="Bengaluru, India",
                                 url=f"https://e.com/{n}", platform="x", raw={"description": DESC, "source": "T", **(raw or {})})
        return JobMatch.objects.create(user=self.user, job=job, score=score, matched=["ROS", "Python"], missing=["Kubernetes"],
                                       details={"missing_required": ["Kubernetes"], "reasons": ["The title fits the roles you are looking for"]}, **kw)


pytestmark = pytest.mark.django_db


# --------------------------------------------------------------- tracker
def test_save_apply_undo_and_history():
    me = Me()
    m = me.match(1)
    st = f"/me/jobs/{m.id}/status"
    assert me.post(st, {"status": "saved"}).status_code == 200
    item = me.get("/me/tracker").json()["items"][0]
    assert item["stage"] == "saved" and item["status"] == "manual"
    me.post(st, {"status": "applied"})
    item = me.get("/me/tracker").json()["items"][0]
    assert item["stage"] == "applied" and item["applied_at"]
    assert me.get("/me/stats").json()["applications"]["submitted"] == 1
    url = f"/me/tracker/{item['id']}"
    r = me.patch(url, {"stage": "interview_scheduled", "interview_at": "2026-12-30T10:00:00+05:30", "notes": "Panel", "note": "HR called"})
    assert r.status_code == 200 and r.json()["interview_at"].startswith("2026-12-30T") and r.json()["notes"] == "Panel"
    assert [h["to_stage"] for h in me.get(url + "/history").json()] == ["interview_scheduled", "applied", "saved"]
    assert me.get("/me/stats").json()["response_rate"] == 1.0
    me.post(st, {"status": "new"})  # undo must not wipe an entry that moved on
    assert Application.objects.get().stage == "interview_scheduled"
    assert me.patch(url, {"stage": "nope"}).status_code == 400
    assert me.patch(url, {"interview_at": "2026-12-30T10:00:00"}).status_code == 422  # no time zone
    assert me.patch(url, {"interview_at": None}).json()["interview_at"] is None


def test_undo_removes_an_untouched_entry():
    me = Me()
    m = me.match(1)
    for s in ("saved", "new"):
        me.post(f"/me/jobs/{m.id}/status", {"status": s})
    assert Application.objects.count() == 0


def test_never_apply_twice():
    me = Me()
    r = me.post("/me/tracker", {"title": "Dev", "company": "Acme", "url": "https://boards.greenhouse.io/acme/jobs/1", "stage": "applied"})
    assert r.status_code == 200
    assert me.post("/me/tracker", {"title": "dev", "company": "ACME"}).status_code == 409
    app = Application.objects.get()
    with pytest.raises(workflow.WorkflowError):  # already applied by hand
        workflow.queue_application(me.user.id, app.job_id, None)
    Application.objects.update(status=AppStatus.AWAITING_REVIEW)
    review = me.get(f"/me/applications/{app.id}/review").json()
    r = me.post(f"/me/applications/{app.id}/decision", {"decision": "approve", "snapshot_hash": review["snapshot_hash"]})
    assert r.status_code == 400 and "won't apply again" in r.json()["detail"]
    Application.objects.update(status=AppStatus.MANUAL, stage="saved")
    assert workflow.queue_application(me.user.id, app.job_id, None).status == "queued"  # a saved job can still be automated


def test_tracker_input_and_csv():
    me = Me()
    assert me.post("/me/tracker", {"title": "T", "company": "C", "url": "http://169.254.169.254/x"}).status_code == 400
    assert me.post("/me/tracker", {"title": "T", "company": "C", "url": "javascript:alert(1)"}).status_code == 400
    me.post("/me/tracker", {"title": "Engineer", "company": '=HYPERLINK("http://evil")'})
    r = me.get("/me/tracker/export.csv")
    assert r["Content-Type"].startswith("text/csv") and "'=HYPERLINK" in r.content.decode("utf-8-sig")


# ------------------------------------------------------------- documents
def test_resume_is_built_from_the_profile_only():
    c = documents.build_resume(PROFILE, company="Globex", title="Robotics Engineer", description=DESC)
    assert c["skills"][:2] == ["Python", "ROS"] or set(c["skills"][:4]) == {"Python", "ROS", "C++", "Linux"}
    assert "Kubernetes" in c["keywords"]["missing"] and "Kubernetes" not in json.dumps({k: v for k, v in c.items() if k != "keywords"})
    assert "ROS navigation" in c["experience"][0]["bullets"][0]  # the relevant bullet moves up
    assert c["experience"][0]["heading"] == ["Robotics Engineer, Acme", "Jan 2023 - Present"]
    assert c["projects"][0]["heading"] == ["Line follower"]
    q = documents.check_resume(c)
    assert q["score"] == 100 and 0 < q["keyword_coverage"] < 100
    empty = documents.build_resume({})
    assert documents.check_resume(empty)["score"] < 20


def test_a_wanted_job_title_is_never_written_as_a_past_job():
    from jobagent.career import coach
    wants = {**PROFILE, "job_titles": ["Data Scientist", "Robotics Engineer"]}
    job = {"company": "Acme", "title": "Data Scientist", "description": "Python and SQL required."}
    c = documents.build_resume(wants, **job)
    assert c["headline"] == "Robotics Engineer" and c["summary"].startswith("Robotics Engineer with 2 years of experience.")
    fresh = {**wants, "experience": "", "job_titles": ["Data Scientist"], "years_experience": 0}
    c = documents.build_resume(fresh, **job)
    assert c["headline"] == "Target role: Data Scientist" and "Looking for a role as Data Scientist" in c["summary"]
    for p in (wants, fresh):
        text = documents.build_message("recruiter_email", p, **job)[0] + coach.cover_letter(p, use_ai=False, **job)["cover_letter"]
        assert "a Data Scientist with" not in text and "as a Data Scientist" not in text and "am a Data Scientist" not in text


def test_ai_email_is_not_dressed_up_as_a_reply(monkeypatch):
    p = ai.Provider("ollama", "m", True)
    monkeypatch.setattr(ai, "chat", lambda pr, system, text, **k: text.replace("Subject: ", "Subject: Re: "))
    text, source = documents.build_message("recruiter_email", PROFILE, company="Acme", title="Robotics Engineer", description=DESC, provider=p)
    assert source == "ai" and text.startswith("Subject: Robotics Engineer at Acme")


def test_guides_are_not_crowded_out_by_embedded_job_adverts():
    me = Me()
    for i in range(8):
        me.match(i, raw={"description": "You will work with customers. " * 40 + "Salary is paid monthly."})
    pending = rag.sync_index(me.user.id)
    rag.store_embeddings(me.user.id, [i for i, _ in pending], [[1.0, 0.1]] * len(pending), "m")
    top = rag.retrieve(me.user.id, "How should I answer salary questions?", [1.0, 0.1], "m")
    assert top[0]["kind"] == "guide" and "salary" in top[0]["title"].lower()
    assert sum(t["kind"] == "job" for t in top) <= 3
    assert not KnowledgeChunk.objects.filter(text__contains="not stated").exists()


def test_ai_wording_cannot_add_facts(monkeypatch):
    p = ai.Provider("ollama", "m", True)
    c = documents.build_resume(PROFILE, title="Robotics Engineer", description=DESC)
    before = json.dumps(c)
    n = 1 + sum(len(e["bullets"]) for e in c["experience"] + c["projects"])
    lies = ["Led 40 engineers at Google using Kubernetes and cut costs by 90%"] * n
    monkeypatch.setattr(ai, "chat_json", lambda *a, **k: {"lines": lies})
    assert documents.polish(c, p) == 0 and json.dumps(c) == before
    fine = [c["summary"], *(b.replace("Built", "Developed") for e in c["experience"] + c["projects"] for b in e["bullets"])]
    monkeypatch.setattr(ai, "chat_json", lambda *a, **k: {"lines": fine})
    assert documents.polish(c, p) == 1 and "Developed a ROS navigation stack" in c["experience"][0]["bullets"][0]
    lost = [t.replace(" that cut travel time by 20%", "") for t in fine]
    monkeypatch.setattr(ai, "chat_json", lambda *a, **k: {"lines": lost})
    assert documents.polish(c, p) == 0  # losing a result is as bad as inventing one
    monkeypatch.setattr(ai, "chat_json", lambda *a, **k: {"lines": ["one"]})
    assert documents.polish(c, p) == 0


def test_document_approval_gates_export():
    me = Me()
    m = me.match(1)
    me.post(f"/me/jobs/{m.id}/status", {"status": "saved"})
    d = me.post("/me/documents", {"kind": "resume", "match_id": m.id}).json()
    url = f"/me/documents/{d['id']}"
    assert d["source"] == "template" and not d["approved"] and d["check"]["score"] == 100
    assert me.get(url + "/export?format=docx").status_code == 409 and me.post(url + "/attach").status_code == 409
    assert me.post(url + "/approve").json()["approved"]
    assert Application.objects.get().stage == "resume_ready"
    r = me.get(url + "/export?format=docx")
    assert r.status_code == 200
    xml = zipfile.ZipFile(io.BytesIO(r.content)).read("word/document.xml").decode()
    assert "Asha Rao" in xml and "ROS navigation" in xml
    assert me.get(url + "/export?format=exe").status_code == 400
    r = me.put(url, {"content": {**d["content"], "summary": "<script>x</script>", "evil": 1}}).json()
    assert not r["approved"] and "evil" not in r["content"]
    assert me.get(url + "/export?format=docx").status_code == 409
    assert "<script>" not in documents.to_html("resume", r["content"])


def test_messages():
    me = Me()
    m = me.match(1, company="Globex")
    for kind in documents.KINDS:
        r = me.post("/me/documents", {"kind": kind, "match_id": m.id})
        assert r.status_code == 200, kind
        text = json.dumps({k: v for k, v in r.json()["content"].items() if k != "keywords"})
        assert "Kubernetes" not in text  # never claims a skill the profile lacks
        if kind == "linkedin_message":
            assert len(r.json()["content"]["text"]) <= 300
        if kind == "statement_of_purpose":  # has a part only the user can write
            assert me.post(f"/me/documents/{r.json()['id']}/approve").status_code == 400
    assert me.post("/me/documents", {"kind": "follow_up"}).status_code == 400
    assert me.post("/me/documents", {"kind": "poem"}).status_code == 422


# ------------------------------------------------------------- assistant
def test_assistant_rules_use_real_rows():
    me = Me()
    me.match(1, 90, company="Globex", raw={"level": "fresher", "salary_max": 600000, "salary_currency": "INR"})
    b = me.match(2, 70, company="Initech", raw={"level": "senior", "salary_max": 240000, "salary_currency": "INR"})
    me.match(3, 60, company="Hidden Co", status="hidden")
    ask = lambda q, **k: me.post("/me/assistant", {"question": q, **k}).json()
    r = ask("Find the best 10 jobs matching my resume")
    assert r["mode"] == "rules" and [j["company"] for j in r["jobs"]] == ["Globex", "Initech"]
    assert [j["company"] for j in ask("Which jobs are suitable for freshers?")["jobs"]] == ["Globex"]
    r = ask("Find jobs with a salary above ₹30,000 per month")
    assert [j["company"] for j in r["jobs"]] == ["Globex"] and "360,000" in r["answer"]
    assert "Kubernetes" in ask("What skills am I missing?")["answer"]
    assert "Kubernetes" in ask("Am I eligible for this position?", match_ids=[b.id])["answer"]
    assert "Globex" in ask("Compare Globex and Initech")["answer"]
    assert "Interview" in ask("Prepare me for this interview", match_ids=[b.id])["answer"]


def test_assistant_search_ai_and_warnings(monkeypatch):
    me = Me()
    me.post("/me/knowledge", {"title": "Globex notes", "text": "The Globex office cafeteria serves dosa on Fridays."})
    r = me.post("/me/assistant", {"question": "When does the cafeteria serve dosa?"}).json()
    assert r["mode"] == "search" and "Fridays" in r["answer"] and r["sources"][0]["title"] == "Globex notes"
    monkeypatch.setattr(ai, "resolve", lambda c="auto": ai.Provider("ollama", "tiny", True))
    monkeypatch.setattr(ai, "chat", lambda *a, **k: "Fridays [1] [9].")
    r = me.post("/me/assistant", {"question": "When does the cafeteria serve dosa?"}).json()
    assert r["mode"] == "ai" and r["answer"] == "Fridays [1] ." and r["warning"] is None and r["model"] == "tiny"
    monkeypatch.setattr(ai, "chat", lambda *a, **k: "You know Kubernetes and earn 95000 [1]")
    assert "kubernetes" in me.post("/me/assistant", {"question": "Tell me about the cafeteria"}).json()["warning"]

    def down(*a, **k):
        raise ai.AIUnavailable("x")
    monkeypatch.setattr(ai, "chat", down)
    assert me.post("/me/assistant", {"question": "When does the cafeteria serve dosa?"}).json()["mode"] == "search"


def test_index_is_private_and_follows_the_data(monkeypatch):
    a, b = Me(), Me("b@x.io", {"skills": ["Java"]})
    doc = a.post("/me/knowledge", {"title": "Secret", "text": "The launch code is banana."}).json()
    rag.sync_index(a.user.id), rag.sync_index(b.user.id)
    assert rag.retrieve(a.user.id, "launch code banana")[0]["title"] == "Secret"
    assert all(p["title"] != "Secret" for p in rag.retrieve(b.user.id, "launch code banana"))
    ids = [i for i, _ in rag.sync_index(a.user.id)]
    assert ids
    rag.store_embeddings(b.user.id, ids, [[1.0, 0.0]] * len(ids), "m")  # another user's id can't write them
    assert not KnowledgeChunk.objects.filter(embedding__isnull=False).exists()
    rag.store_embeddings(a.user.id, ids, [[1.0, 0.0]] * len(ids), "m")
    assert rag.sync_index(a.user.id) == []
    assert rag.retrieve(a.user.id, "zzz", [1.0, 0.0], "m", kinds=("document",))[0]["title"] == "Secret"  # by meaning, no shared word
    assert a.delete(f"/me/knowledge/{doc['id']}").status_code == 200
    rag.sync_index(a.user.id)
    assert not KnowledgeChunk.objects.filter(user=a.user, kind="document").exists()


def test_split_text():
    text = "First sentence here. " * 200
    parts = rag.split_text(text)
    assert all(0 < len(p) <= rag.CHUNK for p in parts) and all(p.endswith(".") for p in parts)
    assert rag.split_text("") == [] and rag.split_text("x" * 5000)[-1]


def test_knowledge_upload():
    me = Me()
    up = lambda name, data: me.c.post("/me/knowledge", {"file": SimpleUploadedFile(name, data), "tags": "a,b", "published_on": "2026-01-02"}, headers=me.h)
    r = up("notes.md", b"# Aptitude\nPractise ratios")
    assert r.status_code == 200 and r.json()["tags"] == ["a", "b"] and r.json()["published_on"] == "2026-01-02"
    assert up("a.exe", b"MZ").status_code == 400 and up("a.pdf", b"not a pdf").status_code == 400 and up("e.txt", b"").status_code == 400
    assert len(me.get("/me/knowledge?q=ratios").json()["documents"]) == 1
    assert me.post("/me/knowledge", {"title": "x", "text": "y", "source_url": "javascript:1"}).status_code == 400


# ------------------------------------------------- filters, gap, settings
def test_job_filters_detail_compare():
    me = Me()
    a = me.match(1, 90, raw={"level": "fresher", "work_mode": "hybrid", "salary_max": 1200000, "salary_min": 600000, "salary_currency": "INR",
                             "posted": timezone.localdate().isoformat()})
    b = me.match(2, 60, raw={"posted": "2020-01-01"}, title="Data Analyst")
    ids = lambda q: [j["id"] for j in me.get("/me/jobs?" + q).json()]
    assert ids("level=fresher") == ids("work_mode=hybrid") == ids("min_salary=1000000&currency=INR") == ids("posted_days=7") == [a.id]
    assert ids("min_salary=1000000&currency=USD") == [] and len(ids("location=bengaluru")) == 2
    d = me.get(f"/me/jobs/{a.id}").json()
    assert d["salary_month_max"] == 100000 and d["description"] == DESC and d["category"] == "Excellent match"
    r = me.get(f"/me/jobs/compare?ids={a.id},{b.id}").json()
    assert r["jobs"][0]["id"] == a.id and "Python" in r["common_skills"]
    assert me.get(f"/me/jobs/compare?ids={a.id}").status_code == 400


def test_skill_gap():
    me = Me()
    g = me.get("/me/skill-gap").json()
    assert "typical requirements for Robotics Engineer" in g["based_on"] and "ROS" in {x["skill"] for x in g["have"]}
    for n in range(3):
        me.match(n)
    g = me.get("/me/skill-gap").json()
    assert g["missing_required"][0] == {"skill": "Kubernetes", "demand": 3} and g["roadmap"][0]["project"]
    assert skillgap.analyze(Me("n@x.io", None).user.id)["based_on"] == "nothing yet"


def test_settings_never_show_keys(monkeypatch):
    me = Me()
    monkeypatch.setenv("AI_PROVIDER", "auto")
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-key")
    monkeypatch.setattr(ai, "ollama_models", lambda refresh=False: [{"name": "nomic-embed-text:latest", "size_gb": .3, "embedding": True},
                                                                   {"name": "llama3.2:3b", "size_gb": 2, "embedding": False}])
    r = me.get("/me/ai")
    assert "super-secret-key" not in r.content.decode()
    assert r.json()["active"] == {"name": "ollama", "model": "llama3.2:3b", "local": True}  # a cloud key alone changes nothing
    assert me.put("/me/ai", {"choice": "gemini"}).json()["active"]["local"] is False
    assert me.put("/me/ai", {"choice": "off"}).json()["active"] is None
    assert me.put("/me/ai", {"choice": "skynet"}).status_code == 422
    assert me.put("/me/match-weights", {"skills": 60}).json()["skills"] == 60
    assert me.get("/me/match-weights").json()["skills"] == 60 and me.put("/me/match-weights", {"skills": 999}).status_code == 400
    assert me.get("/me/ai").json()["choice"] == "off"  # saving weights kept the AI choice
    assert me.get("/me/audit").json()[0]["action"] == "ai_provider_changed"


def test_other_users_get_nothing():
    a, b = Me(), Me("b@x.io")
    m = a.match(1)
    a.post(f"/me/jobs/{m.id}/status", {"status": "saved"})
    app = Application.objects.get().id
    doc = a.post("/me/documents", {"kind": "resume", "match_id": m.id}).json()["id"]
    note = a.post("/me/knowledge", {"title": "t", "text": "x"}).json()["id"]
    calls = [b.get(f"/me/jobs/{m.id}"), b.post(f"/me/jobs/{m.id}/status", {"status": "saved"}), b.patch(f"/me/tracker/{app}", {"notes": "x"}),
             b.get(f"/me/tracker/{app}/history"), b.get(f"/me/documents/{doc}"), b.put(f"/me/documents/{doc}", {"content": {}}),
             b.post(f"/me/documents/{doc}/approve"), b.get(f"/me/documents/{doc}/export"), b.post(f"/me/documents/{doc}/attach"),
             b.delete(f"/me/documents/{doc}"), b.get(f"/me/knowledge/{note}"), b.delete(f"/me/knowledge/{note}"),
             b.post("/me/documents", {"kind": "resume", "match_id": m.id})]
    assert [r.status_code for r in calls] == [404] * len(calls)
    assert b.get("/me/tracker").json()["items"] == [] and b.get("/me/documents").json() == [] and b.get("/me/knowledge").json()["documents"] == []
    assert b.post("/me/assistant", {"question": "Am I eligible for this?", "match_ids": [m.id]}).json()["jobs"] == []


def test_every_private_route_needs_a_token():
    spec = Client().get("/openapi.json").json()
    checked = 0
    for url, ops in spec["paths"].items():
        for method, op in ops.items():
            if op["security"]:
                url = url.replace("{module}", "git").replace("{roadmap_id}", "qa-engineer").replace("{platform}", "x").replace("{key}", "x")
                r = getattr(Client(), method)(re.sub(r"\{\w+\}", "1", url), **JS)
                assert r.status_code == 401, (method, url, r.status_code)
                checked += 1
    assert checked > 45
    public = {u for u, ops in spec["paths"].items() if any(not o["security"] for o in ops.values())}
    assert public <= {"/auth/register", "/auth/login", "/job-categories", "/companies/directory"}


def test_export_and_delete_cover_the_new_tables():
    me = Me()
    m = me.match(1)
    me.post(f"/me/jobs/{m.id}/status", {"status": "saved"})
    me.post("/me/documents", {"kind": "resume"})
    data = me.get("/me/export").json()
    assert data["career_documents"] and data["applications"][0]["stage"] == "saved"
    assert me.c.delete("/me", {"password": "longenough1"}, headers=me.h, **JS).status_code == 200
    assert not CareerDocument.objects.exists() and not ApplicationStageHistory.objects.exists()


def test_skill_gap_ignores_other_kinds_of_engineer():
    me = Me()
    m = me.match(1, title="Experienced Data Engineer")
    m.details = {"missing_required": ["Airflow"]}
    m.save()
    g = me.get("/me/skill-gap?target=Robotics Engineer").json()
    names = [r["skill"] for k in ("have", "missing_required", "missing_optional") for r in g[k]]
    assert "Airflow" not in names and "ROS" in names and g["based_on"] == "typical requirements for Robotics Engineer"


def test_a_forgotten_source_is_added_only_when_the_words_match():
    ps = [{"kind": "guide", "title": "Tests", "url": "", "text": "Learn percentages and ratios daily."},
          {"kind": "guide", "title": "Follow up", "url": "", "text": "Send one short polite message after seven days without a reply."}]
    assert assistant._check("Send one short polite message after seven days.", ps) == ("Send one short polite message after seven days. [2]", None)
    assert "did not say" in assistant._check("Paris is the capital city of France and very pretty.", ps)[1]


def test_question_about_one_job_uses_no_other_advert():
    me = Me()
    a, b = me.match(1, raw={"description": "We build warehouse robots."}), me.match(2, raw={"description": "We build payment software and robots."})
    rag.sync_index(me.user.id)
    got = assistant.passages(me.user.id, "What does this company actually build?", [a.id], None, None)
    assert got[0]["ref"] == str(a.id) and str(b.id) not in {p["ref"] for p in got if p["kind"] == "job"}


def test_local_model_does_not_stay_in_memory(monkeypatch):
    sent = []

    class Answer:
        raise_for_status = staticmethod(lambda: None)
        json = staticmethod(lambda: {"message": {"content": "hi"}, "embeddings": [[1.0]]})

    monkeypatch.delenv("OLLAMA_KEEP_ALIVE", raising=False)
    monkeypatch.setattr(ai, "embed_model", lambda: "m")
    monkeypatch.setattr(ai.httpx, "post", lambda url, json, timeout: sent.append(json["keep_alive"]) or Answer)
    assert ai.chat(ai.Provider("ollama", "m", True), "s", "u") == "hi" and ai.embed(["x"]) == [[1.0]]
    monkeypatch.setenv("OLLAMA_KEEP_ALIVE", "30m")
    ai.chat(ai.Provider("ollama", "m", True), "s", "u")
    assert sent == ["2m", "2m", "30m"]


def test_browser_is_only_installed_when_it_is_missing(monkeypatch, tmp_path):
    from pathlib import Path

    import playwright

    from jobagent import desktop
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(tmp_path))
    ran = []
    monkeypatch.setattr(desktop.subprocess, "run", lambda *a, **k: ran.append(a) or desktop.subprocess.CompletedProcess(a, 0, "", ""))
    desktop.ensure_browser(lambda m: None)
    assert len(ran) == 1
    listed = json.loads((Path(playwright.__file__).parent / "driver/package/browsers.json").read_text(encoding="utf-8"))["browsers"]
    for b in listed:
        d = tmp_path / f"{b['name'].replace('-', '_')}-{b['revision']}"
        d.mkdir()
        (d / "INSTALLATION_COMPLETE").touch()
    desktop.ensure_browser(lambda m: None)
    assert len(ran) == 1
