
from types import SimpleNamespace

from django.test import SimpleTestCase
from pydantic import ValidationError

from apps.catalog.contracts.images.image_evidence_package import (
    EvidenceRecordReference,
)
from apps.catalog.services.images.evidence_package_builder import (
    _build_evidence_records,
)


class EvidenceRecordReferenceClaimsTests(SimpleTestCase):

    def build_reference(self, **overrides):
        data = {
            "evidence_id": 1,
            "evidence_type": "license_terms",
            "source_url": "https://example.com/license",
            "source_name": "License page",
            "collection_status": "collected",
            "content_sha256": "a" * 64,
            "evidence_sha256": "b" * 64,
            "integrity_valid": True,
            "usable_for_verification": True,
        }
        data.update(overrides)
        return EvidenceRecordReference(**data)

    def test_claims_field_accepts_structured_data(self):
        claims = {
            "license_code": "CC-BY-SA-4.0",
            "source_observations": {
                "licenses": [
                    {
                        "name": "CC BY-SA 4.0",
                        "url": "https://creativecommons.org/licenses/by-sa/4.0/",
                    }
                ]
            },
        }

        reference = self.build_reference(claims=claims)

        self.assertEqual(reference.claims, claims)

    def test_claims_defaults_to_empty_dictionary(self):
        reference = self.build_reference()

        self.assertEqual(reference.claims, {})

    def test_claims_must_be_a_dictionary(self):
        with self.assertRaises(ValidationError):
            self.build_reference(claims=["invalid", "claims"])


class EvidencePackageBuilderClaimsTests(SimpleTestCase):

    def test_builder_copies_claims_from_verification_snapshot(self):
        snapshot_claims = {
            "license_code": "CC-BY-SA-4.0",
            "commercial_use_allowed": True,
            "source_observations": {
                "licenses": [
                    {"name": "CC BY-SA 4.0"}
                ]
            },
        }

        record = SimpleNamespace(
            pk=101,
            evidence_type="license_terms",
            source_url="https://example.com/license",
            source_name="License page",
            collection_status="collected",
            content_sha256="a" * 64,
            evidence_sha256="b" * 64,
        )

        snapshot = {
            101: {
                "integrity_valid": True,
                "usable_for_verification": True,
                "claims": snapshot_claims,
            }
        }

        evidence_data, integrity_data = _build_evidence_records(
            records=[record],
            snapshot=snapshot,
        )

        self.assertEqual(evidence_data.total_count, 1)
        self.assertEqual(
            evidence_data.records[0].claims,
            snapshot_claims,
        )
        self.assertTrue(
            evidence_data.records[0].integrity_valid
        )
        self.assertTrue(
            evidence_data.records[0].usable_for_verification
        )
        self.assertTrue(
            integrity_data.all_collected_records_valid
        )

    def test_builder_uses_snapshot_claims_not_live_record_claims(self):
        snapshot_claims = {
            "license_code": "CC-BY-SA-4.0",
        }

        record = SimpleNamespace(
            pk=102,
            evidence_type="license_terms",
            source_url="https://example.com/license",
            source_name="License page",
            collection_status="collected",
            content_sha256="c" * 64,
            evidence_sha256="d" * 64,
            claims={
                "license_code": "LIVE-RECORD-VALUE",
            },
        )

        snapshot = {
            102: {
                "integrity_valid": True,
                "usable_for_verification": True,
                "claims": snapshot_claims,
            }
        }

        evidence_data, _ = _build_evidence_records(
            records=[record],
            snapshot=snapshot,
        )

        self.assertEqual(
            evidence_data.records[0].claims,
            snapshot_claims,
        )
        self.assertNotEqual(
            evidence_data.records[0].claims,
            record.claims,
        )
