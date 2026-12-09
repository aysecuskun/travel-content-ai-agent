"""Bounded retries for transient external API failures."""

import logging
import time


logger = logging.getLogger(__name__)

MAX_API_ATTEMPTS = 3
INITIAL_RETRY_DELAY_SECONDS = 0.5
MAX_RETRY_DELAY_SECONDS = 2.0
RETRYABLE_HTTP_STATUS_CODES = {408, 425, 429, 500, 502, 503, 504}


def is_transient_api_error(exc):
    """Return True only for recognizable transient transport/API failures."""

    status_code = getattr(exc, "status_code", None)
    if status_code is None:
        response = getattr(exc, "response", None)
        status_code = getattr(response, "status_code", None)

    if status_code in RETRYABLE_HTTP_STATUS_CODES:
        return True

    exception_names = {
        cls.__name__.lower()
        for cls in type(exc).__mro__
    }
    transient_names = {
        "timeout",
        "timeoutex",
        "timeouterror",
        "connecterror",
        "connectionerror",
        "apiconnectionerror",
        "apitimeouterror",
        "ratelimiterror",
        "internalservererror",
    }
    if exception_names.intersection(transient_names):
        return True

    return False


def call_with_transient_retries(
    operation,
    *,
    operation_name,
    max_attempts=MAX_API_ATTEMPTS,
    sleep=time.sleep,
):
    """Retry a single external API operation, never a whole agent workflow."""

    if not callable(operation):
        raise TypeError("operation callable olmalıdır.")
    if not isinstance(max_attempts, int) or isinstance(max_attempts, bool):
        raise ValueError("max_attempts pozitif bir tam sayı olmalıdır.")
    if max_attempts < 1 or max_attempts > MAX_API_ATTEMPTS:
        raise ValueError(
            f"max_attempts 1 ile {MAX_API_ATTEMPTS} arasında olmalıdır."
        )

    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except Exception as exc:
            if attempt >= max_attempts or not is_transient_api_error(exc):
                raise

            delay = min(
                INITIAL_RETRY_DELAY_SECONDS * (2 ** (attempt - 1)),
                MAX_RETRY_DELAY_SECONDS,
            )
            logger.warning(
                "Transient API failure for %s (attempt %s/%s); retrying in %.1fs.",
                operation_name,
                attempt,
                max_attempts,
                delay,
            )
            sleep(delay)
