"""Tests for atomic DiscoveryRun lifecycle transitions."""

from django.test import TestCase

from apps.catalog.models import DiscoveryRun
from apps.catalog.services.discovery_runner import (
    process_discovery_candidates,
    release_discovery_run,
    start_discovery_run,
)


class DiscoveryRunLifecycleTests(TestCase):
    def setUp(self):
        self.discovery_run = DiscoveryRun.objects.create(
            name="Discovery Run Lifecycle Test",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

    def test_start_claims_pending_run_atomically(self):
        started_run = start_discovery_run(self.discovery_run)

        self.assertEqual(
            started_run.status,
            DiscoveryRun.Status.RUNNING,
        )
        self.assertIsNotNone(started_run.started_at)
        self.assertIsNone(started_run.completed_at)

    def test_second_start_cannot_claim_already_running_run(self):
        start_discovery_run(self.discovery_run)

        with self.assertRaises(ValueError):
            start_discovery_run(self.discovery_run)

        self.discovery_run.refresh_from_db()
        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.RUNNING,
        )

    def test_release_returns_unprocessed_run_to_pending(self):
        start_discovery_run(self.discovery_run)

        released = release_discovery_run(self.discovery_run.pk)

        self.assertTrue(released)
        self.discovery_run.refresh_from_db()
        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.PENDING,
        )
        self.assertIsNone(self.discovery_run.started_at)
        self.assertIsNone(self.discovery_run.completed_at)

    def test_release_does_not_reset_run_after_candidate_processing_started(self):
        start_discovery_run(self.discovery_run)
        DiscoveryRun.objects.filter(pk=self.discovery_run.pk).update(
            candidates_found=1,
        )

        released = release_discovery_run(self.discovery_run.pk)

        self.assertFalse(released)
        self.discovery_run.refresh_from_db()
        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.RUNNING,
        )
        self.assertEqual(self.discovery_run.candidates_found, 1)

    def test_candidate_runner_continues_an_already_claimed_run(self):
        start_discovery_run(self.discovery_run)

        result = process_discovery_candidates(
            self.discovery_run,
            [],
            run_already_started=True,
        )

        self.assertEqual(result.candidates_found, 0)
        self.discovery_run.refresh_from_db()
        self.assertEqual(
            self.discovery_run.status,
            DiscoveryRun.Status.COMPLETED,
        )
        self.assertIsNotNone(self.discovery_run.completed_at)

