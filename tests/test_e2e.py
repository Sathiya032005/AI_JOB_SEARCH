"""End-to-end against a local form with a real Chromium (skips if not installed)."""
from pathlib import Path

import pytest

pytest.importorskip("playwright")

from asgiref.sync import async_to_sync

from jobagent.applications import workflow as wf
from jobagent.applications.memory import ApplicationMemory
from jobagent.models import AppStatus, User

FORM = Path(__file__).with_name("fixtures_form.html").resolve().as_uri()


@pytest.mark.django_db(transaction=True)
def test_full_flow(tmp_path):
    resume = tmp_path / "cv.pdf"
    resume.write_bytes(b"%PDF-1.4 test")
    u = User.objects.create(email="e2e@x.io", profile={"full_name": "Asha Rao", "email": "asha@example.com"})
    ApplicationMemory(u.id).save("Expected annual salary", "₹4,00,000 per annum")
    job = wf.upsert_job(company="Acme", title="Backend Engineer", location="Pune", url=FORM)
    uid, aid = u.id, wf.queue_application(u.id, job.id, str(resume)).id
    with pytest.raises(wf.WorkflowError):
        wf.queue_application(uid, job.id, str(resume))  # never apply twice
    prepare, submit = async_to_sync(wf.prepare), async_to_sync(wf.submit)

    try:
        assert prepare(aid, uid) == AppStatus.AWAITING_ANSWERS
    except Exception as e:  # browser binaries missing
        if "Executable doesn't exist" in str(e):
            pytest.skip("run `playwright install chromium`")
        raise

    app = wf.get_application(aid, uid)
    qs = {q["question"]: q for q in app.pending_questions}
    assert "Are you willing to relocate?" in qs
    auth = next(q for q in qs.values() if q["sensitive"])  # work authorisation must be asked
    assert app.filled_values  # name/email/ctc auto-filled
    reloc = qs["Are you willing to relocate?"]
    wf.answer_questions(aid, uid, {reloc["field_id"]: {"value": "Yes"},
                                       auth["field_id"]: {"value": "Yes"}})
    with pytest.raises(wf.WorkflowError):
        submit(aid, uid)  # no approval yet
    review = wf.build_review(aid, uid)
    assert review["validation"]["complete"], review["validation"]
    with pytest.raises(wf.WorkflowError):
        wf.decide(aid, uid, "approve", "stale-hash")
    wf.decide(aid, uid, "approve", review["snapshot_hash"])
    # relocation answer is now remembered for future applications
    assert ApplicationMemory(uid).lookup("Open to relocation?").answer == "Yes"

    assert submit(aid, uid) == AppStatus.SUBMITTED
    app = wf.get_application(aid, uid)
    assert app.confirmation_ref == "ACME-12345" and app.submitted_at
    with pytest.raises(wf.WorkflowError):
        submit(aid, uid)  # never submit twice
