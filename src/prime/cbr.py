
from pathlib import Path

from prime.fetch import get
from prime.store import DEFAULT_DB_PATH, connect, get_rate as get_saved_rate, save_rate

"""Загрузка курсов валют Банка России."""

from datetime import date, datetime
import xml.etree.ElementTree as ET

from prime.fetch import get


CBR_URL = "https://www.cbr.ru/scripts/XML_daily.asp"


def fetch_rate(day: date, currency: str) -> dict:
    """Получить курс одной валюты ЦБ на запрошенный день."""

    content = get(
      CBR_URL,
      {
        "date_req": day.strftime("%d/%m/%Y"),
      },
    )

    root = ET.fromstring(content) 

    rate_date = datetime.strptime(
        root.get("Date"),
        "%d.%m.%Y",
    ).date()

    for valute in root.iter("Valute"):
        if valute.findtext("CharCode") == currency:
            rate_text = valute.findtext("VunitRate")

            if rate_text is None:
                raise RuntimeError(
                    f"В ответе ЦБ нет VunitRate для {currency}"
                )

            rate = float(rate_text.replace(",", "."))

            return {
                "requested_day": day,
                "rate_date": rate_date,
                "currency": currency,
                "rate": rate,
            }

    raise RuntimeError(
        f"В ответе ЦБ нет валюты {currency} за {day}"
    )




def get_rate_for_day(
    day: date,
    currency: str,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict:
    """Вернуть курс из кэша или загрузить его из ЦБ."""

    connection = connect(db_path)

    try:
        saved_rate = get_saved_rate(
            connection,
            day,
            currency,
        )

        if saved_rate is not None:
            return saved_rate

        rate = fetch_rate(
            day,
            currency,
        )

        save_rate(
            connection,
            rate,
        )

        return rate

    finally:
        connection.close()