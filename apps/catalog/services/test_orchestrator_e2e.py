
import json
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from django.test import TestCase

from apps.catalog.contracts.orchestrator import WorkflowRequest
from apps.catalog.models import (
    CatalogItem,
    ContentDraft,
    CopyrightAssessment,
    DiscoveryEvidence,
    DiscoveryRun,
    DiscoverySourceResult,
    ImageCandidate,
    ImageRightsEvidence,
    ImageRightsVerification,
    ImageSearchRun,
)
from apps.catalog.services.images.wikimedia_client import (
    WikimediaImageCandidate,
)
from apps.catalog.services.orchestrator import Orchestrator


class FakeTavilyClient:
    """Deterministic Tavily substitute for E2E tests."""

    def search(self, query, max_results=5, search_depth="basic"):
        return {
            "results": [
                {
                    "url": (
                        "https://istanbul.ktb.gov.tr/"
                        "TR-123456/galata-kulesi.html"
                    ),
                    "title": "Galata Kulesi - İstanbul İl Kültür ve Turizm",
                    "content": (
                        "Galata Kulesi İstanbul'un Beyoğlu ilçesinde "
                        "bulunan tarihi bir kuledir. Yapı, şehrin önemli "
                        "tarihi ve turistik simgelerinden biridir."
                    ),
                    "raw_content": (
                        "Galata Kulesi İstanbul'un Beyoğlu ilçesinde "
                        "bulunan tarihi bir kuledir. Yapı, şehrin önemli "
                        "tarihi ve turistik simgelerinden biridir."
                    ),
                    "score": 0.95,
                },
                {
                    "url": (
                        "https://kulturportali.gov.tr/"
                        "turkiye/istanbul/gezilecekyer/galata-kulesi"
                    ),
                    "title": "Galata Kulesi - Türkiye Kültür Portalı",
                    "content": (
                        "Galata Kulesi, İstanbul'un tarihi yarımadası "
                        "ve Haliç manzarasına hâkim konumuyla tanınan "
                        "önemli kültürel miras yapılarından biridir."
                    ),
                    "raw_content": (
                        "Galata Kulesi, İstanbul'un tarihi yarımadası "
                        "ve Haliç manzarasına hâkim konumuyla tanınan "
                        "önemli kültürel miras yapılarından biridir."
                    ),
                    "score": 0.92,
                },
            ],
        }

    def extract(
        self,
        urls,
        extract_depth="basic",
        output_format="markdown",
        timeout=30,
        query=None,
    ):
        return {
            "results": [],
            "failed_results": [
                {
                    "url": url,
                    "error": "Deterministic E2E fixture",
                }
                for url in urls
            ],
        }


class FakeResearchLLMClient:
    """Returns a candidate supported by collected source records."""

    model = "e2e-research-fixture"

    def generate_json(self, system_prompt, user_prompt):
        source_urls = [
            "https://istanbul.ktb.gov.tr/TR-123456/galata-kulesi.html",
            (
                "https://kulturportali.gov.tr/"
                "turkiye/istanbul/gezilecekyer/galata-kulesi"
            ),
        ]

        return {
            "candidates": [
                {
                    "candidate": {
                        "name": "Galata Kulesi",
                        "alternative_names": ["Galata Tower"],
                        "item_type": "destination",
                        "country": "Türkiye",
                        "city": "İstanbul",
                        "district": "Beyoğlu",
                        "latitude": None,
                        "longitude": None,
                        "discovery_summary": (
                            "İstanbul'un önemli tarihi ve turistik "
                            "yapılarından biri."
                        ),
                    },
                    "evidences": [
                        {
                            "source_url": source_urls[0],
                            "evidence_type": "tourism_value",
                            "supports_criterion": "content_value",
                            "evidence_text": (
                                "Galata Kulesi İstanbul'un Beyoğlu "
                                "ilçesinde bulunan tarihi bir kuledir."
                            ),
                            "criterion_score": 90,
                            "evidence_confidence": 0.95,
                        },
                        {
                            "source_url": source_urls[1],
                            "evidence_type": "tourism_value",
                            "supports_criterion": "content_value",
                            "evidence_text": (
                                "Galata Kulesi, İstanbul'un tarihi "
                                "yarımadası ve Haliç manzarasına hâkim "
                                "konumuyla tanınan önemli kültürel "
                                "miras yapılarından biridir."
                            ),
                            "criterion_score": 90,
                            "evidence_confidence": 0.95,
                        },
                    ],
                }
            ]
        }


class FakeContentLLMClient:
    """Creates content with exact quotations from eligible sources."""

    model = "e2e-content-fixture"

    def generate_json(self, system_prompt, user_prompt):
        payload_start = user_prompt.find("{")

        if payload_start < 0:
            raise AssertionError(
                "Content Generator prompt içinde kaynak verisi bulunamadı."
            )

        payload = json.loads(user_prompt[payload_start:])
        sources = payload["sources"]

        if len(sources) < 2:
            raise AssertionError(
                "Content E2E testi en az iki kaynak bekliyor."
            )

        citations = [
            {
                "source_result_id": source["source_result_id"],
                "quote": source["content"][:100],
            }
            for source in sources[:2]
        ]

        section_texts = {
            "story": (
                "Galata Kulesi, İstanbul'un tarihî siluetinde önemli "
                "bir yere sahip olan ve şehrin geçmişini yansıtan "
                "kültürel miras yapılarından biridir."
            ),
            "legends": (
                "Galata Kulesi çevresinde zaman içinde çeşitli "
                "anlatılar ve efsaneler oluşmuştur. Bu anlatılar "
                "tarihî yapının kültürel bellekteki yerini gösterir."
            ),
            "why_visit": (
                "Galata Kulesi, tarihî dokusu ve İstanbul ile "
                "kurduğu görsel ilişki nedeniyle ziyaret edilmeye "
                "değer önemli bir kültürel noktadır."
            ),
            "visitor_tips": (
                "Ziyaret öncesinde güncel ziyaret koşulları, "
                "açılış saatleri ve bilet bilgileri resmî "
                "kaynaklardan kontrol edilmelidir."
            ),
        }

        return json.dumps(
            {
                field: {
                    "text": text,
                    "citations": citations,
                }
                for field, text in section_texts.items()
            },
            ensure_ascii=False,
        )


class FakeWikimediaClient:
    """Returns one normalized Wikimedia candidate without network access."""

    def search_images(self, query, limit=20):
        return [
            WikimediaImageCandidate(
                provider_image_id="e2e-galata-image-001",
                image_url=(
                    "https://upload.wikimedia.org/"
                    "wikipedia/commons/test/galata.jpg"
                ),
                thumbnail_url=(
                    "https://upload.wikimedia.org/"
                    "wikipedia/commons/thumb/test/galata.jpg"
                ),
                source_page_url=(
                    "https://commons.wikimedia.org/wiki/"
                    "File:Galata_Tower_E2E.jpg"
                ),
                title="File:Galata Tower E2E.jpg",
                photographer_name="Test Photographer",
                rights_holder="",
                license_code="CC BY-SA 4.0",
                license_name="Creative Commons Attribution-ShareAlike 4.0",
                license_url=(
                    "https://creativecommons.org/licenses/by-sa/4.0/"
                ),
                attribution_required=True,
                attribution_text="Test Photographer",
                width=1600,
                height=1200,
                file_format="jpeg",
                raw_provider_data={
                    "fixture": "orchestrator_e2e",
                },
                rights_evidence={
                    "provider": "wikimedia",
                    "fixture": True,
                    "ownership_verified": False,
                    "legal_permission_verified": False,
                },
            )
        ]


class FakeHTTPResponse:
    """Small streamed HTML response for Commons source-page collection."""

    status_code = 200
    url = (
        "https://commons.wikimedia.org/wiki/"
        "File:Galata_Tower_E2E.jpg"
    )
    encoding = "utf-8"

    headers = {
        "Content-Type": "text/html; charset=utf-8",
        "Content-Length": "180",
    }

    def iter_content(self, chunk_size=65536):
        yield (
            b"<html><head><title>Galata Tower E2E</title></head>"
            b"<body><h1>Galata Tower</h1>"
            b"<p>Test source page for evidence collection.</p>"
            b"</body></html>"
        )

    def close(self):
        pass


class FakeHTTPSession:
    """Prevents real HTTP access during rights evidence collection."""

    def get(self, *args, **kwargs):
        return FakeHTTPResponse()

    def close(self):
        pass


class FakeImageDownloadResponse:
    """Deterministic streamed image response for the real downloader."""

    status_code = 200
    is_redirect = False

    def __init__(self, content):
        self.content = content
        self.headers = {
            "Content-Length": str(len(content)),
            "Content-Type": "image/jpeg",
        }

    def iter_content(self, chunk_size=65536):
        for offset in range(0, len(self.content), chunk_size):
            yield self.content[offset:offset + chunk_size]

    def raise_for_status(self):
        return None

    def close(self):
        pass


class OrchestratorEndToEndTests(TestCase):
    """Exercise the real agent pipeline with controlled external responses."""

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            # Research Agent uses this value as subject_name.
            # It must match the source titles for relevance evaluation.
            name="Galata Kulesi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
            discovery_goal=(
                "Galata Kulesi için güvenilir kaynaklarla "
                "destinasyon içeriği oluşturmak."
            ),
            discovery_approach=DiscoveryRun.DiscoveryApproach.POPULAR,
            candidate_target=1,
            status=DiscoveryRun.Status.PENDING,
        )

        self.orchestrator = Orchestrator(
            research_llm_client=FakeResearchLLMClient(),
            content_llm_client=FakeContentLLMClient(),
            image_client=FakeWikimediaClient(),
            max_results=2,
            search_depth="basic",
        )

    def test_complete_destination_workflow_reaches_human_review(self):
        """Research → Content → Image → Copyright → Quality → Review."""

        fake_tavily = FakeTavilyClient()
        fake_http_session = FakeHTTPSession()
        image_buffer = BytesIO()
        Image.new("RGB", (160, 120), color=(120, 150, 180)).save(
            image_buffer,
            format="JPEG",
        )
        with (
            patch(
                "apps.catalog.services.research.source_collector."
                "TavilySearchClient",
                return_value=fake_tavily,
            ),
            patch(
                "apps.catalog.services.research.research_pipeline."
                "TavilySearchClient",
                return_value=fake_tavily,
            ),
            patch(
                "apps.catalog.services.images.rights_evidence_collector."
                "requests.Session",
                return_value=fake_http_session,
            ),
            patch(
                "apps.catalog.services.images.image_downloader._request_image",
                return_value=FakeImageDownloadResponse(
                    image_buffer.getvalue()
                ),
            ),
            patch(
                "apps.catalog.services.images.image_downloader._validate_public_dns",
            ),
        ):
            result = self.orchestrator.run(
                WorkflowRequest(
                    discovery_run_id=self.discovery_run.pk,
                    subject_name="Galata Kulesi",
                    requested_by="orchestrator-e2e-test",
                    max_iterations=1,
                    include_images=True,
                )
            )

        # --------------------------------------------------
        # Workflow state and human review
        # --------------------------------------------------

        self.assertEqual(
            result.state.status,
            "WAITING_FOR_REVIEW",
        )
        self.assertEqual(
            result.state.current_stage,
            "HUMAN_REVIEW",
        )
        self.assertIsNotNone(result.human_review)
        self.assertEqual(
            result.human_review.subject_type,
            "DISCOVERY_RUN",
        )
        self.assertEqual(
            result.human_review.subject_id,
            str(self.discovery_run.pk),
        )
        self.assertFalse(result.publication_allowed)

        # --------------------------------------------------
        # Research persistence
        # --------------------------------------------------

        self.discovery_run.refresh_from_db()

        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )

        self.assertEqual(
            DiscoverySourceResult.objects.filter(
                discovery_run=self.discovery_run,
            ).count(),
            2,
        )

        research_execution = next(
            (
                execution
                for execution in result.agent_results
                if execution.agent_name == "research_agent"
            ),
            None,
        )

        self.assertIsNotNone(
            research_execution,
            msg="Research Agent sonucu bulunamadı.",
        )

        self.assertEqual(
            research_execution.status,
            "SUCCESS",
        )

        research_output = research_execution.output

        self.assertEqual(
            research_output["candidates_found"],
            1,
            msg=f"Research çıktısı: {research_output}",
        )

        self.assertEqual(
            research_output["candidates_created"],
            1,
            msg=f"Research çıktısı: {research_output}",
        )

        catalog_item_ids = (
            research_output.get("created_item_ids", [])
            + research_output.get("matched_item_ids", [])
        )

        self.assertTrue(
            catalog_item_ids,
            msg=(
                "Research Agent CatalogItem oluşturamadı veya "
                "eşleştiremedi. "
                f"Research çıktısı: {research_output}"
            ),
        )

        catalog_item = CatalogItem.objects.get(
            pk=catalog_item_ids[0],
        )

        self.assertEqual(
            catalog_item.name,
            "Galata Kulesi",
        )

        self.assertEqual(
            catalog_item.item_type,
            CatalogItem.ItemType.DESTINATION,
        )

        self.assertTrue(
            DiscoveryEvidence.objects.filter(
                discovery_run=self.discovery_run,
                catalog_item=catalog_item,
            ).exists()
        )

        # --------------------------------------------------
        # Content persistence
        # --------------------------------------------------

        draft = ContentDraft.objects.get(
            discovery_run=self.discovery_run,
            catalog_item=catalog_item,
        )

        self.assertEqual(
            draft.status,
            ContentDraft.Status.PENDING_REVIEW,
        )

        self.assertTrue(draft.story)
        self.assertTrue(draft.legends)
        self.assertTrue(draft.why_visit)
        self.assertTrue(draft.visitor_tips)

        # --------------------------------------------------
        # Image discovery and evidence persistence
        # --------------------------------------------------

        search_run = ImageSearchRun.objects.get(
            discovery_run=self.discovery_run,
            catalog_item=catalog_item,
        )

        self.assertEqual(
            search_run.status,
            ImageSearchRun.Status.COMPLETED,
        )

        image_candidate = ImageCandidate.objects.get(
            search_run=search_run,
        )

        self.assertEqual(
            image_candidate.provider_image_id,
            "e2e-galata-image-001",
        )

        self.assertTrue(
            image_candidate.image_file,
            msg="Image Agent görsel dosyasını indirmedi ve kaydetmedi.",
        )
        self.assertTrue(
            image_candidate.image_file.storage.exists(
                image_candidate.image_file.name
            ),
            msg="İndirilen görsel dosyası storage üzerinde bulunamadı.",
        )
        self.assertEqual(image_candidate.width, 160)
        self.assertEqual(image_candidate.height, 120)
        self.assertEqual(image_candidate.file_format, "jpeg")
        self.assertTrue(image_candidate.file_hash_sha256)

        image_execution = next(
            execution
            for execution in result.agent_results
            if execution.agent_name == "image_agent"
        )
        self.assertEqual(
            image_execution.output["downloaded_candidates"],
            1,
        )
        self.assertEqual(
            image_execution.output["download_failed_candidates"],
            0,
        )

        self.assertGreaterEqual(
            ImageRightsEvidence.objects.filter(
                image_candidate=image_candidate,
            ).count(),
            2,
        )

        verifications = ImageRightsVerification.objects.filter(
            image_candidate=image_candidate,
        ).order_by("created_at", "id")

        self.assertEqual(
            verifications.count(),
            2,
            msg=(
                "İlk hak doğrulaması ve indirme sonrası güncel metadata "
                "doğrulaması ayrı, değiştirilemez kayıtlar olarak saklanmalı."
            ),
        )

        initial_verification = verifications.first()
        verification = verifications.last()

        self.assertNotEqual(
            initial_verification.metadata_snapshot,
            verification.metadata_snapshot,
            msg=(
                "İndirme sonrası doğrulama, dosya hash'i dahil güncel "
                "metadata snapshot'ını taşımalı."
            ),
        )
        self.assertEqual(
            verification.metadata_snapshot,
            image_candidate.get_rights_metadata_snapshot(),
            msg=(
                "En son hak doğrulaması güncel ImageCandidate metadata "
                "snapshot'ıyla eşleşmeli."
            ),
        )

        self.assertTrue(verification.decision)

        self.assertNotEqual(
            str(verification.decision).upper(),
            "ACCEPT",
            msg=(
                "E2E testinde eksik/hazırlanmış hak kanıtları "
                "otomatik ACCEPT kararı üretmemelidir."
            ),
        )

        # --------------------------------------------------
        # Copyright assessment persistence
        # --------------------------------------------------

        copyright_executions = [
            execution
            for execution in result.agent_results
            if execution.agent_name == "copyright_agent"
        ]
        self.assertEqual(
            len(copyright_executions),
            1,
            msg=(
                "Copyright Agent beklenen sayıda çalıştırılmadı. "
                f"Agent sonuçları: {result.agent_results!r}"
            ),
        )
        self.assertEqual(
            copyright_executions[0].status,
            "SUCCESS",
            msg=(
                "Copyright Agent değerlendirmeyi tamamlayamadı: "
                f"{copyright_executions[0].error_code}: "
                f"{copyright_executions[0].error_message}"
            ),
        )

        copyright_assessment = CopyrightAssessment.objects.get(
            image_candidate=image_candidate,
        )

        self.assertTrue(copyright_assessment.review_required)
        self.assertFalse(copyright_assessment.publication_allowed)

        # --------------------------------------------------
        # Quality Agent execution
        # --------------------------------------------------

        agent_names = [
            execution.agent_name
            for execution in result.agent_results
        ]

        self.assertIn("research_agent", agent_names)
        self.assertIn("content_agent", agent_names)
        self.assertIn("image_agent", agent_names)
        self.assertIn("copyright_agent", agent_names)
        self.assertIn("quality_agent", agent_names)

        quality_executions = [
            execution
            for execution in result.agent_results
            if execution.agent_name == "quality_agent"
        ]

        self.assertEqual(len(quality_executions), 1)
        self.assertEqual(
            quality_executions[0].status,
            "SUCCESS",
        )

        self.assertFalse(result.publication_allowed)
