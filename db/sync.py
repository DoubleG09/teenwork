import sys

from db.connection import get_connection
from db import repository
from exchange.io_json import load_data, save_data
from exchange.io_csv import export_vacancies, import_vacancies

FIX_SEQUENCE = (
    "SELECT setval(pg_get_serial_sequence('vacancies', 'id'), "
    "COALESCE(MAX(id), 0) + 1, false) FROM vacancies"
)

INSERT_VACANCY = (
    "INSERT INTO vacancies (id, title, min_age, pay_per_hour, hours, city, status) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING"
)


def vacancy_values(v):
    return (v["id"], v["title"], v["min_age"], v["pay_per_hour"],
            v["hours"], v["city"], v["status"])


def json_to_db():
    # переносит data/teenwork.json в базу
    data = load_data()
    if data is None:
        print("Файл data/teenwork.json не найден")
        return
    vacancies, applications = data
    added_v = 0
    added_a = 0
    with get_connection() as conn:
        for v in vacancies:
            cur = conn.execute(INSERT_VACANCY, vacancy_values(v))
            added_v += cur.rowcount
        # id взяты из файла, поэтому сдвигаем счётчик, чтобы новые не повторялись
        conn.execute(FIX_SEQUENCE)
        for a in applications:
            teen = conn.execute(
                "SELECT id FROM users WHERE name = %s AND role = 'teen'",
                (a["teen_name"],)).fetchone()
            if teen is None:
                teen = conn.execute(
                "INSERT INTO users (name, role) VALUES (%s, 'teen') RETURNING id",
                (a["teen_name"],)).fetchone()
            cur = conn.execute(
                "INSERT INTO applications (vacancy_id, teen_id, status) "
                "VALUES (%s, %s, %s) ON CONFLICT (vacancy_id, teen_id) DO NOTHING",
                (a["vacancy_id"], teen["id"], a["status"]))
            added_a += cur.rowcount
    print("Из JSON добавлено вакансий:", added_v, "| откликов:", added_a)


def db_to_json():
    # выгружает базу в data/teenwork.json (резервная копия)
    vacancies = []
    for v in repository.get_all_vacancies():
        vacancies.append(dict(v))
    applications = []
    for a in repository.get_applications():
        applications.append({"vacancy_id": a["vacancy_id"],
                             "teen_name": a["teen_name"],
                             "status": a["status"]})
    save_data(vacancies, applications)
    print("В JSON выгружено вакансий:", len(vacancies), "| откликов:", len(applications))


def db_to_csv():
    # выгружает вакансии из базы в CSV для Excel
    path = export_vacancies(repository.get_all_vacancies())
    print("CSV сохранён:", path)


def csv_to_db(path):
    # загружает вакансии из CSV в базу
    items, skipped = import_vacancies(path)
    added = 0
    with get_connection() as conn:
        for v in items:
            cur = conn.execute(INSERT_VACANCY, vacancy_values(v))
            added += cur.rowcount
        conn.execute(FIX_SEQUENCE)
    print("Из CSV добавлено:", added, "| некорректных строк:", skipped)


if __name__ == "__main__":
    command = ""
    if len(sys.argv) > 1:
        command = sys.argv[1]

    if command == "json_to_db":
        json_to_db()
    elif command == "db_to_json":
        db_to_json()
    elif command == "db_to_csv":
        db_to_csv()
    elif command == "csv_to_db" and len(sys.argv) > 2:
        csv_to_db(sys.argv[2])
    else:
        print("Команды: json_to_db | db_to_json | db_to_csv | csv_to_db путь_к_файлу")