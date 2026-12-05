
"""Команды ДЗ-4."""

import argparse
import subprocess
import sys
from datetime import date, timedelta

from prime.hw4_report import build_week_report


BASE_DAY = date(2025, 4, 7)
CURRENCIES = ("USD", "CNY", "JPY")


def variant_settings(variant: int) -> tuple[date, str]:
    """Получить начало недели и валюту по номеру варианта."""
    if variant < 1:
        raise ValueError("Номер варианта должен быть положительным")

    first_day = BASE_DAY + timedelta(days=variant - 1)
    currency = CURRENCIES[(variant - 1) % 3]

    return first_day, currency


def run_report(variant: int) -> None:
    """Собрать и вывести недельный отчёт."""
    first_day, currency = variant_settings(variant)

    rows = build_week_report(
        first_day,
        currency,
    )

    print(f"Вариант: {variant}")
    print(f"Период: {first_day} — {first_day + timedelta(days=6)}")
    print(f"Валюта: {currency}")
    print()

    for row in rows:
        print(
            row["day"],
            "attempts=", row["attempts"],
            "successful=", row["successful"],
            "revenue_kopecks=", row["revenue_kopecks"],
            "currency=", row["currency"],
            "rate_date=", row["rate_date"],
            "rate=", row["rate"],
            "revenue_currency=", row["revenue_currency"],
            "reason=", row["reason"],
        )


def run_benchmark(variant: int, repeats: int, days: int = 7) -> None:
    """Запустить замеры двух баз в отдельных процессах Python."""
    first_day, _ = variant_settings(variant)

    print(f"Вариант: {variant}")
    print(
        f"Период: {first_day} — "
        f"{first_day + timedelta(days=days - 1)}"
    )
    print()

    for database in ("postgres", "clickhouse"):
        subprocess.run(
            [
                sys.executable,
                "-m",
                "prime.benchmark",
                database,
                "--first-day",
                first_day.isoformat(),
                "--repeats",
                str(repeats),
                "--days",
                str(days),
            ],
            check=True,
        )
        print()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="prime",
        description="Утренняя выручка ПРАЙМ",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    report_parser = subparsers.add_parser(
        "report",
        help="Собрать недельный отчёт",
    )
    report_parser.add_argument(
        "--variant",
        type=int,
        required=True,
    )

    benchmark_parser = subparsers.add_parser(
        "benchmark",
        help="Сравнить PostgreSQL и ClickHouse",
    )
    benchmark_parser.add_argument(
        "--variant",
        type=int,
        required=True,
    )
    benchmark_parser.add_argument(
        "--repeats",
        type=int,
        default=3,
    )

    benchmark_parser.add_argument(
        "--days",
        type=int,
        default=7,
    )

    args = parser.parse_args()

    if args.command == "report":
        run_report(args.variant)

    elif args.command == "benchmark":
        run_benchmark(
            args.variant,
            args.repeats,
            args.days,
        )


if __name__ == "__main__":
    main()

    