"""Copyright Agent orchestration service.

Consumes the evidence package produced by Image Agent, evaluates it
and persists the immutable assessment.

This agent does not collect evidence, repeat rights verification
or authorize publication.
"""

from dataclasses import dataclass
from typing import Optional

from apps.catalog.contracts.images.image_evidence_package import (
    ImageEvidencePackage,
)
from apps.catalog.contracts.copyright.copyright_assessment import (
    CopyrightAssessment,
)
from apps.catalog.services.copyright_assessment_engine import (
    COPYRIGHT_AGENT_NAME,
    COPYRIGHT_AGENT_VERSION,
    assess_image_evidence_package,
)
from apps.catalog.services.copyright_assessment_service import (
    persist_copyright_assessment,
)


class CopyrightAgentError(Exception):
    """Raised when the Copyright Agent workflow cannot be completed."""


@dataclass(frozen=True)
class CopyrightAgentResult:
    """Result of evaluating and persisting one image evidence package."""

    candidate_id: int
    verification_id: Optional[int]
    assessment_id: int
    recommendation: str
    risk_level: str
    assessment: CopyrightAssessment
    assessment_record: object
    agent_name: str = COPYRIGHT_AGENT_NAME
    agent_version: str = COPYRIGHT_AGENT_VERSION


class CopyrightAgent:
    """Coordinates assessment and persistence of image-rights evidence."""

    name = COPYRIGHT_AGENT_NAME
    version = COPYRIGHT_AGENT_VERSION

    def process_evidence_package(
        self,
        package: ImageEvidencePackage,
        *,
        verification_id: Optional[int] = None,
    ) -> CopyrightAgentResult:
        """Assess an evidence package and persist its assessment."""

        if not isinstance(package, ImageEvidencePackage):
            raise CopyrightAgentError(
                "Copyright Agent yalnızca ImageEvidencePackage kabul eder."
            )

        try:
            assessment = assess_image_evidence_package(package)

        except Exception as exc:
            raise CopyrightAgentError(
                f"Copyright değerlendirmesi başarısız: {exc}"
            ) from exc

        if not isinstance(assessment, CopyrightAssessment):
            raise CopyrightAgentError(
                "Assessment Engine geçerli bir CopyrightAssessment üretmedi."
            )

        if assessment.candidate_id != package.candidate_id:
            raise CopyrightAgentError(
                "Değerlendirme adayı ile kanıt paketi adayı eşleşmiyor."
            )

        if assessment.publication_allowed is not False:
            raise CopyrightAgentError(
                "Copyright Agent yayın izni veremez."
            )

        if assessment.review_required is not True:
            raise CopyrightAgentError(
                "İnsan incelemesi zorunluluğu kaldırılamaz."
            )

        try:
            assessment_record = persist_copyright_assessment(
                package,
                assessment,
            )

        except Exception as exc:
            raise CopyrightAgentError(
                f"Copyright değerlendirmesi kaydedilemedi: {exc}"
            ) from exc

        if assessment_record is None or assessment_record.pk is None:
            raise CopyrightAgentError(
                "Copyright değerlendirme kaydı oluşturulamadı."
            )

        return CopyrightAgentResult(
            candidate_id=package.candidate_id,
            verification_id=verification_id,
            assessment_id=assessment_record.pk,
            recommendation=assessment.recommendation,
            risk_level=assessment.risk_level,
            assessment=assessment,
            assessment_record=assessment_record,
        )

    def process_image_agent_result(
        self,
        image_agent_result,
    ) -> CopyrightAgentResult:
        """Consume the result returned by Image Agent.

        Accepts both ImageAgentResult and ImageAgentCandidateResult.
        Failed candidate results without an evidence package are rejected.
        """

        package = getattr(
            image_agent_result,
            "evidence_package",
            None,
        )

        if package is None:
            raise CopyrightAgentError(
                "Image Agent sonucunda kullanılabilir evidence_package yok."
            )

        candidate_id = getattr(
            image_agent_result,
            "candidate_id",
            None,
        )

        if candidate_id != package.candidate_id:
            raise CopyrightAgentError(
                "Image Agent sonucu ile evidence package adayları eşleşmiyor."
            )

        verification_id = getattr(
            image_agent_result,
            "verification_id",
            None,
        )

        return self.process_evidence_package(
            package,
            verification_id=verification_id,
        )


def process_copyright_evidence_package(
    package: ImageEvidencePackage,
    *,
    verification_id: Optional[int] = None,
) -> CopyrightAgentResult:
    """Convenience function for processing an evidence package."""

    return CopyrightAgent().process_evidence_package(
        package,
        verification_id=verification_id,
    )


def process_image_agent_result(
    image_agent_result,
) -> CopyrightAgentResult:
    """Convenience function for consuming an Image Agent result."""

    return CopyrightAgent().process_image_agent_result(
        image_agent_result,
    )