# Generated for persisted Orchestrator human review decisions.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0016_contentdraftreview"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="OrchestratorWorkflowReview",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("decision", models.CharField(choices=[("APPROVED", "Onaylandı"), ("REJECTED", "Reddedildi"), ("CHANGES_REQUESTED", "Revizyon istendi")], max_length=30, verbose_name="İnceleme kararı")),
                ("review_note", models.TextField(blank=True, verbose_name="İnceleme notu")),
                ("request_snapshot", models.JSONField(default=dict, verbose_name="İnceleme isteğinin karar anındaki kopyası")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Karar zamanı")),
                ("reviewed_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="orchestrator_workflow_reviews", to=settings.AUTH_USER_MODEL, verbose_name="İncelemeyi yapan")),
                ("workflow", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="human_review_decisions", to="catalog.orchestratorworkflow", verbose_name="İş akışı")),
            ],
            options={
                "verbose_name": "İş akışı insan incelemesi",
                "verbose_name_plural": "İş akışı insan incelemeleri",
                "ordering": ["-created_at", "-id"],
                "indexes": [
                    models.Index(fields=["workflow", "-created_at"], name="workflow_review_history_idx"),
                    models.Index(fields=["decision", "-created_at"], name="workflow_review_decision_idx"),
                ],
            },
        ),
    ]
