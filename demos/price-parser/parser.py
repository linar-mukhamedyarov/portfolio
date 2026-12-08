"""
Сравнение прайсов поставщиков из HTML-таблиц.

Запуск:
    python parser.py
    python parser.py --data data --tons 12 --out report.csv

Что делает:
    1. Читает все .html из папки data/
    2. Достаёт из таблиц позицию и цену за тонну
    3. Показывает лучшую цену по каждой позиции
    4. Считает экономию на партии и пишет report.csv

Зависимостей нет — только стандартная библиотека Python 3.9+.
В реальном проекте сюда добавляется requests + расписание (cron/Планировщик Windows).
"""

import argparse
import csv
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

SUPPLIERS = {
    "metallservis": "МеталлСервис",
    "uralstal": "УралСталь",
    "tdmetall": "ТД Металл",
}


class PriceParser(HTMLParser):
    """Достаёт строки таблицы: [позиция, цена, наличие]."""

    def __init__(self):
        super().__init__()
        self.rows = []
        self._row = None
        self._cell = None
        self._in_cell = False

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
            self._in_cell = True

    def handle_data(self, data):
        if self._in_cell:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._in_cell:
            text = " ".join("".join(self._cell).split())
            self._row.append(text)
            self._in_cell = False
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None


def parse_price(value: str):
    digits = re.sub(r"\D", "", value)
    return int(digits) if digits else None


def load_prices(data_dir: Path):
    """Возвращает {позиция: {поставщик: цена}}."""
    prices = {}
    files = sorted(data_dir.glob("*.html"))
    if not files:
        raise SystemExit(f"В папке {data_dir} нет HTML-файлов")

    for path in files:
        parser = PriceParser()
        parser.feed(path.read_text(encoding="utf-8"))
        supplier = SUPPLIERS.get(path.stem, path.stem)

        for row in parser.rows:
            if len(row) < 2:
                continue
            price = parse_price(row[1])
            if price is None:  # строка-заголовок
                continue
            product = row[0].strip()
            prices.setdefault(product, {})[supplier] = price

    return prices


def money(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " ₽"


def print_report(prices, tons: int):
    print(f"\nСравнение прайсов · позиций: {len(prices)}\n" + "─" * 58)
    savings_per_ton = 0

    for product, by_supplier in prices.items():
        if len(by_supplier) < 2:
            continue
        best_supplier = min(by_supplier, key=by_supplier.get)
        best = by_supplier[best_supplier]
        worst = max(by_supplier.values())
        diff = worst - best
        savings_per_ton += diff

        print(f"\n{product}")
        for supplier, price in sorted(by_supplier.items(), key=lambda item: item[1]):
            mark = "  ← лучшая" if supplier == best_supplier else ""
            print(f"  {supplier:<14} {money(price):>14} / т{mark}")
        print(f"  выгода: {money(diff)} / т")

    total = savings_per_ton * tons
    print("\n" + "─" * 58)
    print(f"Партия: {tons} т · потенциальная экономия: {money(total)}")
    return savings_per_ton, total


def write_csv(prices, path: Path):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["Позиция", "Поставщик", "Цена, ₽/т", "Лучшая цена", "Выгода, ₽/т"])
        for product, by_supplier in prices.items():
            if len(by_supplier) < 2:
                continue
            best_supplier = min(by_supplier, key=by_supplier.get)
            best = by_supplier[best_supplier]
            worst = max(by_supplier.values())
            for supplier, price in sorted(by_supplier.items(), key=lambda item: item[1]):
                writer.writerow([
                    product,
                    supplier,
                    price,
                    "да" if supplier == best_supplier else "",
                    worst - best,
                ])
    print(f"CSV сохранён: {path.resolve()}")


def main():
    ap = argparse.ArgumentParser(description="Сравнение прайсов поставщиков")
    ap.add_argument("--data", default="data", help="папка с HTML-прайсами")
    ap.add_argument("--tons", type=int, default=12, help="размер партии, тонн")
    ap.add_argument("--out", default="report.csv", help="файл отчёта CSV")
    args = ap.parse_args()

    prices = load_prices(Path(args.data))
    print_report(prices, args.tons)
    write_csv(prices, Path(args.out))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    main()
