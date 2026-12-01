
import hashlib

from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
    ImageRightsEvidence,
)
from apps.catalog.services.images.rights_evidence_service import (
    record_image_rights_evidence,
)


class ImageRightsEvidenceServiceTests(TestCase):

    def setUp(self):
        discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi hak kanıtı testi",
        )

        search_run = ImageSearchRun.objects.create(
            discovery_run=discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
        )

        self.candidate = ImageCandidate.objects.create(
            search_run=search_run,
            provider_image_id="galata-rights-evidence-001",
            image_url="https://upload.wikimedia.org/example.jpg",
            source_page_url=(
                "https://commons.wikimedia.org/wiki/File:Example.jpg"
            ),
            title="Galata Tower",
        )

    def create_evidence(self, **kwargs):
        defaults = {
            "image_candidate": self.candidate,
            "evidence_type": ImageRightsEvidence.EvidenceType.SOURCE_PAGE,
            "source_url": "https://example.com/evidence",
            "content_snapshot": {"title": "Example image"},
        }
        defaults.update(kwargs)

        return record_image_rights_evidence(**defaults)

    def test_records_evidence_successfully(self):
        evidence = record_image_rights_evidence(
            image_candidate=self.candidate,
            evidence_type=(
                ImageRightsEvidence.EvidenceType.SOURCE_PAGE
            ),
            source_url="https://commons.wikimedia.org/wiki/File:Example.jpg",
            source_name="Wikimedia Commons",
            content_snapshot={"title": "Example image"},
            claims={"license": "CC BY-SA 4.0"},
            collector_name="test_collector",
            collector_version="1.0.0",
        )

        self.assertIsNotNone(evidence.pk)
        self.assertEqual(evidence.image_candidate, self.candidate)
        self.assertEqual(
            evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.COLLECTED,
        )
        self.assertTrue(evidence.content_sha256)
        self.assertEqual(len(evidence.content_sha256), 64)

    def test_records_failed_collection(self):
        evidence = record_image_rights_evidence(
            image_candidate=self.candidate,
            evidence_type=(
                ImageRightsEvidence.EvidenceType.AUTHOR_PROFILE
            ),
            source_url="https://example.com/author",
            collection_status=(
                ImageRightsEvidence.CollectionStatus.FAILED
            ),
            collection_note="Kaynak erişilemedi.",
        )

        self.assertEqual(
            evidence.collection_status,
            ImageRightsEvidence.CollectionStatus.FAILED,
        )
        self.assertEqual(evidence.content_sha256, "")

    def test_rejects_unsaved_candidate(self):
        unsaved_candidate = ImageCandidate(
            provider_image_id="unsaved-image",
        )

        with self.assertRaises(ValidationError):
            record_image_rights_evidence(
                image_candidate=unsaved_candidate,
                evidence_type=(
                    ImageRightsEvidence.EvidenceType.SOURCE_PAGE
                ),
            )

    def test_rejects_invalid_evidence_type(self):
        with self.assertRaises(ValidationError):
            record_image_rights_evidence(
                image_candidate=self.candidate,
                evidence_type="invalid_type",
            )

    def test_rejects_invalid_collection_status(self):
        with self.assertRaises(ValidationError):
            record_image_rights_evidence(
                image_candidate=self.candidate,
                evidence_type=(
                    ImageRightsEvidence.EvidenceType.SOURCE_PAGE
                ),
                collection_status="invalid_status",
            )

    def test_rejects_invalid_http_status(self):
        with self.assertRaises(ValidationError):
            record_image_rights_evidence(
                image_candidate=self.candidate,
                evidence_type=(
                    ImageRightsEvidence.EvidenceType.SOURCE_PAGE
                ),
                http_status=99,
            )

    def test_rejects_invalid_source_url_scheme(self):
        with self.assertRaises(ValidationError):
            record_image_rights_evidence(
                image_candidate=self.candidate,
                evidence_type=(
                    ImageRightsEvidence.EvidenceType.SOURCE_PAGE
                ),
                source_url="javascript:alert(1)",
            )

    def test_rejects_non_dictionary_snapshot(self):
        with self.assertRaises(ValidationError):
            record_image_rights_evidence(
                image_candidate=self.candidate,
                evidence_type=(
                    ImageRightsEvidence.EvidenceType.SOURCE_PAGE
                ),
                content_snapshot=["invalid"],
            )

    def test_rejects_non_dictionary_claims(self):
        with self.assertRaises(ValidationError):
            record_image_rights_evidence(
                image_candidate=self.candidate,
                evidence_type=(
                    ImageRightsEvidence.EvidenceType.SOURCE_PAGE
                ),
                claims=["invalid"],
            )

    def test_evidence_record_cannot_be_updated(self):
        evidence = record_image_rights_evidence(
            image_candidate=self.candidate,
            evidence_type=(
                ImageRightsEvidence.EvidenceType.SOURCE_PAGE
            ),
            content_snapshot={"title": "Original title"},
        )

        evidence.source_name = "Changed source"

        with self.assertRaises(ValidationError):
            evidence.save()

    def test_evidence_record_cannot_be_deleted(self):
        evidence = record_image_rights_evidence(
            image_candidate=self.candidate,
            evidence_type=(
                ImageRightsEvidence.EvidenceType.SOURCE_PAGE
            ),
        )

        with self.assertRaises(ValidationError):
            evidence.delete()

    def test_each_collection_creates_a_separate_record(self):
        first = record_image_rights_evidence(
            image_candidate=self.candidate,
            evidence_type=(
                ImageRightsEvidence.EvidenceType.SOURCE_PAGE
            ),
            content_snapshot={"version": 1},
        )

        second = record_image_rights_evidence(
            image_candidate=self.candidate,
            evidence_type=(
                ImageRightsEvidence.EvidenceType.SOURCE_PAGE
            ),
            content_snapshot={"version": 2},
        )

        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(
            ImageRightsEvidence.objects.filter(
                image_candidate=self.candidate,
            ).count(),
            2,
        )

    # ---------------------------------------------------------
    # Additional security and integrity tests
    # ---------------------------------------------------------

    def test_same_json_content_with_different_key_order_has_same_hash(self):
        first = self.create_evidence(
            content_snapshot={
                "title": "Galata Tower",
                "license": "CC BY-SA 4.0",
            },
        )

        second = self.create_evidence(
            content_snapshot={
                "license": "CC BY-SA 4.0",
                "title": "Galata Tower",
            },
        )

        self.assertEqual(
            first.content_sha256,
            second.content_sha256,
        )

    def test_hash_matches_canonical_json_content(self):
        snapshot = {
            "title": "Galata Tower",
            "license": "CC BY-SA 4.0",
        }

        evidence = self.create_evidence(
            content_snapshot=snapshot,
        )

        import json

        canonical_content = json.dumps(
            snapshot,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        expected_hash = hashlib.sha256(
            canonical_content
        ).hexdigest()

        self.assertEqual(
            evidence.content_sha256,
            expected_hash,
        )

    def test_rejects_source_url_with_credentials(self):
        with self.assertRaises(ValidationError):
            self.create_evidence(
                source_url="https://user:password@example.com/evidence",
            )

    def test_rejects_source_url_with_invalid_port(self):
        with self.assertRaises(ValidationError):
            self.create_evidence(
                source_url="https://example.com:invalid/evidence",
            )

    def test_rejects_source_url_with_whitespace(self):
        with self.assertRaises(ValidationError):
            self.create_evidence(
                source_url="https://example.com/evidence page",
            )

    def test_rejects_http_status_above_valid_range(self):
        with self.assertRaises(ValidationError):
            self.create_evidence(
                http_status=600,
            )

    def test_rejects_boolean_http_status(self):
        with self.assertRaises(ValidationError):
            self.create_evidence(
                http_status=True,
            )

    def test_empty_snapshot_has_no_content_hash(self):
        evidence = self.create_evidence(
            content_snapshot={},
        )

        self.assertEqual(evidence.content_sha256, "")

    def test_rejects_non_serializable_json_content(self):
        with self.assertRaises(ValidationError):
            self.create_evidence(
                content_snapshot={
                    "invalid_object": object(),
                },
            )
