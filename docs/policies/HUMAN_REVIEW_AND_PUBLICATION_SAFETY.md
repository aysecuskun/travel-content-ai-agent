# Human Review and Publication Safety Policy

## Content drafts
- Generated drafts enter `pending_review`.
- Only active staff reviewers may record decisions through the content review service.
- Supported decisions: `approved`, `rejected`, and `changes_requested`.
- Rejection and revision requests require a reason.
- Each decision records reviewer, timestamp, reason, decision, and a snapshot of the reviewed content.
- Review history is append-only and cannot be edited or deleted through the application admin.
- Resolved content is read-only in Django admin; changed content must be resubmitted as a pending version.

## Image rights
- Copyright Agent recommendations are technical assessments, not human approvals.
- A current explicit `ImageCopyrightReview.APPROVED` record is required for image export.
- Missing, rejected, or stale review records block export.
- Human approval does not override policy evaluation, rights verification, evidence integrity, or missing permissions.
- Automatic rights-verification `ACCEPT` remains disabled.

## Quality and workflow
- Quality PASS is not content approval.
- Human review does not itself publish content or enable publication.
- Orchestrator review requests support explicit APPROVED, REJECTED, and CHANGES_REQUESTED decisions. Decisions are immutable audit records; recording a decision does not resume or replay the workflow.
- `publication_allowed` remains false.

These controls are technical governance measures, not a legal guarantee of ownership, license validity, or permission for every use.

- Review history is protected against modification and deletion through the application services and Django admin.
- These are application-level safeguards, not database-level tamper-proof guarantees. Direct database access and bulk ORM operations may bypass model-level protections.
