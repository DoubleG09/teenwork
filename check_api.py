import os
import sys

# письма в тестах не отправляем: убираем настройки почты до загрузки сайта
for name in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD",
             "BREVO_API_KEY", "MAIL_FROM"):
    os.environ.pop(name, None)

from fastapi.testclient import TestClient

from exchange import io_csv, io_json

# файлы выгрузки пишем отдельно, чтобы тесты не затёрли ваши данные в data/
io_json.FILE_NAME = os.path.join("data", "test_api.json")
io_csv.FOLDER = os.path.join("data", "test_api")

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


def letters_count(to, word):
    # сколько писем с этим словом в теме ушло на этот адрес
    total = 0
    for address, subject in sent:
        if address == to and word in subject:
            total += 1
    return total


def letter_sent(to, word):
    return letters_count(to, word) > 0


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


def changed(body, **changes):
    # копия тела запроса с изменёнными полями
    result = dict(body)
    result.update(changes)
    return result


def run():
    anon = TestClient(app)
    employer = TestClient(app)
    other = TestClient(app)
    teen = TestClient(app)
    teen14 = TestClient(app)
    locked = TestClient(app)
    moderator = TestClient(app)

    emp_mail = "autotest-emp@gmail.com"
    teen_mail = "autotest-teen@gmail.com"
    teen14_mail = "autotest-teen14@gmail.com"

    # ---------- регистрация и проверка данных ----------
    r = register(employer, emp_mail, "employer", "Тест Работодатель",
                 company_name="ТестКомпания")
    check("регистрация работодателя", r.status_code == 201 and r.json()["email_verified"] is False)
    check("код подтверждения отправлен на почту", letter_sent(emp_mail, "123456"))
    check("повторная регистрация той же почты запрещена",
          register(anon, emp_mail, "employer", "Дубль", company_name="X").status_code == 409)
    check("почта в другом регистре тоже считается занятой",
          register(anon, "AUTOTEST-EMP@gmail.com", "employer", "Дубль 2",
                   company_name="X").status_code == 409)
    check("короткий пароль отклонён",
          anon.post("/auth/register", json={"name": "А", "email": "autotest-short@gmail.com",
                                            "password": "123", "role": "teen", "age": 16}).status_code == 422)
    check("подросток 12 лет не регистрируется",
          register(anon, "autotest-kid@gmail.com", "teen", "Малыш", age=12).status_code == 422)
    check("подросток 18 лет не регистрируется",
          register(anon, "autotest-adult@gmail.com", "teen", "Взрослый", age=18).status_code == 422)
    check("работодатель без компании отклонён",
          register(anon, "autotest-nocomp@gmail.com", "employer", "Без компании").status_code == 422)
    check("регистрация модератора через сайт запрещена",
          register(anon, "autotest-hack@gmail.com", "moderator", "Хакер").status_code == 422)
    check("без входа профиль закрыт (401)", anon.get("/auth/me").status_code == 401)

    # ---------- подтверждение почты кодом ----------
    vacancy_body = {"title": "АвтоТест вакансия", "min_age": 16, "pay_per_hour": 2000,
                    "hours": 4, "city": "Астана", "description": "Тестовая вакансия",
                    "category": "other", "schedule": "тест"}
    check("без подтверждения почты вакансию создать нельзя",
          employer.post("/vacancies", json=vacancy_body).status_code == 403)
    check("неверный код отклонён",
          employer.post("/auth/verify", json={"code": "000000"}).status_code == 400)
    check("код не из 6 цифр отклонён",
          employer.post("/auth/verify", json={"code": "12ab"}).status_code == 422)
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

    # ---------- проверка данных вакансии (pydantic) ----------
    bad_values = [("min_age", 15), ("pay_per_hour", 0), ("hours", 0),
                  ("title", ""), ("category", "weapons")]
    for field, value in bad_values:
        r = employer.post("/vacancies", json=changed(vacancy_body, **{field: value}))
        check("вакансия с неверным полем " + field + " отклонена (422)", r.status_code == 422)

    # ---------- вакансия и модерация ----------
    r = employer.post("/vacancies", json=vacancy_body)
    check("подтверждённый работодатель создаёт вакансию",
          r.status_code == 201 and r.json()["status"] == "pending")
    vid = r.json()["id"]

    check("без входа модерировать нельзя (401)",
          anon.post("/moderation/" + str(vid), json={"approve": True}).status_code == 401)

    register(teen, teen_mail, "teen", "Тест Подросток", age=16)
    check("подросток не создаёт вакансии (403)", teen.post("/vacancies", json=vacancy_body).status_code == 403)
    check("подросток не модерирует (403)",
          teen.post("/moderation/" + str(vid), json={"approve": True}).status_code == 403)
    check("подросток не видит аналитику (403)", teen.get("/analytics").status_code == 403)
    check("работодатель не видит очередь модерации (403)",
          employer.get("/moderation/pending").status_code == 403)
    check("работодатель не видит аналитику (403)", employer.get("/analytics").status_code == 403)

    search = {"age": 16, "search": "АвтоТест вакансия"}
    check("неодобренная вакансия не видна подросткам",
          len(anon.get("/vacancies", params=search).json()) == 0)

    # модератор создаётся напрямую в базе
    with get_connection() as conn:
        conn.execute("INSERT INTO users (name, role, email, password_hash, email_verified) "
                     "VALUES ('Тест Модератор', 'moderator', %s, %s, TRUE)",
                     ("autotest-mod@gmail.com", auth.hash_password("password123")))
    check("неверный пароль не пускает",
          moderator.post("/auth/login", json={"email": "autotest-mod@gmail.com", "password": "wrong-pass"}).status_code == 401)
    check("неизвестная почта не пускает",
          anon.post("/auth/login", json={"email": "autotest-nobody@gmail.com", "password": "password123"}).status_code == 401)
    check("модератор входит",
          moderator.post("/auth/login", json={"email": "autotest-mod@gmail.com", "password": "password123"}).status_code == 200)
    check("модератор видит вакансию в очереди",
          vid in [v["id"] for v in moderator.get("/moderation/pending").json()])
    r = moderator.post("/moderation/" + str(vid), json={"approve": True})
    check("модератор одобряет вакансию", r.status_code == 200 and r.json()["status"] == "approved")
    check("работодателю ушло письмо об одобрении", letter_sent(emp_mail, "опубликована"))

    # ---------- поиск, фильтры и возраст ----------
    check("одобренная вакансия видна 16-летнему", len(anon.get("/vacancies", params=search).json()) == 1)
    check("16+ вакансия не видна 14-летнему",
          len(anon.get("/vacancies", params={"age": 14, "search": "АвтоТест вакансия"}).json()) == 0)
    check("возраст 12 в поиске отклонён",
          anon.get("/vacancies", params={"age": 12}).status_code == 422)
    check("неизвестная сортировка отклонена",
          anon.get("/vacancies", params={"age": 16, "sort": "abc"}).status_code == 422)
    check("отрицательная оплата в фильтре отклонена",
          anon.get("/vacancies", params={"age": 16, "min_pay": -5}).status_code == 422)
    check("фильтр по своему городу находит",
          len(anon.get("/vacancies", params=changed(search, city="Астана")).json()) == 1)
    check("фильтр по чужому городу не находит",
          len(anon.get("/vacancies", params=changed(search, city="Алматы")).json()) == 0)
    check("фильтр по своей категории находит",
          len(anon.get("/vacancies", params=changed(search, category="other")).json()) == 1)
    check("фильтр по чужой категории не находит",
          len(anon.get("/vacancies", params=changed(search, category="cafe")).json()) == 0)
    check("фильтр по оплате: ниже оплаты находит",
          len(anon.get("/vacancies", params=changed(search, min_pay=2000)).json()) == 1)
    check("фильтр по оплате: выше оплаты не находит",
          len(anon.get("/vacancies", params=changed(search, min_pay=5000)).json()) == 0)
    check("страница вакансии открывается", anon.get("/vacancies/" + str(vid)).status_code == 200)
    check("несуществующая вакансия даёт 404", anon.get("/vacancies/99999999").status_code == 404)

    r = anon.get("/meta/filters")
    check("список городов и категорий отдаётся",
          r.status_code == 200 and "Астана" in r.json()["cities"] and "cafe" in r.json()["categories"])

    # ---------- отклики ----------
    check("без входа откликнуться нельзя (401)",
          anon.post("/applications", json={"vacancy_id": vid}).status_code == 401)
    check("работодатель не откликается (403)",
          employer.post("/applications", json={"vacancy_id": vid}).status_code == 403)
    r = teen.post("/applications", json={"vacancy_id": vid})
    check("подросток откликается", r.status_code == 201 and r.json()["status"] == "new")
    app_id = r.json()["id"]
    check("работодателю ушло письмо о новом отклике", letter_sent(emp_mail, "Новый отклик"))
    check("повторный отклик запрещён (409)",
          teen.post("/applications", json={"vacancy_id": vid}).status_code == 409)
    check("работодатель не видит кабинет подростка (403)",
          employer.get("/my/applications").status_code == 403)

    register(teen14, teen14_mail, "teen", "Тест Четырнадцать", age=14)
    check("14-летний не откликается на вакансию 16+ (404)",
          teen14.post("/applications", json={"vacancy_id": vid}).status_code == 404)

    # ---------- решение работодателя ----------
    check("работодатель видит отклик",
          app_id in [a["id"] for a in employer.get("/employer/applications").json()])
    check("работодатель видит свою вакансию",
          vid in [v["id"] for v in employer.get("/employer/vacancies").json()])

    register(other, "autotest-other@gmail.com", "employer", "Чужой Работодатель", company_name="Чужая")
    other.post("/auth/verify", json={"code": "123456"})
    check("чужой работодатель не видит отклик",
          app_id not in [a["id"] for a in other.get("/employer/applications").json()])
    check("чужой работодатель не видит чужую вакансию в своём списке",
          vid not in [v["id"] for v in other.get("/employer/vacancies").json()])
    check("чужой работодатель не меняет статус (404)",
          other.patch("/applications/" + str(app_id), json={"status": "accepted"}).status_code == 404)
    check("подросток не меняет статус отклика (403)",
          teen.patch("/applications/" + str(app_id), json={"status": "accepted"}).status_code == 403)
    check("неизвестный статус отклонён",
          employer.patch("/applications/" + str(app_id), json={"status": "abc"}).status_code == 422)
    r = employer.patch("/applications/" + str(app_id), json={"status": "accepted"})
    check("работодатель принимает отклик", r.status_code == 200 and r.json()["status"] == "accepted")
    check("подростку ушло письмо о решении", letter_sent(teen_mail, "принят"))
    check("менять решение по отклику нельзя (409)",
          employer.patch("/applications/" + str(app_id), json={"status": "rejected"}).status_code == 409)
    check("повторное решение не шлёт второе письмо", letters_count(teen_mail, "принят") == 1)
    mine = teen.get("/my/applications").json()
    check("подросток видит статус в кабинете, он не изменился",
          len(mine) == 1 and mine[0]["status"] == "accepted")

    # ---------- вакансия для 14+ и отклонение отклика ----------
    r = employer.post("/vacancies", json=changed(vacancy_body, title="АвтоТест 14", min_age=14))
    vid14 = r.json()["id"]
    moderator.post("/moderation/" + str(vid14), json={"approve": True})
    check("14+ вакансия видна 14-летнему",
          len(anon.get("/vacancies", params={"age": 14, "search": "АвтоТест 14"}).json()) == 1)
    r = teen14.post("/applications", json={"vacancy_id": vid14})
    check("14-летний откликается на вакансию 14+", r.status_code == 201)
    app14_id = r.json()["id"]
    r = employer.patch("/applications/" + str(app14_id), json={"status": "rejected"})
    check("работодатель отклоняет отклик", r.status_code == 200 and r.json()["status"] == "rejected")
    check("подростку ушло письмо об отказе", letter_sent(teen14_mail, "отклонён"))

    # ---------- отклонённая вакансия ----------
    r = employer.post("/vacancies", json=changed(vacancy_body, title="АвтоТест Отказ"))
    vid_bad = r.json()["id"]
    r = moderator.post("/moderation/" + str(vid_bad), json={"approve": False})
    check("модератор отклоняет вакансию", r.status_code == 200 and r.json()["status"] == "rejected")
    check("работодателю ушло письмо об отклонении вакансии", letter_sent(emp_mail, "отклонена"))
    check("отклонённая вакансия не видна подросткам",
          len(anon.get("/vacancies", params={"age": 16, "search": "АвтоТест Отказ"}).json()) == 0)
    check("на отклонённую вакансию откликнуться нельзя (404)",
          teen.post("/applications", json={"vacancy_id": vid_bad}).status_code == 404)

    # ---------- аналитика и выгрузки (только модератор) ----------
    r = moderator.get("/analytics")
    data = {}
    if r.status_code == 200:
        data = r.json()
    check("модератор видит аналитику", r.status_code == 200)
    check("в аналитике есть статусы и средняя оплата",
          "approved" in data.get("by_status", {}) and "average_pay" in data)
    for address in ("/export/vacancies", "/export/report", "/export/json"):
        check("без входа выгрузка закрыта (401): " + address, anon.get(address).status_code == 401)
        check("подросток не скачивает выгрузку (403): " + address, teen.get(address).status_code == 403)
        check("модератор скачивает выгрузку: " + address, moderator.get(address).status_code == 200)

    # ---------- удаление вакансии модератором ----------
    r = employer.post("/vacancies", json=changed(vacancy_body, title="АвтоТест Удаление"))
    vid_del = r.json()["id"]
    moderator.post("/moderation/" + str(vid_del), json={"approve": True})
    teen.post("/applications", json={"vacancy_id": vid_del})

    all_ids = [v["id"] for v in moderator.get("/moderation/all").json()]
    check("модератор видит все вакансии, в том числе одобренные", vid_del in all_ids and vid in all_ids)
    check("подросток не видит список всех вакансий (403)", teen.get("/moderation/all").status_code == 403)
    check("без входа удалить вакансию нельзя (401)",
          anon.delete("/moderation/" + str(vid_del)).status_code == 401)
    check("подросток не удаляет вакансию (403)",
          teen.delete("/moderation/" + str(vid_del)).status_code == 403)
    check("работодатель не удаляет вакансию (403)",
          employer.delete("/moderation/" + str(vid_del)).status_code == 403)
    check("модератор удаляет вакансию", moderator.delete("/moderation/" + str(vid_del)).status_code == 200)
    check("удалённая вакансия больше не открывается", anon.get("/vacancies/" + str(vid_del)).status_code == 404)
    check("повторное удаление даёт 404", moderator.delete("/moderation/" + str(vid_del)).status_code == 404)
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM applications WHERE vacancy_id = %s",
                           (vid_del,)).fetchone()
    check("отклики на удалённую вакансию тоже удалены", row["total"] == 0)

    # ---------- выход ----------
    teen.post("/auth/logout")
    check("после выхода кабинет закрыт (401)", teen.get("/auth/me").status_code == 401)
    check("подросток входит снова",
          teen.post("/auth/login", json={"email": teen_mail, "password": "password123"}).status_code == 200)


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
    sys.exit(1)