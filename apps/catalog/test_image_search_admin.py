
from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.test import TestCase

from apps.catalog.admin import ImageSearchRunAdmin
from apps.catalog.models import DiscoveryRun, ImageSearchRun


class ImageSearchRunAdminTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.model_admin = ImageSearchRunAdmin(
            ImageSearchRun,
            self.site,
        )

        self.discovery_run = DiscoveryRun.objects.create(
            name="Galata Kulesi Görsel Araştırması",
            item_type=DiscoveryRun.ItemType.DESTINATION,
            country="Türkiye",
            city="İstanbul",
        )

        self.request = type("Request", (), {})()

    def create_search_run(
        self,
        provider=ImageSearchRun.Provider.WIKIMEDIA,
        status=ImageSearchRun.Status.PENDING,
        search_query="Galata Tower",
    ):
        return ImageSearchRun.objects.create(
            discovery_run=self.discovery_run,
            provider=provider,
            status=status,
            search_query=search_query,
            requested_count=10,
        )

    @patch("apps.catalog.admin.run_wikimedia_image_search")
    def test_successful_wikimedia_search(self, mock_search):
        search_run = self.create_search_run()

        mock_search.return_value = {
            "search_run_id": search_run.pk,
            "status": ImageSearchRun.Status.COMPLETED,
            "results_count": 5,
            "created": 5,
            "updated": 0,
            "total_persisted": 5,
        }

        with patch.object(self.model_admin, "message_user") as message_user:
            self.model_admin.start_wikimedia_search(
                self.request,
                ImageSearchRun.objects.filter(pk=search_run.pk),
            )

        mock_search.assert_called_once_with(search_run)
        message_user.assert_called_once()

        message = message_user.call_args.args[1]
        self.assertIn("Tamamlanan: 1", message)
        self.assertIn("Başarısız: 0", message)
        self.assertIn("Atlanan: 0", message)

    @patch("apps.catalog.admin.run_wikimedia_image_search")
    def test_failed_wikimedia_search_is_counted(self, mock_search):
        search_run = self.create_search_run()

        mock_search.side_effect = RuntimeError(
            "Test amaçlı arama hatası."
        )

        with patch.object(self.model_admin, "message_user") as message_user:
            self.model_admin.start_wikimedia_search(
                self.request,
                ImageSearchRun.objects.filter(pk=search_run.pk),
            )

        mock_search.assert_called_once_with(search_run)
        message_user.assert_called_once()

        message = message_user.call_args.args[1]
        self.assertIn("Tamamlanan: 0", message)
        self.assertIn("Başarısız: 1", message)
        self.assertIn("Atlanan: 0", message)

    @patch("apps.catalog.admin.run_wikimedia_image_search")
    def test_non_wikimedia_provider_is_skipped(self, mock_search):
        search_run = self.create_search_run(
            provider=ImageSearchRun.Provider.PIXABAY,
        )

        with patch.object(self.model_admin, "message_user") as message_user:
            self.model_admin.start_wikimedia_search(
                self.request,
                ImageSearchRun.objects.filter(pk=search_run.pk),
            )

        mock_search.assert_not_called()
        message_user.assert_called_once()

        message = message_user.call_args.args[1]
        self.assertIn("Tamamlanan: 0", message)
        self.assertIn("Başarısız: 0", message)
        self.assertIn("Atlanan: 1", message)

    @patch("apps.catalog.admin.run_wikimedia_image_search")
    def test_running_search_is_skipped(self, mock_search):
        search_run = self.create_search_run(
            status=ImageSearchRun.Status.RUNNING,
        )

        with patch.object(self.model_admin, "message_user") as message_user:
            self.model_admin.start_wikimedia_search(
                self.request,
                ImageSearchRun.objects.filter(pk=search_run.pk),
            )

        mock_search.assert_not_called()
        message_user.assert_called_once()

        message = message_user.call_args.args[1]
        self.assertIn("Atlanan: 1", message)

    @patch("apps.catalog.admin.run_wikimedia_image_search")
    def test_multiple_searches_are_processed_independently(
        self,
        mock_search,
    ):
        first = self.create_search_run()
        second = self.create_search_run(
            search_query="Galata Tower Istanbul",
        )
        third = self.create_search_run(
            provider=ImageSearchRun.Provider.PIXABAY,
        )

        mock_search.side_effect = [
            {
                "search_run_id": first.pk,
                "status": ImageSearchRun.Status.COMPLETED,
                "results_count": 3,
                "created": 3,
                "updated": 0,
                "total_persisted": 3,
            },
            RuntimeError("İkinci arama başarısız."),
        ]

        queryset = ImageSearchRun.objects.filter(
            pk__in=[first.pk, second.pk, third.pk]
        )

        with patch.object(self.model_admin, "message_user") as message_user:
            self.model_admin.start_wikimedia_search(
                self.request,
                queryset,
            )

        self.assertEqual(mock_search.call_count, 2)
        message_user.assert_called_once()

        message = message_user.call_args.args[1]
        self.assertIn("Tamamlanan: 1", message)
        self.assertIn("Başarısız: 1", message)
        self.assertIn("Atlanan: 1", message)
