
import json
import os
from decimal import Decimal
from unittest.mock import Mock, patch

from django.test import TestCase
from django.utils import timezone

from apps.catalog.models import (
    DiscoveryRun,
    DiscoverySourceResult,
)
from apps.catalog.services.research.candidate_generator import (
    CandidateGenerationError,
    generate_candidates,
)
from apps.catalog.services.research.openai_client import (
    OpenAIConfigurationError,
    OpenAIJSONClient,
    OpenAIResponseError,
)


class CandidateGeneratorTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="İstanbul destinasyon keşfi",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        self.source = DiscoverySourceResult.objects.create(
            discovery_run=self.discovery_run,
            provider="tavily",
            search_query="Galata Kulesi İstanbul",
            source_url="https://galatakulesi.gov.tr",
            source_title="Galata Kulesi Resmî Web Sitesi",
            content=(
                "Galata Kulesi İstanbul'un önemli tarihi "
                "yapılarından biridir. Kule, Beyoğlu ilçesinde "
                "yer almaktadır."
            ),
            source_type=DiscoverySourceResult.SourceType.GOVERNMENT,
            relevance_score=Decimal("1.000"),
            reliability_score=Decimal("0.950"),
            status=DiscoverySourceResult.Status.PROCESSED,
            collected_at=timezone.now(),
        )

        self.valid_candidate = {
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
                    "İstanbul'un önemli tarihi yapılarından biridir."
                ),
            },
            "evidences": [
                {
                    "source_url": self.source.source_url,
                    "evidence_type": "tourism_value",
                    "supports_criterion": "content_value",
                    "evidence_text": (
                        "Galata Kulesi İstanbul'un önemli tarihi "
                        "yapılarından biridir."
                    ),
                    "criterion_score": 85,
                    "evidence_confidence": 0.90,
                }
            ],
        }

        self.llm_client = Mock()

    def generate(self, candidates=None, response_as_json=False):
        response = {
            "candidates": (
                candidates
                if candidates is not None
                else [self.valid_candidate]
            )
        }

        if response_as_json:
            response = json.dumps(response, ensure_ascii=False)

        self.llm_client.generate_json.return_value = response

        return generate_candidates(
            llm_client=self.llm_client,
            subject="Galata Kulesi",
            country="Türkiye",
            city="İstanbul",
            item_type="destination",
            sources=[self.source],
        )

    def test_generates_valid_candidate(self):
        result = self.generate()

        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(result.rejected_candidates, 0)

        candidate = result.candidates[0]["candidate"]

        self.assertEqual(candidate["name"], "Galata Kulesi")
        self.assertEqual(candidate["item_type"], "destination")

    def test_generates_candidate_from_json_string_response(self):
        result = self.generate(response_as_json=True)

        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(
            result.candidates[0]["candidate"]["name"],
            "Galata Kulesi",
        )

    def test_evidence_is_linked_to_original_source(self):
        result = self.generate()

        evidence = result.candidates[0]["evidences"][0]

        self.assertEqual(
            evidence["source_result_id"],
            self.source.pk,
        )

    def test_evidence_source_type_is_mapped_correctly(self):
        result = self.generate()

        evidence = result.candidates[0]["evidences"][0]

        self.assertEqual(
            evidence["source_type"],
            "government",
        )

    def test_academic_and_encyclopedia_source_types_are_preserved(self):
        source_type_cases = (
            (
                DiscoverySourceResult.SourceType.ACADEMIC,
                "academic",
            ),
            (
                DiscoverySourceResult.SourceType.ENCYCLOPEDIA,
                "encyclopedia",
            ),
        )

        for source_type, expected in source_type_cases:
            with self.subTest(source_type=source_type):
                self.source.source_type = source_type
                self.source.save(update_fields=["source_type"])

                result = self.generate()
                evidence = result.candidates[0]["evidences"][0]

                self.assertEqual(evidence["source_type"], expected)

    def test_source_reliability_is_taken_from_evaluated_source(self):
        result = self.generate()

        evidence = result.candidates[0]["evidences"][0]

        self.assertEqual(
            evidence["reliability_score"],
            Decimal("0.950"),
        )

    def test_llm_cannot_assign_source_reliability_criterion(self):
        candidate = {
            **self.valid_candidate,
            "evidences": [
                {
                    **self.valid_candidate["evidences"][0],
                    "supports_criterion": "source_reliability",
                }
            ],
        }

        result = self.generate([candidate])

        self.assertEqual(len(result.candidates), 0)
        self.assertEqual(result.rejected_candidates, 1)

    def test_evidence_not_found_in_source_is_rejected(self):
        candidate = {
            **self.valid_candidate,
            "evidences": [
                {
                    **self.valid_candidate["evidences"][0],
                    "evidence_text": (
                        "Galata Kulesi dünyanın en yüksek kulesidir."
                    ),
                }
            ],
        }

        result = self.generate([candidate])

        self.assertEqual(len(result.candidates), 0)
        self.assertEqual(result.rejected_candidates, 1)

    def test_invalid_criterion_score_is_rejected(self):
        candidate = {
            **self.valid_candidate,
            "evidences": [
                {
                    **self.valid_candidate["evidences"][0],
                    "criterion_score": 150,
                }
            ],
        }

        result = self.generate([candidate])

        self.assertEqual(len(result.candidates), 0)
        self.assertEqual(result.rejected_candidates, 1)

    def test_invalid_evidence_confidence_is_rejected(self):
        candidate = {
            **self.valid_candidate,
            "evidences": [
                {
                    **self.valid_candidate["evidences"][0],
                    "evidence_confidence": 1.5,
                }
            ],
        }

        result = self.generate([candidate])

        self.assertEqual(len(result.candidates), 0)
        self.assertEqual(result.rejected_candidates, 1)

    def test_unknown_source_url_is_rejected(self):
        candidate = {
            **self.valid_candidate,
            "evidences": [
                {
                    **self.valid_candidate["evidences"][0],
                    "source_url": "https://unknown-example.com",
                }
            ],
        }

        result = self.generate([candidate])

        self.assertEqual(len(result.candidates), 0)
        self.assertEqual(result.rejected_candidates, 1)

    def test_unprocessed_sources_are_skipped(self):
        self.source.status = DiscoverySourceResult.Status.PENDING
        self.source.save(update_fields=["status"])

        result = generate_candidates(
            llm_client=self.llm_client,
            subject="Galata Kulesi",
            country="Türkiye",
            city="İstanbul",
            item_type="destination",
            sources=[self.source],
        )

        self.assertEqual(result.skipped_sources, 1)
        self.assertEqual(len(result.candidates), 0)
        self.llm_client.generate_json.assert_not_called()

    def test_empty_sources_do_not_call_llm(self):
        result = generate_candidates(
            llm_client=self.llm_client,
            subject="Galata Kulesi",
            country="Türkiye",
            city="İstanbul",
            item_type="destination",
            sources=[],
        )

        self.assertEqual(len(result.candidates), 0)
        self.assertEqual(result.skipped_sources, 0)
        self.llm_client.generate_json.assert_not_called()

    def test_invalid_candidate_does_not_block_valid_candidate(self):
        invalid_candidate = {
            "candidate": {
                "name": "",
                "item_type": "destination",
            },
            "evidences": [],
        }

        result = self.generate([
            invalid_candidate,
            self.valid_candidate,
        ])

        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(result.rejected_candidates, 1)
        self.assertEqual(
            result.candidates[0]["candidate"]["name"],
            "Galata Kulesi",
        )

    def test_duplicate_candidates_are_rejected(self):
        result = self.generate([
            self.valid_candidate,
            self.valid_candidate,
        ])

        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(result.rejected_candidates, 1)

    def test_candidate_item_type_must_match_request(self):
        candidate = {
            **self.valid_candidate,
            "candidate": {
                **self.valid_candidate["candidate"],
                "item_type": "food",
            },
        }

        result = self.generate([candidate])

        self.assertEqual(len(result.candidates), 0)
        self.assertEqual(result.rejected_candidates, 1)

    def test_invalid_json_response_raises_error(self):
        self.llm_client.generate_json.return_value = (
            "Bu geçerli bir JSON yanıtı değil."
        )

        with self.assertRaises(CandidateGenerationError):
            generate_candidates(
                llm_client=self.llm_client,
                subject="Galata Kulesi",
                country="Türkiye",
                city="İstanbul",
                item_type="destination",
                sources=[self.source],
            )

    def test_missing_candidates_list_raises_error(self):
        self.llm_client.generate_json.return_value = {
            "results": []
        }

        with self.assertRaises(CandidateGenerationError):
            generate_candidates(
                llm_client=self.llm_client,
                subject="Galata Kulesi",
                country="Türkiye",
                city="İstanbul",
                item_type="destination",
                sources=[self.source],
            )

    def test_llm_error_is_wrapped(self):
        self.llm_client.generate_json.side_effect = RuntimeError(
            "LLM bağlantı hatası"
        )

        with self.assertRaises(CandidateGenerationError) as context:
            generate_candidates(
                llm_client=self.llm_client,
                subject="Galata Kulesi",
                country="Türkiye",
                city="İstanbul",
                item_type="destination",
                sources=[self.source],
            )

        self.assertIn("RuntimeError: LLM bağlantı hatası", str(context.exception))

    def test_generator_does_not_create_catalog_records(self):
        result = self.generate()

        self.assertEqual(len(result.candidates), 1)

        from apps.catalog.models import CatalogItem

        self.assertEqual(CatalogItem.objects.count(), 0)


class OpenAIJSONClientTests(TestCase):

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch(
        "apps.catalog.services.research.openai_client.OpenAI"
    )
    def test_client_uses_expected_default_configuration(
        self,
        openai_mock,
    ):
        client = OpenAIJSONClient()

        self.assertEqual(client.model, "gpt-6-luna")
        self.assertEqual(client.max_output_tokens, 3500)

        openai_mock.assert_called_once_with(
            api_key="test-api-key",
            max_retries=2,
            timeout=45,
        )

    @patch.dict(os.environ, {}, clear=True)
    @patch(
        "apps.catalog.services.research.openai_client.OpenAI"
    )
    def test_missing_api_key_raises_configuration_error(
        self,
        openai_mock,
    ):
        with self.assertRaises(OpenAIConfigurationError):
            OpenAIJSONClient()

        openai_mock.assert_not_called()

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    def test_invalid_token_limit_is_rejected(self):
        with self.assertRaises(OpenAIConfigurationError):
            OpenAIJSONClient(max_output_tokens=255)

        with self.assertRaises(OpenAIConfigurationError):
            OpenAIJSONClient(max_output_tokens=4097)

        with self.assertRaises(OpenAIConfigurationError):
            OpenAIJSONClient(max_output_tokens=True)

    @patch.dict(
        os.environ,
        {
            "OPENAI_API_KEY": "test-api-key",
            "OPENAI_MODEL": "test-model",
        },
    )
    @patch(
        "apps.catalog.services.research.openai_client.OpenAI"
    )
    def test_model_can_be_configured_with_environment_variable(
        self,
        openai_mock,
    ):
        client = OpenAIJSONClient()

        self.assertEqual(client.model, "test-model")

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch(
        "apps.catalog.services.research.openai_client.OpenAI"
    )
    def test_generate_json_sends_expected_request(
        self,
        openai_mock,
    ):
        response = Mock()
        response.status = "completed"
        response.output_text = '{"candidates": []}'

        openai_mock.return_value.responses.create.return_value = response

        client = OpenAIJSONClient()

        result = client.generate_json(
            "System prompt",
            "User prompt",
        )

        self.assertEqual(result, '{"candidates": []}')

        openai_mock.return_value.responses.create.assert_called_once_with(
            model="gpt-6-luna",
            instructions=(
                "System prompt\n\n"
                "Yanıt biçimi: Geçerli bir JSON nesnesi üret. "
                "Yanıtın tamamı JSON olmalı; Markdown veya açıklama ekleme."
            ),
            input="Please provide the response as valid JSON.\n\nUser prompt",
            max_output_tokens=3500,
            text={
                "format": {
                    "type": "json_object",
                }
            },
            store=False,
        )

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch(
        "apps.catalog.services.research.openai_client.OpenAI"
    )
    def test_generate_json_rejects_empty_prompts(
        self,
        openai_mock,
    ):
        client = OpenAIJSONClient()

        with self.assertRaises(ValueError):
            client.generate_json("", "User prompt")

        with self.assertRaises(ValueError):
            client.generate_json("System prompt", "")

        openai_mock.return_value.responses.create.assert_not_called()

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch(
        "apps.catalog.services.research.openai_client.OpenAI"
    )
    def test_api_errors_are_wrapped(
        self,
        openai_mock,
    ):
        openai_mock.return_value.responses.create.side_effect = (
            RuntimeError("Simulated API error")
        )

        client = OpenAIJSONClient()

        with self.assertRaises(OpenAIResponseError) as context:
            client.generate_json(
                "System prompt",
                "User prompt",
            )

        self.assertIn("RuntimeError: Simulated API error", str(context.exception))

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch(
        "apps.catalog.services.research.openai_client.OpenAI"
    )
    def test_incomplete_response_is_rejected(
        self,
        openai_mock,
    ):
        response = Mock()
        response.status = "incomplete"
        response.incomplete_details = Mock(
            reason="max_output_tokens"
        )

        openai_mock.return_value.responses.create.return_value = response

        client = OpenAIJSONClient()

        with self.assertRaises(OpenAIResponseError):
            client.generate_json(
                "System prompt",
                "User prompt",
            )

    @patch.dict(os.environ, {"OPENAI_API_KEY": "test-api-key"})
    @patch(
        "apps.catalog.services.research.openai_client.OpenAI"
    )
    def test_empty_api_response_is_rejected(
        self,
        openai_mock,
    ):
        response = Mock()
        response.status = "completed"
        response.output_text = ""

        openai_mock.return_value.responses.create.return_value = response

        client = OpenAIJSONClient()

        with self.assertRaises(OpenAIResponseError):
            client.generate_json(
                "System prompt",
                "User prompt",
            )
