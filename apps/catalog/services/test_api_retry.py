"""Tests for bounded transient API retries."""

from unittest.mock import Mock

from django.test import SimpleTestCase

from apps.catalog.services.api_retry import (
    MAX_API_ATTEMPTS,
    call_with_transient_retries,
    is_transient_api_error,
)


class FakeAPIError(Exception):
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class ApiRetryTests(SimpleTestCase):
    def test_transient_http_status_is_retryable(self):
        for status_code in (408, 425, 429, 500, 502, 503, 504):
            with self.subTest(status_code=status_code):
                self.assertTrue(
                    is_transient_api_error(
                        FakeAPIError("temporary", status_code=status_code)
                    )
                )

    def test_permanent_http_status_is_not_retryable(self):
        for status_code in (400, 401, 403, 404, 422):
            with self.subTest(status_code=status_code):
                self.assertFalse(
                    is_transient_api_error(
                        FakeAPIError("permanent", status_code=status_code)
                    )
                )

    def test_timeout_is_retryable(self):
        self.assertTrue(is_transient_api_error(TimeoutError()))

    def test_connection_error_is_retryable(self):
        self.assertTrue(is_transient_api_error(ConnectionError()))

    def test_operation_succeeds_after_transient_failures(self):
        operation = Mock(
            side_effect=[
                FakeAPIError("rate limited", status_code=429),
                FakeAPIError("server error", status_code=503),
                {"ok": True},
            ]
        )
        sleep = Mock()

        result = call_with_transient_retries(
            operation,
            operation_name="test-api",
            sleep=sleep,
        )

        self.assertEqual(result, {"ok": True})
        self.assertEqual(operation.call_count, MAX_API_ATTEMPTS)
        self.assertEqual(
            [call.args[0] for call in sleep.call_args_list],
            [0.5, 1.0],
        )

    def test_permanent_error_is_not_retried(self):
        error = FakeAPIError("unauthorized", status_code=401)
        operation = Mock(side_effect=error)
        sleep = Mock()

        with self.assertRaises(FakeAPIError):
            call_with_transient_retries(
                operation,
                operation_name="test-api",
                sleep=sleep,
            )

        operation.assert_called_once()
        sleep.assert_not_called()

    def test_transient_error_stops_at_attempt_limit(self):
        error = FakeAPIError("unavailable", status_code=503)
        operation = Mock(side_effect=error)
        sleep = Mock()

        with self.assertRaises(FakeAPIError):
            call_with_transient_retries(
                operation,
                operation_name="test-api",
                sleep=sleep,
            )

        self.assertEqual(operation.call_count, MAX_API_ATTEMPTS)
        self.assertEqual(sleep.call_count, MAX_API_ATTEMPTS - 1)

    def test_attempt_limit_cannot_exceed_policy(self):
        with self.assertRaises(ValueError):
            call_with_transient_retries(
                Mock(),
                operation_name="test-api",
                max_attempts=MAX_API_ATTEMPTS + 1,
            )

    def test_invalid_operation_is_rejected(self):
        with self.assertRaises(TypeError):
            call_with_transient_retries(
                None,
                operation_name="test-api",
            )
