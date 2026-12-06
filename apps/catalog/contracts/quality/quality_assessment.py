
"""Versioned contract for Quality Agent assessments.

Quality Agent evaluates outputs from specialist agents.
It reports findings and proposes corrective feedback.
The Orchestrator owns retries, routing and workflow decisions.

This contract never grants publication permission.
"""

from typing import Literal

from pydantic import Field, model_validator

from apps.catalog.contracts.quality.base import ContractModel


QUALITY_AGENT_NAME = "quality_agent"
QUALITY_AGENT_VERSION = "0.1.0"
QUALITY_POLICY_VERSION = "1.0.0"


QualityDecision = Literal[
    "PASS",
    "REWORK",
    "REVIEW",
    "FAIL",
]

QualityRiskLevel = Literal[
    "LOW",
    "MEDIUM",
    "HIGH",
    "CRITICAL",
]

QualityCheckStatus = Literal[
    "PASS",
    "FAIL",
    "UNKNOWN",
    "NOT_APPLICABLE",
]

QualitySeverity = Literal[
    "INFO",
    "LOW",
    "MEDIUM",
    "HIGH",
    "CRITICAL",
]

QualityCategory = Literal[
    "RESEARCH",
    "CONTENT",
    "IMAGE",
    "COPYRIGHT",
    "WORKFLOW",
]

QualityEvaluator = Literal[
    "DETERMINISTIC",
    "LLM",
    "HUMAN",
]

TargetAgent = Literal[
    "research_agent",
    "content_agent",
    "image_agent",
    "copyright_agent",
    "orchestrator",
]


class QualityCheck(ContractModel):
    """A single quality check performed on an output."""

    check_name: str = Field(min_length=1, max_length=128)

    category: QualityCategory
    status: QualityCheckStatus
    evaluator: QualityEvaluator

    reason: str = Field(min_length=1, max_length=2000)

    evidence_refs: list[str] = Field(default_factory=list)

    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


class QualityFinding(ContractModel):
    """A detected quality issue or noteworthy observation."""

    finding_code: str = Field(min_length=1, max_length=128)

    category: QualityCategory
    severity: QualitySeverity

    description: str = Field(min_length=1, max_length=3000)

    affected_agent: TargetAgent | None = None

    evidence_refs: list[str] = Field(default_factory=list)


class QualityFeedback(ContractModel):
    """A corrective instruction proposed for the Orchestrator."""

    target_agent: TargetAgent

    instruction: str = Field(min_length=1, max_length=3000)

    reason: str = Field(min_length=1, max_length=2000)

    related_finding_codes: list[str] = Field(
        default_factory=list,
    )

    priority: Literal[
        "LOW",
        "MEDIUM",
        "HIGH",
        "CRITICAL",
    ] = "MEDIUM"


class QualityAssessment(ContractModel):
    """Structured quality assessment for an agent or workflow output."""

    contract_name: Literal["QualityAssessment"] = "QualityAssessment"
    contract_version: Literal["1.0.0"] = "1.0.0"

    assessment_id: str = Field(min_length=1, max_length=128)

    workflow_id: str | None = Field(
        default=None,
        max_length=128,
    )

    subject_type: Literal[
        "DESTINATION_CONTENT",
        "IMAGE_CANDIDATE",
        "WORKFLOW",
    ]

    subject_id: str = Field(min_length=1, max_length=128)

    iteration: int = Field(default=0, ge=0)

    decision: QualityDecision
    risk_level: QualityRiskLevel

    checks: list[QualityCheck] = Field(default_factory=list)
    findings: list[QualityFinding] = Field(default_factory=list)
    feedback: list[QualityFeedback] = Field(default_factory=list)

    review_required: bool = True

    # Quality Agent cannot authorize publication.
    publication_allowed: Literal[False] = False

    agent_name: Literal["quality_agent"] = QUALITY_AGENT_NAME
    agent_version: str = QUALITY_AGENT_VERSION
    policy_version: str = QUALITY_POLICY_VERSION

    @model_validator(mode="after")
    def validate_assessment(self):
        finding_codes = [
            finding.finding_code
            for finding in self.findings
        ]

        if len(finding_codes) != len(set(finding_codes)):
            raise ValueError(
                "Finding kodları benzersiz olmalıdır."
            )

        if self.decision in {"REWORK", "FAIL"} and not self.findings:
            raise ValueError(
                "REWORK ve FAIL kararları için en az bir bulgu zorunludur."
            )

        if self.decision == "REWORK" and not self.feedback:
            raise ValueError(
                "REWORK kararı için en az bir feedback talimatı zorunludur."
            )

        if self.decision in {"REVIEW", "FAIL"} and not self.review_required:
            raise ValueError(
                "REVIEW ve FAIL kararlarında insan incelemesi zorunludur."
            )

        for feedback_item in self.feedback:
            unknown_codes = (
                set(feedback_item.related_finding_codes)
                - set(finding_codes)
            )

            if unknown_codes:
                raise ValueError(
                    "Feedback, değerlendirmede bulunmayan finding "
                    f"kodlarına referans veremez: {sorted(unknown_codes)}"
                )

        if self.publication_allowed is not False:
            raise ValueError(
                "Quality Agent yayın izni veremez."
            )

        return self
