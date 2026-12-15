from psycopg import errors
from db.connection import get_connection

VACANCY_COLUMNS = "id, title, min_age, pay_per_hour, hours, city, status"


# ---------- вакансии ----------

def get_all_vacancies():
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + VACANCY_COLUMNS + " FROM vacancies ORDER BY id").fetchall()


def get_vacancies_for_age(age, search=""):
    # одобренные вакансии, подходящие по возрасту, с поиском по названию
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + VACANCY_COLUMNS + " FROM vacancies "
            "WHERE status = 'approved' AND min_age <= %s AND title ILIKE %s "
            "ORDER BY id",
            (age, "%" + search + "%")).fetchall()


def create_vacancy(title, min_age, pay_per_hour, hours, city="Астана",
                   description="", category="other", schedule="", employer_id=None):
    with get_connection() as conn:
        return conn.execute(
            "INSERT INTO vacancies (title, min_age, pay_per_hour, hours, city, "
            "description, category, schedule, employer_id) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING " + VACANCY_COLUMNS,
            (title, min_age, pay_per_hour, hours, city,
             description, category, schedule, employer_id)).fetchone()


def get_pending():
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + VACANCY_COLUMNS + " FROM vacancies "
            "WHERE status = 'pending' ORDER BY id").fetchall()


def set_vacancy_status(vacancy_id, status):
    # возвращает вакансию или None, если такой нет
    with get_connection() as conn:
        return conn.execute(
            "UPDATE vacancies SET status = %s WHERE id = %s RETURNING " + VACANCY_COLUMNS,
            (status, vacancy_id)).fetchone()


# ---------- отклики ----------

def find_or_create_teen(conn, name, age):
    row = conn.execute(
        "SELECT id FROM users WHERE name = %s AND role = 'teen'", (name,)).fetchone()
    if row is not None:
        return row["id"]
    row = conn.execute(
        "INSERT INTO users (name, age, role) VALUES (%s, %s, 'teen') RETURNING id",
        (name, age)).fetchone()
    return row["id"]


def create_application(vacancy_id, teen_name, age):
    # возвращает отклик или None, если такой уже есть
    try:
        with get_connection() as conn:
            teen_id = find_or_create_teen(conn, teen_name, age)
            row = conn.execute(
                "INSERT INTO applications (vacancy_id, teen_id) VALUES (%s, %s) "
                "RETURNING id, vacancy_id, status",
                (vacancy_id, teen_id)).fetchone()
    except errors.UniqueViolation:
        return None
    row["teen_name"] = teen_name
    return row


def get_applications():
    with get_connection() as conn:
        return conn.execute(
            "SELECT a.id, a.vacancy_id, u.name AS teen_name, a.status "
            "FROM applications a JOIN users u ON u.id = a.teen_id "
            "ORDER BY a.id").fetchall()


def set_application_status(application_id, status):
    with get_connection() as conn:
        return conn.execute(
            "UPDATE applications SET status = %s WHERE id = %s "
            "RETURNING id, vacancy_id, status",
            (status, application_id)).fetchone()

VACANCY_FULL = ("v.id, v.title, v.min_age, v.pay_per_hour, v.hours, v.city, v.status, "
                "v.description, v.category, v.schedule, v.created_at, "
                "u.company_name AS company")

ORDER_BY = {
    "new": "v.created_at DESC, v.id DESC",
    "pay": "v.pay_per_hour DESC",
    "income": "(v.pay_per_hour * v.hours) DESC",
}


def search_vacancies(age, search="", city="", category="", min_pay=0, sort="new"):
    # одобренные вакансии с фильтрами; условия добавляем по одному
    sql = ("SELECT " + VACANCY_FULL + " FROM vacancies v "
           "LEFT JOIN users u ON u.id = v.employer_id "
           "WHERE v.status = 'approved' AND v.min_age <= %s AND v.pay_per_hour >= %s "
           "AND (v.title ILIKE %s OR v.description ILIKE %s)")
    like = "%" + search + "%"
    params = [age, min_pay, like, like]
    if city != "":
        sql += " AND v.city = %s"
        params.append(city)
    if category != "":
        sql += " AND v.category = %s"
        params.append(category)
    # порядок берём из словаря, а не из запроса пользователя: так нет SQL-инъекции
    sql += " ORDER BY " + ORDER_BY.get(sort, ORDER_BY["new"])
    with get_connection() as conn:
        return conn.execute(sql, params).fetchall()


def get_vacancy(vacancy_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + VACANCY_FULL + " FROM vacancies v "
            "LEFT JOIN users u ON u.id = v.employer_id "
            "WHERE v.id = %s AND v.status = 'approved'", (vacancy_id,)).fetchone()


def get_cities():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT city FROM vacancies WHERE status = 'approved' "
            "ORDER BY city").fetchall()
    return [row["city"] for row in rows]
APP_SELECT = ("SELECT a.id, a.vacancy_id, a.status, u.name AS teen_name, "
              "v.title AS vacancy_title FROM applications a "
              "JOIN users u ON u.id = a.teen_id "
              "JOIN vacancies v ON v.id = a.vacancy_id ")


def create_application_for_user(vacancy_id, teen_id):
    # отклик от конкретного аккаунта; None, если уже откликался
    try:
        with get_connection() as conn:
            return conn.execute(
                "INSERT INTO applications (vacancy_id, teen_id) VALUES (%s, %s) "
                "RETURNING id, vacancy_id, status", (vacancy_id, teen_id)).fetchone()
    except errors.UniqueViolation:
        return None


def get_applications_for_teen(teen_id):
    with get_connection() as conn:
        return conn.execute(APP_SELECT + "WHERE a.teen_id = %s ORDER BY a.id DESC",
                            (teen_id,)).fetchall()


def get_applications_for_employer(employer_id):
    with get_connection() as conn:
        return conn.execute(APP_SELECT + "WHERE v.employer_id = %s ORDER BY a.id DESC",
                            (employer_id,)).fetchall()


def set_application_status_for_employer(application_id, status, employer_id):
    # менять статус можно только у откликов на СВОИ вакансии
    # и только пока решения нет (статус new); иначе вернётся None
    with get_connection() as conn:
        return conn.execute(
            "UPDATE applications AS a SET status = %s FROM vacancies v "
            "WHERE a.id = %s AND a.vacancy_id = v.id AND v.employer_id = %s "
            "AND a.status = 'new' "
            "RETURNING a.id, a.vacancy_id, a.status",
            (status, application_id, employer_id)).fetchone()


def get_application_for_employer(application_id, employer_id):
    # отклик на вакансию этого работодателя или None
    with get_connection() as conn:
        return conn.execute(
            "SELECT a.id, a.status FROM applications a "
            "JOIN vacancies v ON v.id = a.vacancy_id "
            "WHERE a.id = %s AND v.employer_id = %s",
            (application_id, employer_id)).fetchone()


def get_employer_vacancies(employer_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + VACANCY_FULL + " FROM vacancies v "
            "LEFT JOIN users u ON u.id = v.employer_id "
            "WHERE v.employer_id = %s ORDER BY v.id DESC", (employer_id,)).fetchall()


def get_pending_full():
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + VACANCY_FULL + " FROM vacancies v "
            "LEFT JOIN users u ON u.id = v.employer_id "
            "WHERE v.status = 'pending' ORDER BY v.id").fetchall()
    
def get_application_contacts(application_id):
    # всё, что нужно для письма об отклике: вакансия, подросток, работодатель
    with get_connection() as conn:
        return conn.execute(
            "SELECT a.status, v.title, t.name AS teen_name, t.email AS teen_email, "
            "e.name AS employer_name, e.email AS employer_email "
            "FROM applications a "
            "JOIN vacancies v ON v.id = a.vacancy_id "
            "JOIN users t ON t.id = a.teen_id "
            "LEFT JOIN users e ON e.id = v.employer_id "
            "WHERE a.id = %s", (application_id,)).fetchone()


def get_vacancy_contacts(vacancy_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT v.title, v.status, e.name AS employer_name, e.email AS employer_email "
            "FROM vacancies v LEFT JOIN users e ON e.id = v.employer_id "
            "WHERE v.id = %s", (vacancy_id,)).fetchone()


def get_all_vacancies_full():
    # все вакансии любого статуса с названием компании, для модератора
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + VACANCY_FULL + " FROM vacancies v "
            "LEFT JOIN users u ON u.id = v.employer_id "
            "ORDER BY v.id DESC").fetchall()


def delete_vacancy(vacancy_id):
    # отклики на вакансию удаляются вместе с ней (ON DELETE CASCADE)
    # возвращает удалённую вакансию или None, если такой нет
    with get_connection() as conn:
        return conn.execute(
            "DELETE FROM vacancies WHERE id = %s RETURNING id, title",
            (vacancy_id,)).fetchone()