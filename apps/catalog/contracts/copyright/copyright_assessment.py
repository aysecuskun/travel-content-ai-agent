"""Versioned contract for Copyright Agent assessment results."""

from typing import Literal

from pydantic import Field, model_validator

from apps.catalog.contracts.copyright.base import ContractModel


AssessmentDecision = Literal["ACCEPT", "REVIEW", "REJECT"]
RiskLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]

CheckStatus = Literal[
    "PASS",
    "FAIL",
    "UNKNOWN",
    "CONFLICT",
    "NOT_APPLICABLE",
]


class AssessmentCheck(ContractModel):
    """Result of one deterministic copyright-policy check."""

    check_name: str
    status: CheckStatus
    reason: str = ""
    evidence_ids: list[int] = Field(default_factory=list)


class AssessmentFinding(ContractModel):
    """A finding that explains a risk or policy concern."""

    finding_code: str
    severity: RiskLevel
    description: str
    evidence_ids: list[int] = Field(default_factory=list)


class CopyrightAssessment(ContractModel):
    """Copyright Agent assessment; never a publication authorization."""

    contract_name: Literal["CopyrightAssessment"] = (
        "CopyrightAssessment"
    )
    contract_version: Literal["1.0.0"] = "1.0.0"

    candidate_id: int = Field(gt=0)
    recommendation: AssessmentDecision
    risk_level: RiskLevel

    review_required: bool = True
    publication_allowed: Literal[False] = False

    checks: list[AssessmentCheck] = Field(default_factory=list)
    findings: list[AssessmentFinding] = Field(default_factory=list)

    evidence_ids: list[int] = Field(default_factory=list)

    agent_name: str = "copyright_agent"
    agent_version: str
    policy_version: str

    assessment_hash: str | None = None

    @model_validator(mode="after")
    def validate_assessment(self):
        if not self.review_required:
            raise ValueError(
                "İlk sürümde insan incelemesi zorunludur."
            )

        if self.publication_allowed is not False:
            raise ValueError(
                "Copyright Agent doğrudan yayın izni veremez."
            )

        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError(
                "evidence_ids içerisinde tekrar eden kayıt bulunamaz."
            )

        if any(evidence_id <= 0 for evidence_id in self.evidence_ids):
            raise ValueError(
                "evidence_ids pozitif kimliklerden oluşmalıdır."
            )

        if self.recommendation == "REJECT" and not self.findings:
            raise ValueError(
                "REJECT önerisi en az bir bulgu içermelidir."
            )

        return self