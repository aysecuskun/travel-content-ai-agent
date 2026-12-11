# Travel Content AI Agent

A modular, provider-aware travel research and content workflow built with Django. The system combines specialist agents for research, content generation, image discovery, image-rights evidence assessment, and deterministic content quality checks.

The initial scope is destination research in Türkiye. The architecture keeps research evidence, image-rights evidence, workflow decisions, and human review separate and traceable.

## Core components

- **Research Agent** — discovers and evaluates destination sources, then persists candidate and evidence records.
- **Content Agent** — generates structured destination drafts from eligible research sources and preserves source references.
- **Image Agent** — discovers image candidates and collects rights-related evidence. Wikimedia Commons is the currently integrated provider.
- **Copyright Agent** — assesses the completeness and consistency of image-rights evidence. It does not provide legal advice or grant publication permission.
- **Quality Agent** — runs deterministic checks on destination content and returns structured findings and feedback.
- **Orchestrator** — coordinates the specialist agents, applies Candidate Review gates, supports bounded Content-only rework, persists workflow checkpoints, and routes final outcomes to human review.

## Safety boundaries

- Research discovery is not proof that a claim is true.
- Provider metadata or an extracted license statement is not, by itself, proof of image usage rights.
- Copyright assessments are technical evidence assessments, not legal determinations.
- Content drafts remain in `pending_review`.
- `publication_allowed` remains `False`; the workflow does not publish automatically.
- Stale workflow recovery quarantines records for human inspection. It does **not** automatically replay agents. Invoke it only after confirming that the original worker is no longer active.

## License

Copyright 2026 Ayşe Cuşkun.

The original project code and documentation in this repository are licensed under the **Apache License, Version 2.0**. You may use, reproduce, modify, distribute, sublicense, and commercially use the project, subject to the license conditions. When redistributing the project or derivative works, include a copy of the license, mark modified files, and retain applicable original copyright, patent, trademark, and attribution notices.

The Apache License does not grant rights to use the project's name, logos, or branding as trademarks, except as permitted by the license. This license applies to the project's original code and documentation; third-party components, dependencies, and image assets remain subject to their respective licenses and terms.

See [LICENSE](LICENSE) for the full license text and [NOTICE](NOTICE) for attribution information. The authoritative license text is available at https://www.apache.org/licenses/LICENSE-2.0.

## Requirements

- Python version compatible with the pinned dependencies in `requirements.txt`
- Django 5.2.18
- API credentials for the providers used by the selected workflow

## Local setup

1. Create and activate a virtual environment.
2. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and add the required provider credentials: `OPENAI_API_KEY`, `TAVILY_API_KEY`, and `WIKIMEDIA_CONTACT_EMAIL`.
4. Apply migrations:

   ```bash
   python manage.py migrate
   ```

5. Create an administrator if needed:

   ```bash
   python manage.py createsuperuser
   ```

6. Start the local development server:

   ```bash
   python manage.py runserver
   ```

Local settings default to `DJANGO_DEBUG=True`. For deployment, set `DJANGO_DEBUG=False`, provide a strong `DJANGO_SECRET_KEY`, configure `DJANGO_ALLOWED_HOSTS`, and set `DJANGO_CSRF_TRUSTED_ORIGINS` when required. The application refuses to start in non-debug mode without a secret key. **The current repository settings still use SQLite** and do not yet provide a production database URL/backend configuration. Configure and test a supported production database and media storage, enforce HTTPS, and complete the Django deployment checklist before exposing an instance publicly.

Environment variables take precedence over values in `.env`.

## Validation

Run the catalog test suite:

```bash
python manage.py test apps.catalog
```

Run Django's system checks and migration consistency check:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
```

The latest full-suite result reported during development was **789 tests passing on 11 December 2026**. That result predates this documentation-only release-preparation branch. Re-run the full suite and the checks below against the final release candidate; do not treat the earlier result as verification of later changes.

## Workflow durability

The Orchestrator stores workflow state, agent results, transitions, and CatalogItem references in the database. Checkpoints are written during execution.

Candidate Review pauses can be continued with `Orchestrator.resume_after_candidate_reviews(...)` once every review is resolved. This continuation does not rerun Research.

For stale workflows, the recovery helper is:

```python
from datetime import timedelta
from django.utils import timezone
from apps.catalog.services.orchestrator_workflow_store import recover_stale_workflows

recover_stale_workflows(
    stale_before=timezone.now() - timedelta(minutes=30),
)
```

Choose the threshold based on actual workflow duration and run recovery only after confirming that no worker is still processing the workflow. Recovery moves stale records to human review; it is not crash-resume.

## Documentation

Detailed architecture, agent boundaries, policies, and project status are maintained in [the documentation index](docs/README.md).

- [System architecture](docs/architecture/SYSTEM_ARCHITECTURE.md)
- [Workflow](docs/architecture/WORKFLOW.md)
- [Orchestrator Agent](docs/agents/ORCHESTRATOR_AGENT.md)
- [Image rights and security policy](docs/policies/IMAGE_RIGHTS_AND_SECURITY_POLICY.md)
- [Human review and publication safety policy](docs/policies/HUMAN_REVIEW_AND_PUBLICATION_SAFETY.md)
- [Project progress](docs/status/PROJECT_PROGRESS.md)

## Current scope and limitations

The Research Agent and Orchestrator currently support destination workflows. The Quality Agent currently assesses destination content. Wikimedia Commons is the integrated image provider. Broader item types, additional image providers, creator/photographer registry, production deployment configuration, and automatic crash-resume are not claimed as implemented.

Seyahat Ajandası is a separate application and is not included in this repository.