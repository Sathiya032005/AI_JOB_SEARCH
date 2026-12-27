import json
import sqlite3

import pytest
from django.core.management import call_command

from jobagent.applications.workflow import queue_application, upsert_job
from jobagent.models import Application, AppStatus, User

# Column layout written by the earlier SQLite version.
OLD = """
create table users (id integer primary key, email text, password_hash text, profile json, created_at datetime);
create table jobs (id integer primary key, canonical_key text, company text, title text, location text, url text,
                   platform text, match_score float, raw json);
create table applications (id integer primary key, user_id int, job_id int, status text, resume_path text,
    cover_letter text, form_schema json, filled_values json, pending_questions json, confirmation_ref text,
    failure_reason text, submitted_at datetime, updated_at datetime);
"""


@pytest.mark.django_db(transaction=True)
def test_import_from_sqlite(tmp_path, settings):
    resume = tmp_path / "data" / "resumes" / "7" / "cv.pdf"
    resume.parent.mkdir(parents=True)
    resume.write_bytes(b"%PDF-1.4")
    db = sqlite3.connect(tmp_path / "jobagent.db")
    db.executescript(OLD)
    now = "2026-12-13 10:00:00.000000"
    db.execute("insert into users values (7, 'a@x.io', 'pbkdf2_sha256$1$00$00', ?, ?)",
               (json.dumps({"full_name": "A B"}), now))
    db.execute("insert into jobs values (3, 'k', 'Acme', 'Dev', null, 'https://x.io/j', 'company_site', null, '{}')")
    db.execute("insert into applications values (5, 7, 3, 'SUBMITTED', ?, null, '[]', '{}', '[]', 'REF1', null, ?, ?)",
               (str(resume), now, now))
    db.commit()
    db.close()

    call_command("import_sqlite", tmp_path / "jobagent.db", verbosity=0)

    user = User.objects.get(pk=7)
    assert user.profile == {"full_name": "A B"} and user.password.startswith("legacy_pbkdf2$")
    app = Application.objects.get(pk=5)
    assert app.status == AppStatus.SUBMITTED and app.confirmation_ref == "REF1"
    from jobagent.config import settings as app_settings
    assert app.resume_path.startswith(str(app_settings.data_dir.resolve()))
    # New rows get ids after the imported ones.
    assert User.objects.create(email="b@x.io").id > 7
    assert queue_application(7, upsert_job(company="N", title="T", location="", url="https://x.io/2").id, None).id > 5
