from psycopg import errors

from db.connection import get_connection
from db import repository


def check(name, ok):
    if ok:
        print("OK     ", name)
    else:
        print("ОШИБКА ", name)


def fails(sql, params=()):
    # True, если база отклонила запрос
    try:
        with get_connection() as conn:
            conn.execute(sql, params)
        return False
    except (errors.CheckViolation, errors.ForeignKeyViolation,
            errors.UniqueViolation, errors.NotNullViolation):
        return True


# ограничения таблиц
check("возраст вакансии 20 запрещён",
      fails("INSERT INTO vacancies (title, min_age, pay_per_hour, hours) "
            "VALUES ('Тест', 20, 1000, 3)"))
check("оплата 0 запрещена",
      fails("INSERT INTO vacancies (title, min_age, pay_per_hour, hours) "
            "VALUES ('Тест', 16, 0, 3)"))
check("отклик на несуществующую вакансию запрещён",
      fails("INSERT INTO applications (vacancy_id, teen_id) VALUES (99999, 1)"))
check("подросток 12 лет запрещён",
      fails("INSERT INTO users (name, age, role) VALUES ('Малыш', 12, 'teen')"))

# работа репозитория
vacancy = repository.create_vacancy("Тестовая вакансия", 16, 1800, 5)
check("вакансия создана со статусом pending", vacancy["status"] == "pending")
check("вакансия в списке на модерации",
      vacancy["id"] in [v["id"] for v in repository.get_pending()])

repository.set_vacancy_status(vacancy["id"], "approved")
check("после одобрения видна 16-летнему",
      len(repository.get_vacancies_for_age(16, "тестовая")) == 1)
check("не видна 15-летнему",
      len(repository.get_vacancies_for_age(15, "тестовая")) == 0)

first = repository.create_application(vacancy["id"], "Тест Аня", 16)
second = repository.create_application(vacancy["id"], "Тест Аня", 16)
check("первый отклик создан", first is not None)
check("повторный отклик отклонён", second is None)

changed = repository.set_application_status(first["id"], "accepted")
check("статус отклика изменён", changed["status"] == "accepted")

# уборка за собой
with get_connection() as conn:
    conn.execute("DELETE FROM vacancies WHERE id = %s", (vacancy["id"],))
    conn.execute("DELETE FROM users WHERE name = 'Тест Аня'")