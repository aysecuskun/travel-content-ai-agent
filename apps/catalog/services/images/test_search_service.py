
from unittest.mock import Mock, patch
from django.test import TestCase

from apps.catalog.models import (
    DiscoveryRun,
    ImageCandidate,
    ImageSearchRun,
)
from apps.catalog.services.images.search_service import (
    ImageSearchServiceError,
    run_wikimedia_image_search,
)
from apps.catalog.services.images.wikimedia_client import (
    WikimediaClientError,
    WikimediaImageCandidate,
)


class WikimediaImageSearchServiceTests(TestCase):

    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi görsel pilotu",
        )

        self.search_run = ImageSearchRun.objects.create(
            discovery_run=self.discovery_run,
            provider=ImageSearchRun.Provider.WIKIMEDIA,
            search_query="Galata Tower",
            requested_count=10,
        )

    def make_candidate(self):
        return WikimediaImageCandidate(
            provider_image_id="galata-123",
            image_url="https://upload.wikimedia.org/example.jpg",
            thumbnail_url="https://upload.wikimedia.org/thumb/example.jpg",
            source_page_url="https://commons.wikimedia.org/wiki/File:Example.jpg",
            title="File:Galata Tower.jpg",
            photographer_name="Example Photographer",
            rights_holder="",
            license_code="CC BY-SA 4.0",
            license_name="Creative Commons Attribution-Share Alike 4.0",
            license_url="https://creativecommons.org/licenses/by-sa/4.0/",
            attribution_required=True,
            attribution_text="Example Photographer / Wikimedia",
            width=1600,
            height=1200,
            file_format="jpeg",
            raw_provider_data={"pageid": 123},
            rights_evidence={
                "provider": "wikimedia",
                "metadata_snapshot": {
                    "LicenseShortName": "CC BY-SA 4.0",
                },
            },
        )

    def make_client(self, candidates=None, error=None):
        client = Mock()

        if error:
            client.search_images.side_effect = error
        else:
            client.search_images.return_value = candidates or []

        return client

    def test_successful_search_persists_candidates(self):
        client = self.make_client(
            candidates=[self.make_candidate()],
        )

        result = run_wikimedia_image_search(
            self.search_run,
            client=client,
        )

        self.search_run.refresh_from_db()

        self.assertEqual(
            self.search_run.status,
            ImageSearchRun.Status.COMPLETED,
        )
        self.assertEqual(self.search_run.results_count, 1)
        self.assertIsNotNone(self.search_run.started_at)
        self.assertIsNotNone(self.search_run.completed_at)
        self.assertEqual(result["created"], 1)
        self.assertEqual(result["total_persisted"], 1)

        client.search_images.assert_called_once_with(
            "Galata Tower",
            limit=10,
        )

        self.assertEqual(
            ImageCandidate.objects.filter(
                search_run=self.search_run,
            ).count(),
            1,
        )

    def test_empty_search_is_completed_with_zero_results(self):
        client = self.make_client(candidates=[])

        result = run_wikimedia_image_search(
            self.search_run,
            client=client,
        )

        self.search_run.refresh_from_db()

        self.assertEqual(
            self.search_run.status,
            ImageSearchRun.Status.COMPLETED,
        )
        self.assertEqual(self.search_run.results_count, 0)
        self.assertEqual(result["total_persisted"], 0)
        self.assertIsNotNone(self.search_run.completed_at)

    def test_wikimedia_error_marks_search_as_failed(self):
        client = self.make_client(
            error=WikimediaClientError("Wikimedia API error"),
        )

        with self.assertRaises(ImageSearchServiceError):
            run_wikimedia_image_search(
                self.search_run,
                client=client,
            )

        self.search_run.refresh_from_db()

        self.assertEqual(
            self.search_run.status,
            ImageSearchRun.Status.FAILED,
        )
        self.assertIn(
            "Wikimedia API error",
            self.search_run.error_message,
        )
        self.assertIsNotNone(self.search_run.completed_at)

    def test_unexpected_error_marks_search_as_failed(self):
        client = self.make_client(
            error=RuntimeError("Unexpected error"),
        )

        with self.assertRaises(RuntimeError):
            run_wikimedia_image_search(
                self.search_run,
                client=client,
            )

        self.search_run.refresh_from_db()

        self.assertEqual(
            self.search_run.status,
            ImageSearchRun.Status.FAILED,
        )
        self.assertIn(
            "Unexpected error",
            self.search_run.error_message,
        )

    def test_running_search_cannot_be_started_again(self):
        self.search_run.status = ImageSearchRun.Status.RUNNING
        self.search_run.save()

        client = self.make_client()

        with self.assertRaises(ValueError):
            run_wikimedia_image_search(
                self.search_run,
                client=client,
            )

        client.search_images.assert_not_called()

    def test_wrong_provider_is_rejected(self):
        self.search_run.provider = ImageSearchRun.Provider.PIXABAY
        self.search_run.save()

        client = self.make_client()

        with self.assertRaises(ValueError):
            run_wikimedia_image_search(
                self.search_run,
                client=client,
            )

        client.search_images.assert_not_called()

    def test_empty_query_is_rejected(self):
        self.search_run.search_query = "   "
        self.search_run.save()

        with self.assertRaises(ValueError):
            run_wikimedia_image_search(self.search_run)

    def test_invalid_requested_count_is_rejected(self):
        self.search_run.requested_count = 51
        self.search_run.save()

        with self.assertRaises(ValueError):
            run_wikimedia_image_search(self.search_run)

    def test_new_candidates_are_never_automatically_approved(self):
        client = self.make_client(
            candidates=[self.make_candidate()],
        )

        run_wikimedia_image_search(
            self.search_run,
            client=client,
        )

        candidate = ImageCandidate.objects.get(
            search_run=self.search_run,
        )

        self.assertEqual(
            candidate.copyright_status,
            ImageCandidate.CopyrightStatus.UNVERIFIED,
        )
        self.assertIsNone(candidate.commercial_use_allowed)
        self.assertIsNone(candidate.modification_allowed)
        self.assertFalse(candidate.selected_for_use)

    def test_completed_search_can_be_run_again(self):
        first_client = self.make_client(
            candidates=[self.make_candidate()],
        )

        run_wikimedia_image_search(
            self.search_run,
            client=first_client,
        )

        second_client = self.make_client(
            candidates=[self.make_candidate()],
        )

        result = run_wikimedia_image_search(
            self.search_run,
            client=second_client,
        )

        self.search_run.refresh_from_db()

        self.assertEqual(
            self.search_run.status,
            ImageSearchRun.Status.COMPLETED,
        )
        self.assertEqual(self.search_run.results_count, 1)
        self.assertEqual(result["created"], 0)
        self.assertEqual(result["updated"], 1)
        self.assertEqual(
            ImageCandidate.objects.filter(
                search_run=self.search_run,
            ).count(),
            1,
        )

    @patch(
        "apps.catalog.services.images.search_service.verify_image_rights"
    )
    @patch(
        "apps.catalog.services.images.search_service.collect_wikimedia_rights_evidence",
        side_effect=RuntimeError("Evidence collection failed"),
    )
    def test_rights_verification_runs_after_collection_failure(
        self,
        mock_collect,
        mock_verify,
    ):
        mock_verify.return_value = Mock(
            pk=42,
            decision="review",
        )

        client = self.make_client(
            candidates=[self.make_candidate()],
        )

        result = run_wikimedia_image_search(
            self.search_run,
            client=client,
        )

        mock_collect.assert_called_once()
        mock_verify.assert_called_once()

        rights_result = result["rights_evidence"]

        self.assertEqual(
            rights_result["failed_collections"],
            1,
        )
        self.assertEqual(
            rights_result["successful_verifications"],
            1,
        )
        self.assertEqual(
            rights_result["decisions"]["review"],
            1,
        )
        self.assertEqual(
            rights_result["verifications"][0]["verification_id"],
            42,
        )

    @patch(
        "apps.catalog.services.images.search_service.verify_image_rights",
        side_effect=RuntimeError("Verification failed"),
    )
    @patch(
        "apps.catalog.services.images.search_service.collect_wikimedia_rights_evidence",
        side_effect=RuntimeError("Evidence collection failed"),
    )
    def test_verification_failure_does_not_stop_search(
        self,
        mock_collect,
        mock_verify,
    ):
        client = self.make_client(
            candidates=[self.make_candidate()],
        )

        result = run_wikimedia_image_search(
            self.search_run,
            client=client,
        )

        self.search_run.refresh_from_db()

        self.assertEqual(
            self.search_run.status,
            ImageSearchRun.Status.COMPLETED,
        )
        self.assertEqual(
            result["rights_evidence"]["failed_verifications"],
            1,
        )
        self.assertEqual(
            result["rights_evidence"]["successful_verifications"],
            0,
        )
        mock_verify.assert_called_once()
