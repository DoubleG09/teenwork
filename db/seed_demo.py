from db.connection import get_connection

DEMO = [
    # компания, название, возраст, оплата, часов, город, категория, график, описание
    ("Ромашка Медиа", "Раздача листовок у метро", 14, 1500, 4, "Астана", "promo",
     "Сб–Вс, 11:00–15:00", "Раздача рекламных листовок возле остановок. Форма выдаётся."),
    ("Ромашка Медиа", "Промоутер на выставке", 16, 2200, 6, "Алматы", "promo",
     "Пт–Вс, 10:00–16:00", "Общаться с посетителями и раздавать пробники продукции."),
    ("Кофейня Бодрость", "Помощник бариста", 16, 2000, 6, "Астана", "cafe",
     "Пн–Пт, 15:00–21:00", "Мыть посуду, помогать на кухне и в зале. Обучение на месте."),
    ("Кофейня Бодрость", "Официант на выходные", 16, 2300, 8, "Астана", "cafe",
     "Сб–Вс, 10:00–18:00", "Приём заказов и обслуживание гостей. Чаевые остаются вам."),
    ("Быстро-Курьер", "Пеший курьер", 16, 2500, 5, "Алматы", "courier",
     "Гибкий график", "Доставка документов и небольших посылок по району."),
    ("Быстро-Курьер", "Курьер на велосипеде", 16, 2800, 5, "Астана", "courier",
     "Гибкий график", "Доставка заказов в тёплый сезон. Велосипед выдаётся."),
    ("Магазин Радуга", "Выкладка товара", 14, 1700, 4, "Шымкент", "retail",
     "Пн, Ср, Пт, 16:00–20:00", "Расставлять товар на полках и поддерживать порядок."),
    ("Студия Пиксель", "Помощник SMM-менеджера", 14, 1800, 3, "Алматы", "online",
     "Удалённо, 3 часа в день", "Публиковать посты, отвечать на комментарии, подбирать картинки."),
    ("Студия Пиксель", "Модератор чата", 16, 2100, 4, "Астана", "online",
     "Удалённо, вечером", "Следить за порядком в чате сообщества и отвечать на вопросы."),
]


def get_employer(conn, company):
    row = conn.execute(
        "SELECT id FROM users WHERE role = 'employer' AND company_name = %s",
        (company,)).fetchone()
    if row is not None:
        return row["id"]
    row = conn.execute(
        "INSERT INTO users (name, role, company_name, email_verified) "
        "VALUES (%s, 'employer', %s, TRUE) RETURNING id", (company, company)).fetchone()
    return row["id"]


def seed():
    added = 0
    with get_connection() as conn:
        for company, title, min_age, pay, hours, city, category, schedule, text in DEMO:
            employer_id = get_employer(conn, company)
            exists = conn.execute(
                "SELECT id FROM vacancies WHERE title = %s AND employer_id = %s",
                (title, employer_id)).fetchone()
            if exists is not None:
                continue
            conn.execute(
                "INSERT INTO vacancies (title, min_age, pay_per_hour, hours, city, "
                "category, schedule, description, status, employer_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'approved', %s)",
                (title, min_age, pay, hours, city, category, schedule, text, employer_id))
            added += 1
    print("Добавлено демо-вакансий:", added)


if __name__ == "__main__":
    seed()