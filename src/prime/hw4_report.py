
"""Недельный отчёт для ДЗ-4."""

import logging
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

import requests

from prime.cbr import get_rate_for_day
from prime.payments import compare_databases
from prime.store import DEFAULT_DB_PATH


log = logging.getLogger(__name__)


def build_week_report(
    first_day: date,
    currency: str,
    db_path: Path = DEFAULT_DB_PATH,
) -> list[dict]:
    """Собрать недельный отчёт по платежам и курсам ЦБ."""

    payment_rows = compare_databases(first_day)

    report_rows = []

    for payment_row in payment_rows:
        day = payment_row["day"]

        try:
            rate_info = get_rate_for_day(
                day,
                currency,
                db_path,
            )

        except (
            requests.RequestException,
            ET.ParseError,
            ValueError,
            RuntimeError,
        ) as error:
            reason = f"{type(error).__name__}: {error}"

            log.warning(
                "Курс ЦБ недоступен за %s: %s",
                day,
                reason,
            )

            report_rows.append(
                {
                    **payment_row,
                    "currency": currency,
                    "rate_date": None,
                    "rate": None,
                    "revenue_currency": None,
                    "reason": reason,
                }
            )

            continue

        revenue_currency = round(
            payment_row["revenue_kopecks"]
            / 100
            / rate_info["rate"],
            2,
        )

        report_rows.append(
            {
                **payment_row,
                "currency": currency,
                "rate_date": rate_info["rate_date"],
                "rate": rate_info["rate"],
                "revenue_currency": revenue_currency,
                "reason": None,
            }
        )

    return report_rows

