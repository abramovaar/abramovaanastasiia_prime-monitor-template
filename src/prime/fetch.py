
"""Общие функции для HTTP-запросов."""

import logging
import time

import requests


TIMEOUT = (3, 10)
ATTEMPTS = 3

log = logging.getLogger(__name__)


def get(
    url: str,
    params: dict | None = None,
) -> bytes:
    """Скачать ответ с повторными попытками при временных сбоях."""

    for attempt in range(1, ATTEMPTS + 1):
        try:
            response = requests.get(
                url,
                params=params,
                timeout=TIMEOUT,
            )

        except (requests.ConnectionError, requests.Timeout) as error:
            if attempt == ATTEMPTS:
                raise

            wait = 2 ** (attempt - 1)

            log.warning(
                "Попытка %d: %s, повтор через %d с",
                attempt,
                type(error).__name__,
                wait,
            )

            time.sleep(wait)
            continue

        status = response.status_code

        should_retry = (
            status == 429
            or 500 <= status < 600
        )

        if not should_retry:
            response.raise_for_status()
            return response.content

        if attempt == ATTEMPTS:
            response.raise_for_status()

        retry_after = response.headers.get("Retry-After", "")

        if retry_after.isdigit():
            wait = int(retry_after)
        else:
            wait = 2 ** (attempt - 1)

        log.warning(
            "Попытка %d: HTTP %d, повтор через %d с",
            attempt,
            status,
            wait,
        )

        time.sleep(wait)

    raise RuntimeError("Не удалось получить ответ")


