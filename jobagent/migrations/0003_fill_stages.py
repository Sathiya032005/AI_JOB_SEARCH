"""Place existing applications and 'I applied' marks in the tracker. Adds rows, never removes any."""
from django.db import migrations
from django.db.models import F


def forward(apps, _):
    Application = apps.get_model("jobagent", "Application")
    JobMatch = apps.get_model("jobagent", "JobMatch")
    Application.objects.filter(status="submitted").update(stage="applied")
    Application.objects.filter(status="cancelled").update(stage="archived")
    JobMatch.objects.update(first_seen=F("found_at"))
    for m in JobMatch.objects.filter(status="applied").iterator():
        a, created = Application.objects.get_or_create(
            user_id=m.user_id, job_id=m.job_id,
            defaults={"status": "manual", "stage": "applied", "submitted_at": m.found_at})
        if not created and a.stage != "applied":
            Application.objects.filter(pk=a.pk).update(stage="applied")


class Migration(migrations.Migration):
    dependencies = [("jobagent", "0002_career_platform")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
