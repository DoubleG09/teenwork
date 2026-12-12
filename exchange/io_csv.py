import csv
import os

from analytics.stats import (with_income, average_pay, average_income,
                             total_income, count_by_status)

FOLDER = "data"
FIELDS = ["id", "title", "min_age", "pay_per_hour", "hours", "city", "status"]
NUMBER_FIELDS = ["id", "min_age", "pay_per_hour", "hours"]


def make_folder():
    if not os.path.exists(FOLDER):
        os.makedirs(FOLDER)


def export_vacancies(vacancies):
    make_folder()
    path = os.path.join(FOLDER, "vacancies.csv")
    # utf-8-sig и ; нужны, чтобы Excel нормально открыл русский текст
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS + ["income"], delimiter=";")
        writer.writeheader()
        for v in with_income(vacancies):
            writer.writerow(v)
    return path


def export_summary(vacancies):
    make_folder()
    path = os.path.join(FOLDER, "report.csv")
    rows = [
        ["Всего вакансий", len(vacancies)],
        ["Средняя оплата в час", average_pay(vacancies)],
        ["Средний доход за смену", average_income(vacancies)],
        ["Суммарный доход за смену", total_income(vacancies)],
    ]
    statuses = count_by_status(vacancies)
    for status in statuses:
        rows.append(["Статус " + status, statuses[status]])
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["Показатель", "Значение"])
        writer.writerows(rows)
    return path


def import_vacancies(path):
    # возвращает список вакансий и число пропущенных строк
    result = []
    skipped = 0
    with open(path, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            try:
                vacancy = {}
                for field in FIELDS:
                    vacancy[field] = row[field].strip()
                # из CSV всё приходит строками, числа надо превратить обратно
                for field in NUMBER_FIELDS:
                    vacancy[field] = int(vacancy[field])
                if vacancy["min_age"] != 14 and vacancy["min_age"] != 16:
                    skipped += 1
                    continue
            except (KeyError, ValueError, AttributeError):
                skipped += 1
                continue
            result.append(vacancy)
    return result, skipped
