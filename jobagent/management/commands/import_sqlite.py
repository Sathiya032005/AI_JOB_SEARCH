"""Copy data from the earlier SQLite version into PostgreSQL. The SQLite file is not changed."""
import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import connection, models, transaction

from jobagent import models as m
from jobagent.config import settings

ORDER = [m.User, m.Job, m.Application, m.UserApplicationAnswer, m.UserPlatformCredential, m.UserPlatformSession,
         m.UserConsentRecord, m.ApplicationReviewRecord, m.JobMatch, m.UserSearchPreference]


def convert(model, row: dict) -> dict:
    out = {}
    for f in model._meta.concrete_fields:
        old = "password_hash" if model is m.User and f.column == "password" else f.column
        if old not in row:
            continue
        v = row[old]
        if v is not None:
            if isinstance(f, models.JSONField):
                v = json.loads(v)
            elif isinstance(f, models.DateTimeField):
                v = datetime.fromisoformat(v).replace(tzinfo=timezone.utc)
            elif isinstance(f, models.BooleanField):
                v = bool(v)
        out[f.attname] = v
    if model is m.User:
        old_hash = out.get("password") or ""
        out["password"] = old_hash.replace("pbkdf2_sha256$", "legacy_pbkdf2$", 1) if old_hash else "!"
    if model is m.Application:
        out["status"] = m.AppStatus[out["status"]]  # the old version stored the name, e.g. "QUEUED"
    return out


class Command(BaseCommand):
    help = "Import an old jobagent.db (SQLite) into PostgreSQL"

    def add_arguments(self, parser):
        parser.add_argument("database", type=Path)
        parser.add_argument("--files", type=Path, help="old data folder holding resumes (default: ./data next to it)")

    def handle(self, database: Path, files: Path | None, **_):
        if not database.is_file():
            raise CommandError(f"No such file: {database}")
        if m.User.objects.exists():
            raise CommandError("PostgreSQL already has accounts; import only into an empty database")
        old_dir = ((files or database.resolve().parent / "data") / "resumes").resolve()
        new_dir = (Path(settings.data_dir) / "resumes").resolve()
        source = sqlite3.connect(f"file:{database.resolve().as_posix()}?mode=ro", uri=True)
        source.row_factory = sqlite3.Row
        try:
            tables = {r[0] for r in source.execute("select name from sqlite_master where type='table'")}
            with transaction.atomic():
                for model in ORDER:
                    name = model._meta.db_table
                    if name not in tables:
                        continue
                    rows = [convert(model, dict(r)) for r in source.execute(f'select * from "{name}"')]
                    for data in rows:
                        path = data.get("resume_path")
                        if path and Path(path).resolve().is_relative_to(old_dir):
                            data["resume_path"] = str(new_dir / Path(path).resolve().relative_to(old_dir))
                        model.objects.create(**data)
                    if rows:
                        self.stdout.write(f"{name}: {len(rows)}")
                with connection.cursor() as cur:  # ids were copied, so move the counters past them
                    for sql in connection.ops.sequence_reset_sql(no_style(), ORDER):
                        cur.execute(sql)
        finally:
            source.close()
        if old_dir.is_dir() and old_dir != new_dir:
            shutil.copytree(old_dir, new_dir, dirs_exist_ok=True)
            self.stdout.write("resume files copied")
        self.stdout.write(self.style.SUCCESS("Import finished"))
