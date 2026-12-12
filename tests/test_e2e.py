"""End-to-end against a local form with a real Chromium (skips if not installed)."""
import asyncio
from pathlib import Path

import pytest

pytest.importorskip("playwright")

from jobagent import workflow as wf
from jobagent.db import AppStatus, SessionLocal, User, init_db
from jobagent.memory import ApplicationMemory

FORM = Path(__file__).with_name("fixtures_form.html").resolve().as_uri()


def test_full_flow(tmp_path):
    init_db()
    resume = tmp_path / "cv.pdf"
    resume.write_bytes(b"%PDF-1.4 test")
    with SessionLocal() as db:
        u = User(email="e2e@x.io", profile={"full_name": "Asha Rao", "email": "asha@example.com"})
        db.add(u); db.commit()
        ApplicationMemory(db, u.id).save("Expected annual salary", "₹4,00,000 per annum")
        job = wf.upsert_job(db, company="Acme", title="Backend Engineer", location="Pune", url=FORM)
        app = wf.queue_application(db, u.id, job.id, str(resume))
        with pytest.raises(wf.WorkflowError):
            wf.queue_application(db, u.id, job.id, str(resume))  # never apply twice
        uid, aid = u.id, app.id

    try:
        assert asyncio.run(wf.prepare(aid, uid)) == AppStatus.AWAITING_ANSWERS
    except Exception as e:  # browser binaries missing
        if "Executable doesn't exist" in str(e):
            pytest.skip("run `playwright install chromium`")
        raise

    with SessionLocal() as db:
        app = wf._get(db, aid, uid)
        qs = {q["question"]: q for q in app.pending_questions}
        assert "Are you willing to relocate?" in qs
        auth = next(q for q in qs.values() if q["sensitive"])  # work authorisation must be asked
        assert app.filled_values  # name/email/ctc auto-filled
        reloc = qs["Are you willing to relocate?"]
        wf.answer_questions(db, aid, uid, {reloc["field_id"]: {"value": "Yes"},
                                           auth["field_id"]: {"value": "Yes"}})
        with pytest.raises(wf.WorkflowError):
            asyncio.run(wf.submit(aid, uid))  # no approval yet
        review = wf.build_review(db, aid, uid)
        assert review["validation"]["complete"], review["validation"]
        with pytest.raises(wf.WorkflowError):
            wf.decide(db, aid, uid, "approve", "stale-hash")
        wf.decide(db, aid, uid, "approve", review["snapshot_hash"])
        # relocation answer is now remembered for future applications
        assert ApplicationMemory(db, uid).lookup("Open to relocation?").answer == "Yes"

    assert asyncio.run(wf.submit(aid, uid)) == AppStatus.SUBMITTED
    with SessionLocal() as db:
        app = wf._get(db, aid, uid)
        assert app.confirmation_ref == "ACME-12345" and app.submitted_at
