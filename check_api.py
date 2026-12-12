import os

# письма в тестах не отправляем: убираем настройки почты до загрузки сайта
for name in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD",
             "BREVO_API_KEY", "MAIL_FROM"):
    os.environ.pop(name, None)

from fastapi.testclient import TestClient

from db.connection import get_connection
from web import auth, notify
from web.main import app

# вместо настоящих писем запоминаем, кому и что "отправили"
sent = []


def fake_send(to, subject, text):
    sent.append((to, subject))
    return True


auth.send_email = fake_send
notify.send_email = fake_send
# известный код, чтобы тест мог его ввести
auth.make_code = lambda: "123456"

failed = 0


def check(name, ok):
    global failed
    if ok:
        print("OK     ", name)
    else:
        print("ОШИБКА ", name)
        failed += 1


def letter_sent(to, word):
    for address, subject in sent:
        if address == to and word in subject:
            return True
    return False


def cleanup():
    # удаляем всё, что создал тест (адреса начинаются с autotest-)
    with get_connection() as conn:
        conn.execute("DELETE FROM vacancies WHERE employer_id IN "
                     "(SELECT id FROM users WHERE email LIKE 'autotest-%')")
        conn.execute("DELETE FROM users WHERE email LIKE 'autotest-%'")


def register(client, email, role, name, **extra):
    body = {"name": name, "email": email, "password": "password123", "role": role}
    body.update(extra)
    return client.post("/auth/register", json=body)


def run():
    anon = TestClient(app)
    employer = TestClient(app)
    other = TestClient(app)
    teen = TestClient(app)
    teen14 = TestClient(app)
    locked = TestClient(app)
    moderator = TestClient(app)

    # ---------- регистрация и проверка данных ----------
    r = register(employer, "autotest-emp@gmail.com", "employer", "Тест Работодатель",
                 company_name="ТестКомпания")
    check("регистрация работодателя", r.status_code == 201 and r.json()["email_verified"] is False)
    check("код подтверждения отправлен на почту", letter_sent("autotest-emp@gmail.com", "123456"))
    check("повторная регистрация той же почты запрещена",
          register(anon, "autotest-emp@gmail.com", "employer", "Дубль", company_name="X").status_code == 409)
    check("короткий пароль отклонён",
          anon.post("/auth/register", json={"name": "А", "email": "autotest-short@gmail.com",
                                            "password": "123", "role": "teen", "age": 16}).status_code == 422)
    check("подросток 12 лет не регистрируется",
          register(anon, "autotest-kid@gmail.com", "teen", "Малыш", age=12).status_code == 422)
    check("работодатель без компании отклонён",
          register(anon, "autotest-nocomp@gmail.com", "employer", "Без компании").status_code == 422)

    # ---------- подтверждение почты кодом ----------
    vacancy_body = {"title": "АвтоТест вакансия", "min_age": 16, "pay_per_hour": 2000,
                    "hours": 4, "city": "Астана", "description": "Тестовая вакансия",
                    "category": "other", "schedule": "тест"}
    check("без подтверждения почты вакансию создать нельзя",
          employer.post("/vacancies", json=vacancy_body).status_code == 403)
    check("неверный код отклонён",
          employer.post("/auth/verify", json={"code": "000000"}).status_code == 400)
    r = employer.post("/auth/verify", json={"code": "123456"})
    check("верный код подтверждает почту", r.status_code == 200 and r.json()["email_verified"] is True)

    # блокировка после 5 неверных попыток
    register(locked, "autotest-lock@gmail.com", "teen", "Тест Блок", age=15)
    codes = []
    for i in range(5):
        codes.append(locked.post("/auth/verify", json={"code": "000000"}).status_code)
    check("5 неверных кодов подряд дают 400", codes == [400, 400, 400, 400, 400])
    check("после 5 ошибок даже верный код блокируется",
          locked.post("/auth/verify", json={"code": "123456"}).status_code == 429)
    check("новый код нельзя запросить чаще раза в минуту",
          locked.post("/auth/resend").status_code == 429)

    # ---------- вакансия и модерация ----------
    r = employer.post("/vacancies", json=vacancy_body)
    check("подтверждённый работодатель создаёт вакансию",
          r.status_code == 201 and r.json()["status"] == "pending")
    vid = r.json()["id"]

    check("без входа модерировать нельзя (401)",
          anon.post("/moderation/" + str(vid), json={"approve": True}).status_code == 401)

    register(teen, "autotest-teen@gmail.com", "teen", "Тест Подросток", age=16)
    check("подросток не создаёт вакансии (403)", teen.post("/vacancies", json=vacancy_body).status_code == 403)
    check("подросток не модерирует (403)",
          teen.post("/moderation/" + str(vid), json={"approve": True}).status_code == 403)
    check("подросток не видит аналитику (403)", teen.get("/analytics").status_code == 403)
    check("работодатель не видит очередь модерации (403)",
          employer.get("/moderation/pending").status_code == 403)

    search = {"age": 16, "search": "АвтоТест"}
    check("неодобренная вакансия не видна подросткам",
          len(anon.get("/vacancies", params=search).json()) == 0)

    # модератор создаётся напрямую в базе
    with get_connection() as conn:
        conn.execute("INSERT INTO users (name, role, email, password_hash, email_verified) "
                     "VALUES ('Тест Модератор', 'moderator', %s, %s, TRUE)",
                     ("autotest-mod@gmail.com", auth.hash_password("password123")))
    check("неверный пароль не пускает",
          moderator.post("/auth/login", json={"email": "autotest-mod@gmail.com", "password": "wrong-pass"}).status_code == 401)
    check("модератор входит",
          moderator.post("/auth/login", json={"email": "autotest-mod@gmail.com", "password": "password123"}).status_code == 200)
    check("модератор видит вакансию в очереди",
          vid in [v["id"] for v in moderator.get("/moderation/pending").json()])
    r = moderator.post("/moderation/" + str(vid), json={"approve": True})
    check("модератор одобряет вакансию", r.status_code == 200 and r.json()["status"] == "approved")
    check("работодателю ушло письмо об одобрении", letter_sent("autotest-emp@gmail.com", "опубликована"))
    check("модератор видит аналитику", moderator.get("/analytics").status_code == 200)

    # ---------- поиск и возраст ----------
    check("одобренная вакансия видна 16-летнему", len(anon.get("/vacancies", params=search).json()) == 1)
    check("16+ вакансия не видна 14-летнему",
          len(anon.get("/vacancies", params={"age": 14, "search": "АвтоТест"}).json()) == 0)
    check("возраст 12 в поиске отклонён",
          anon.get("/vacancies", params={"age": 12}).status_code == 422)
    check("страница вакансии открывается", anon.get("/vacancies/" + str(vid)).status_code == 200)
    check("несуществующая вакансия даёт 404", anon.get("/vacancies/99999999").status_code == 404)

    # ---------- отклики ----------
    check("без входа откликнуться нельзя (401)",
          anon.post("/applications", json={"vacancy_id": vid}).status_code == 401)
    r = teen.post("/applications", json={"vacancy_id": vid})
    check("подросток откликается", r.status_code == 201 and r.json()["status"] == "new")
    app_id = r.json()["id"]
    check("работодателю ушло письмо о новом отклике", letter_sent("autotest-emp@gmail.com", "Новый отклик"))
    check("повторный отклик запрещён (409)",
          teen.post("/applications", json={"vacancy_id": vid}).status_code == 409)

    register(teen14, "autotest-teen14@gmail.com", "teen", "Тест Четырнадцать", age=14)
    check("14-летний не откликается на вакансию 16+ (404)",
          teen14.post("/applications", json={"vacancy_id": vid}).status_code == 404)

    # ---------- решение работодателя ----------
    check("работодатель видит отклик",
          app_id in [a["id"] for a in employer.get("/employer/applications").json()])

    register(other, "autotest-other@gmail.com", "employer", "Чужой Работодатель", company_name="Чужая")
    other.post("/auth/verify", json={"code": "123456"})
    check("чужой работодатель не видит отклик",
          app_id not in [a["id"] for a in other.get("/employer/applications").json()])
    check("чужой работодатель не меняет статус (404)",
          other.patch("/applications/" + str(app_id), json={"status": "accepted"}).status_code == 404)
    check("подросток не меняет статус отклика (403)",
          teen.patch("/applications/" + str(app_id), json={"status": "accepted"}).status_code == 403)
    check("неизвестный статус отклонён",
          employer.patch("/applications/" + str(app_id), json={"status": "abc"}).status_code == 422)
    r = employer.patch("/applications/" + str(app_id), json={"status": "accepted"})
    check("работодатель принимает отклик", r.status_code == 200 and r.json()["status"] == "accepted")
    check("подростку ушло письмо о решении", letter_sent("autotest-teen@gmail.com", "принят"))
    mine = teen.get("/my/applications").json()
    check("подросток видит статус в кабинете", len(mine) == 1 and mine[0]["status"] == "accepted")

    # ---------- выход ----------
    teen.post("/auth/logout")
    check("после выхода кабинет закрыт (401)", teen.get("/auth/me").status_code == 401)


try:
    cleanup()   # на случай прошлого неудачного запуска
    run()
finally:
    cleanup()

print()
if failed == 0:
    print("Все проверки прошли")
else:
    print("Не прошло проверок:", failed)