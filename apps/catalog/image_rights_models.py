
"""Evidence collection and verification records for image usage rights."""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class ImageRightsEvidence(models.Model):
    """Immutable record of a collected image-rights evidence item."""

    class EvidenceType(models.TextChoices):
        PROVIDER_METADATA = "provider_metadata", "Provider metadata"
        SOURCE_PAGE = "source_page", "Original source page"
        REVISION_HISTORY = "revision_history", "Revision history"
        AUTHOR_PROFILE = "author_profile", "Author profile"
        ORIGINAL_PUBLICATION = "original_publication", "Original publication"
        EXPLICIT_PERMISSION = "explicit_permission", "Explicit permission"
        LICENSE_TERMS = "license_terms", "License terms"
        OTHER = "other", "Other evidence"

    class CollectionStatus(models.TextChoices):
        COLLECTED = "collected", "Collected"
        FAILED = "failed", "Collection failed"
        UNAVAILABLE = "unavailable", "Unavailable"

    image_candidate = models.ForeignKey(
        "catalog.ImageCandidate",
        on_delete=models.PROTECT,
        related_name="rights_evidence_records",
    )

    evidence_type = models.CharField(
        max_length=40,
        choices=EvidenceType.choices,
    )

    source_url = models.URLField(
        max_length=2000,
        blank=True,
    )

    source_name = models.CharField(
        max_length=255,
        blank=True,
    )

    collection_status = models.CharField(
        max_length=20,
        choices=CollectionStatus.choices,
        default=CollectionStatus.COLLECTED,
    )

    http_status = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )

    content_sha256 = models.CharField(
        max_length=64,
        blank=True,
    )

    evidence_sha256 = models.CharField(
        max_length=64,
        blank=True,
        editable=False,
    )

    content_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    claims = models.JSONField(
        default=dict,
        blank=True,
    )

    collector_name = models.CharField(
        max_length=100,
        blank=True,
    )

    collector_version = models.CharField(
        max_length=30,
        blank=True,
    )

    collection_note = models.TextField(
        blank=True,
    )

    collected_at = models.DateTimeField(
        default=timezone.now,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["image_candidate", "evidence_type"],
                name="img_rights_ev_type_idx",
            ),
            models.Index(
                fields=["collection_status"],
                name="img_rights_ev_status_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.get_evidence_type_display()} "
            f"for image candidate #{self.image_candidate_id}"
        )

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Hak kanıtı kayıtları değiştirilemez. "
                "Yeni bir kanıt kaydı oluşturun."
            )

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Hak kanıtı kayıtları silinemez."
        )


class ImageRightsVerification(models.Model):
    """Immutable, evidence-based rights verification result."""

    class Decision(models.TextChoices):
        ACCEPT = "accept", "Accept"
        REVIEW = "review", "Needs review"
        REJECT = "reject", "Reject"

    image_candidate = models.ForeignKey(
        "catalog.ImageCandidate",
        on_delete=models.PROTECT,
        related_name="rights_verifications",
    )

    decision = models.CharField(
        max_length=10,
        choices=Decision.choices,
    )

    verifier_name = models.CharField(
        max_length=100,
    )

    verifier_version = models.CharField(
        max_length=30,
    )

    policy_version = models.CharField(
        max_length=30,
    )

    metadata_snapshot = models.JSONField(
        default=dict,
    )

    evidence_snapshot = models.JSONField(
        default=list,
    )

    checks = models.JSONField(
        default=dict,
    )

    reasons = models.JSONField(
        default=list,
    )

    verified_at = models.DateTimeField(
        default=timezone.now,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["image_candidate", "decision"],
                name="img_rights_ver_dec_idx",
            ),
            models.Index(
                fields=["verifier_version", "policy_version"],
                name="img_rights_ver_version_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.get_decision_display()} "
            f"for image candidate #{self.image_candidate_id}"
        )

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Hak doğrulama kayıtları değiştirilemez. "
                "Yeni bir doğrulama kaydı oluşturun."
            )

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Hak doğrulama kayıtları silinemez."
        )
