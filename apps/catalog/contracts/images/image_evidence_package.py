
"""Validated data contracts for image-rights evidence handoff.

These contracts carry persisted image metadata, evidence references and
the preliminary rights-verification result to the Copyright Agent.

They do not collect evidence, verify legal rights or make approval decisions.
"""
from typing import Any
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


EvidenceType = Literal[
    "provider_metadata",
    "source_page",
    "revision_history",
    "author_profile",
    "original_publication",
    "explicit_permission",
    "license_terms",
    "other",
]

CollectionStatus = Literal[
    "collected",
    "failed",
    "unavailable",
]

EvidenceCollectionStatus = Literal[
    "not_started",
    "complete",
    "partial",
    "failed",
]

VerificationDecision = Literal[
    "accept",
    "review",
    "reject",
]


class ContractBase(BaseModel):
    """Shared configuration for immutable, strict contract objects."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )


class ImageData(ContractBase):
    """Identity and technical properties of the image."""

    image_url: str
    file_hash_sha256: Optional[str] = None
    width: Optional[int] = Field(default=None, gt=0)
    height: Optional[int] = Field(default=None, gt=0)
    file_format: Optional[str] = None


class SourceData(ContractBase):
    """Image provider and original source information."""

    provider: str
    provider_image_id: str
    source_page_url: str
    title: str


class CreatorData(ContractBase):
    """Creator and rights-holder information reported for the image."""

    photographer_name: Optional[str] = None
    rights_holder: Optional[str] = None


class LicenseData(ContractBase):
    """License information reported for the image."""

    code: Optional[str] = None
    name: Optional[str] = None
    url: Optional[str] = None


class AttributionData(ContractBase):
    """Attribution requirements and supplied attribution text."""

    required: Optional[bool] = None
    text: str = ""


class PermissionClaims(ContractBase):
    """Permission claims recorded in image metadata.

    These values are reported claims, not independent proof of permission.
    """

    commercial_use_allowed: Optional[bool] = None
    modification_allowed: Optional[bool] = None
    permission_evidence_url: Optional[str] = None


class EvidenceRecordReference(ContractBase):
    """Reference to one persisted image-rights evidence record."""

    evidence_id: int = Field(gt=0)
    evidence_type: EvidenceType
    source_url: str
    source_name: str
    collection_status: CollectionStatus
    content_sha256: Optional[str] = None
    evidence_sha256: str
    integrity_valid: bool
    usable_for_verification: bool
    claims: dict[str, Any] = Field(default_factory=dict)


class EvidenceData(ContractBase):
    """Evidence references and overall collection status."""

    records: list[EvidenceRecordReference]
    total_count: int = Field(ge=0)
    collection_status: EvidenceCollectionStatus

    @model_validator(mode="after")
    def validate_total_count(self):
        if self.total_count != len(self.records):
            raise ValueError(
                "total_count must match the number of evidence records."
            )
        return self


class IntegrityData(ContractBase):
    """Integrity summary for the evidence records."""

    all_collected_records_valid: bool
    failed_record_ids: list[int]


class PreliminaryAssessment(ContractBase):
    """Persisted preliminary verification result."""

    decision: VerificationDecision
    verifier_version: str
    policy_version: str
    reasons: list[str]


class ImageEvidencePackage(ContractBase):
    """Complete evidence handoff package for the Copyright Agent."""

    candidate_id: int = Field(gt=0)

    image: ImageData
    source: SourceData
    creator: CreatorData
    license: LicenseData
    attribution: AttributionData
    reported_permissions: PermissionClaims

    evidence: EvidenceData
    integrity: IntegrityData
    preliminary_assessment: PreliminaryAssessment
