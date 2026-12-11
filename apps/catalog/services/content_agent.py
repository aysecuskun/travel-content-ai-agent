
"""Content Agent orchestration service.

Coordinates content draft generation through the existing
Content Generator service. It does not duplicate source selection,
evidence validation, model interaction or draft persistence.
"""

from dataclasses import dataclass

from apps.catalog.models import CatalogItem, ContentDraft, DiscoveryRun
from apps.catalog.services.candidate_review_service import (
    ensure_approved_candidate_review_evidence,
)
from apps.catalog.services.content_generator import (
    ContentGenerationError,
    generate_content_draft,
)


CONTENT_AGENT_NAME = "content_agent"
CONTENT_AGENT_VERSION = "0.2.0"


class ContentAgentError(Exception):
    """Raised when the Content Agent workflow cannot be completed."""


@dataclass(frozen=True)
class ContentAgentResult:
    """Result of generating content for one catalog item."""

    catalog_item_id: int
    draft_id: int
    used_source_ids: list[int]
    skipped_source_count: int
    message: str
    agent_name: str = CONTENT_AGENT_NAME
    agent_version: str = CONTENT_AGENT_VERSION


class ContentAgent:
    """Coordinates content generation without duplicating its logic."""

    name = CONTENT_AGENT_NAME
    version = CONTENT_AGENT_VERSION

    def generate_content(
        self,
        discovery_run: DiscoveryRun,
        catalog_item: CatalogItem,
        *,
        llm_client=None,
        feedback=None,
    ) -> ContentAgentResult:
        """Generate one review-pending draft for a catalog item."""

        if not isinstance(discovery_run, DiscoveryRun):
            raise ContentAgentError(
                "Content Agent geçerli bir DiscoveryRun bekler."
            )

        if discovery_run.pk is None:
            raise ContentAgentError(
                "Kaydedilmemiş DiscoveryRun kullanılamaz."
            )

        if not isinstance(catalog_item, CatalogItem):
            raise ContentAgentError(
                "Content Agent geçerli bir CatalogItem bekler."
            )

        if catalog_item.pk is None:
            raise ContentAgentError(
                "Kaydedilmemiş CatalogItem kullanılamaz."
            )

        if catalog_item.item_type != CatalogItem.ItemType.DESTINATION:
            raise ContentAgentError(
                "Content Agent v0.1.0 yalnızca destinasyon içeriklerini destekler."
            )

        try:
            # Approved candidate snapshots must be materialized as
            # DiscoveryEvidence before the Content Generator selects sources.
            ensure_approved_candidate_review_evidence(
                discovery_run=discovery_run,
            )

            generation_kwargs = {
                "discovery_run": discovery_run,
                "catalog_item": catalog_item,
                "llm_client": llm_client,
            }
            if feedback:
                generation_kwargs["feedback"] = feedback

            result = generate_content_draft(**generation_kwargs)

        except ContentGenerationError as exc:
            raise ContentAgentError(
                f"İçerik taslağı oluşturulamadı: {exc}"
            ) from exc

        except Exception as exc:
            raise ContentAgentError(
                "Content Agent kanıt hazırlığı veya Content Generator "
                "işlemi sırasında beklenmeyen bir hata verdi."
            ) from exc

        if result.draft is None or result.draft.pk is None:
            raise ContentAgentError(
                "Content Generator kaydedilmiş bir taslak döndürmedi."
            )

        if not isinstance(result.draft, ContentDraft):
            raise ContentAgentError(
                "Content Generator geçersiz bir taslak döndürdü."
            )

        if result.draft.catalog_item_id != catalog_item.pk:
            raise ContentAgentError(
                "Oluşturulan taslak yanlış katalog kaydıyla ilişkili."
            )

        if result.draft.discovery_run_id != discovery_run.pk:
            raise ContentAgentError(
                "Oluşturulan taslak yanlış keşif çalışmasıyla ilişkili."
            )

        if result.draft.status != ContentDraft.Status.PENDING_REVIEW:
            raise ContentAgentError(
                "İçerik taslağı insan incelemesi bekleyen durumda olmalıdır."
            )

        return ContentAgentResult(
            catalog_item_id=catalog_item.pk,
            draft_id=result.draft.pk,
            used_source_ids=result.used_source_ids,
            skipped_source_count=result.skipped_source_count,
            message=result.message,
        )


def generate_content_with_agent(
    discovery_run: DiscoveryRun,
    catalog_item: CatalogItem,
    *,
    llm_client=None,
) -> ContentAgentResult:
    """Convenience function for generating content through Content Agent."""

    return ContentAgent().generate_content(
        discovery_run=discovery_run,
        catalog_item=catalog_item,
        llm_client=llm_client,
    )
