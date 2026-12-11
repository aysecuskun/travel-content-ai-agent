# Preserve the source classifications used by the research pipeline.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0017_orchestratorworkflowreview"),
    ]

    operations = [
        migrations.AlterField(
            model_name="discoveryevidence",
            name="source_type",
            field=models.CharField(
                choices=[
                    ("official", "Resmî web sitesi"),
                    ("government", "Kamu kurumu"),
                    ("academic", "Akademik kaynak"),
                    ("encyclopedia", "Ansiklopedi"),
                    ("travel_platform", "Seyahat platformu"),
                    ("review_platform", "Değerlendirme platformu"),
                    ("travel_blog", "Seyahat blogu"),
                    ("news", "Haber kaynağı"),
                    ("social_media", "Sosyal medya"),
                    ("other", "Diğer"),
                ],
                default="other",
                max_length=30,
                verbose_name="Kaynak türü",
            ),
        ),
    ]
