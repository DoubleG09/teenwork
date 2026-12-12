from db import repository
from web.auth import send_email, BASE_URL

CABINET = BASE_URL + "/#/cabinet"


def one_line(text):
    # убираем переносы строк, чтобы их нельзя было вставить в тему письма
    return " ".join(str(text).split())


def notify_new_application(application_id):
    info = repository.get_application_contacts(application_id)
    if info is None or not info["employer_email"]:
        return
    title = one_line(info["title"])
    text = ("Здравствуйте, " + one_line(info["employer_name"]) + "!\n\n"
            "На вашу вакансию «" + title + "» откликнулся(ась) "
            + one_line(info["teen_name"]) + ".\n"
            "Посмотреть отклик и принять решение можно в личном кабинете:\n" + CABINET)
    send_email(info["employer_email"], "Новый отклик: " + title, text)


def notify_application_status(application_id):
    info = repository.get_application_contacts(application_id)
    if info is None or not info["teen_email"]:
        return
    title = one_line(info["title"])
    if info["status"] == "accepted":
        result = "принят"
        extra = "Работодатель рассмотрел ваш отклик положительно."
    elif info["status"] == "rejected":
        result = "отклонён"
        extra = "Не расстраивайтесь, на сайте много других вакансий."
    else:
        return
    text = ("Здравствуйте, " + one_line(info["teen_name"]) + "!\n\n"
            "Ваш отклик на вакансию «" + title + "» " + result + ".\n" + extra + "\n\n"
            "Все отклики: " + CABINET)
    send_email(info["teen_email"], "Отклик " + result + ": " + title, text)


def notify_vacancy_status(vacancy_id):
    info = repository.get_vacancy_contacts(vacancy_id)
    if info is None or not info["employer_email"]:
        return
    title = one_line(info["title"])
    if info["status"] == "approved":
        result = "опубликована"
        extra = "Теперь её видят подростки и могут оставлять отклики."
    elif info["status"] == "rejected":
        result = "отклонена модератором"
        extra = "Проверьте описание и условия и создайте вакансию заново."
    else:
        return
    text = ("Здравствуйте, " + one_line(info["employer_name"]) + "!\n\n"
            "Ваша вакансия «" + title + "» " + result + ".\n" + extra + "\n\n"
            "Личный кабинет: " + CABINET)
    send_email(info["employer_email"], "Вакансия " + result + ": " + title, text)