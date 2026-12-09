# Generated for controlled content-draft human review.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0015_orchestratorworkflow"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ContentDraftReview",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("decision", models.CharField(choices=[("approved", "Onaylandı"), ("rejected", "Reddedildi"), ("changes_requested", "Revizyon istendi")], max_length=30, verbose_name="İnceleme kararı")),
                ("review_note", models.TextField(blank=True, verbose_name="İnceleme notu")),
                ("content_snapshot", models.JSONField(default=dict, verbose_name="İnceleme anındaki içerik")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="İnceleme zamanı")),
                ("content_draft", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="reviews", to="catalog.contentdraft", verbose_name="İçerik taslağı")),
                ("reviewed_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="content_draft_reviews", to=settings.AUTH_USER_MODEL, verbose_name="İncelemeyi yapan")),
            ],
            options={
                "verbose_name": "İçerik taslağı incelemesi",
                "verbose_name_plural": "İçerik taslağı incelemeleri",
                "ordering": ["-created_at", "-id"],
                "indexes": [
                    models.Index(fields=["content_draft", "-created_at"], name="content_draft_review_idx"),
                    models.Index(fields=["decision", "-created_at"], name="content_review_decision_idx"),
                ],
            },
        ),
    ]
