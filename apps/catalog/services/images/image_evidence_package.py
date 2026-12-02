
"""Versioned data contract for Image Agent -> Copyright Agent handoff.

This contract transports image metadata, evidence references and preliminary
technical assessment. It does not represent legal approval or verified
ownership.
"""

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


ContractDecision = Literal["ACCEPT", "REVIEW", "REJECT"]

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


class ContractModel(BaseModel):
    """Base configuration shared by all contract models."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
    )


class ImageData(ContractModel):
    image_url: str
    file_hash_sha256: str | None = None
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    file_format: str | None = None


class SourceData(ContractModel):
    provider: str
    provider_image_id: str
    source_page_url: str
    title: str = ""


class CreatorData(ContractModel):
    photographer_name: str | None = None
    rights_holder: str | None = None
    profile_urls: list[str] = Field(default_factory=list)


class LicenseData(ContractModel):
    code: str | None = None
    name: str | None = None
    url: str | None = None


class AttributionData(ContractModel):
    required: bool | None = None
    text: str = ""


class PermissionClaims(ContractModel):
    """Permission values reported by providers or evidence sources.

    These values are claims, not independently verified legal permissions.
    """

    commercial_use_allowed: bool | None = None
    modification_allowed: bool | None = None
    permission_evidence_url: str | None = None


class EvidenceRecordReference(ContractModel):
    evidence_id: int = Field(gt=0)
    evidence_type: EvidenceType
    source_url: str = ""
    source_name: str = ""
    collection_status: CollectionStatus
    content_sha256: str | None = None
    evidence_sha256: str
    integrity_valid: bool
    usable_for_verification: bool


class EvidenceData(ContractModel):
    records: list[EvidenceRecordReference] = Field(
        default_factory=list
    )
    total_count: int = Field(ge=0)
    collection_status: Literal[
        "complete",
        "partial",
        "failed",
        "not_started",
    ]

    @model_validator(mode="after")
    def validate_record_count(self):
        if self.total_count != len(self.records):
            raise ValueError(
                "total_count, records listesinin uzunluğuyla eşleşmelidir."
            )

        evidence_ids = [
            record.evidence_id for record in self.records
        ]

        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError(
                "Aynı evidence_id bir pakette birden fazla bulunamaz."
            )

        for record in self.records:
            if record.usable_for_verification and (
                not record.integrity_valid
                or record.collection_status != "collected"
            ):
                raise ValueError(
                    "Bütünlüğü geçersiz veya toplanmamış kanıt "
                    "doğrulama için kullanılabilir olarak işaretlenemez."
                )

        return self


class IntegrityData(ContractModel):
    all_collected_records_valid: bool
    failed_record_ids: list[int] = Field(default_factory=list)


class PreliminaryAssessment(ContractModel):
    decision: ContractDecision
    verifier_version: str
    policy_version: str
    reasons: list[str] = Field(default_factory=list)


class ImageEvidencePackage(ContractModel):
    """Versioned handoff package from Image Agent to Copyright Agent."""

    contract_name: Literal["ImageEvidencePackage"] = (
        "ImageEvidencePackage"
    )
    contract_version: Literal["1.0.0"] = "1.0.0"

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

    @model_validator(mode="after")
    def validate_integrity_summary(self):
        invalid_collected_ids = [
            record.evidence_id
            for record in self.evidence.records
            if (
                record.collection_status == "collected"
                and not record.integrity_valid
            )
        ]

        if self.integrity.all_collected_records_valid and invalid_collected_ids:
            raise ValueError(
                "Geçersiz kanıtlar varken tüm kanıtlar geçerli "
                "olarak işaretlenemez."
            )

        if not set(invalid_collected_ids).issubset(
            set(self.integrity.failed_record_ids)
        ):
            raise ValueError(
                "Bütünlüğü geçersiz kanıtların ID'leri "
                "failed_record_ids içerisinde bulunmalıdır."
            )

        return self
