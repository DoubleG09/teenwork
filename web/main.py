from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import OperationalError
from starlette.middleware.sessions import SessionMiddleware

from db import repository
from db.sync import db_to_json
from analytics.stats import (average_pay, average_income, best_paid,
                             count_by_status, applications_per_vacancy)
from exchange.io_json import FILE_NAME
from exchange.io_csv import export_vacancies, export_summary
from web import notify
from web.auth import (SECRET_KEY, teen_only, employer_only, verified_employer,
                      moderator_only)
from web.auth_routes import router as auth_router
from web.schemas import (VacancyCreate, VacancyOut, VacancyFull, CATEGORIES,
                         ApplicationRequest, ApplicationOut, ApplicationDetail,
                         ApplicationStatusUpdate, ModerationDecision, VacancyFilter)

app = FastAPI(title="TeenWork")

app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY,
                   max_age=7 * 24 * 3600, same_site="lax")
app.include_router(auth_router)


@app.exception_handler(OperationalError)
async def database_error(request, exc):
    return JSONResponse(status_code=503,
                        content={"detail": "База данных недоступна, попробуйте позже"})


app.mount("/static", StaticFiles(directory="web/static"), name="static")


@app.get("/")
def index():
    return FileResponse("web/static/index.html")


# ---------- открытые адреса (видят все) ----------

@app.get("/vacancies", response_model=list[VacancyFull])
def get_vacancies(params: Annotated[VacancyFilter, Query()]):
    return repository.search_vacancies(params.age, params.search, params.city,
                                       params.category, params.min_pay, params.sort)


@app.get("/vacancies/{vacancy_id}", response_model=VacancyFull)
def get_vacancy(vacancy_id: int):
    vacancy = repository.get_vacancy(vacancy_id)
    if vacancy is None:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    return vacancy


@app.get("/meta/filters")
def get_filters():
    return {"cities": repository.get_cities(), "categories": CATEGORIES}


# ---------- подросток ----------

@app.post("/applications", response_model=ApplicationOut, status_code=201)
def create_application(body: ApplicationRequest, background: BackgroundTasks,
                       user=Depends(teen_only)):
    vacancy = repository.get_vacancy(body.vacancy_id)
    if vacancy is None or vacancy["min_age"] > (user["age"] or 0):
        raise HTTPException(status_code=404, detail="Вакансия недоступна")
    application = repository.create_application_for_user(body.vacancy_id, user["id"])
    if application is None:
        raise HTTPException(status_code=409, detail="Вы уже откликались на эту вакансию")
    # письмо работодателю о новом отклике
    background.add_task(notify.notify_new_application, application["id"])
    return application


@app.get("/my/applications", response_model=list[ApplicationDetail])
def my_applications(user=Depends(teen_only)):
    return repository.get_applications_for_teen(user["id"])


# ---------- работодатель ----------

@app.post("/vacancies", response_model=VacancyOut, status_code=201)
def create_vacancy(body: VacancyCreate, user=Depends(verified_employer)):
    return repository.create_vacancy(body.title, body.min_age, body.pay_per_hour,
                                     body.hours, body.city, body.description,
                                     body.category, body.schedule, user["id"])


@app.get("/employer/vacancies", response_model=list[VacancyFull])
def employer_vacancies(user=Depends(employer_only)):
    return repository.get_employer_vacancies(user["id"])


@app.get("/employer/applications", response_model=list[ApplicationDetail])
def employer_applications(user=Depends(employer_only)):
    return repository.get_applications_for_employer(user["id"])


@app.patch("/applications/{application_id}", response_model=ApplicationOut)
def update_application(application_id: int, body: ApplicationStatusUpdate,
                       background: BackgroundTasks, user=Depends(employer_only)):
    application = repository.set_application_status_for_employer(
        application_id, body.status, user["id"])
    if application is None:
        # либо отклика нет (или он на чужую вакансию), либо решение уже принято
        existing = repository.get_application_for_employer(application_id, user["id"])
        if existing is None:
            raise HTTPException(status_code=404, detail="Отклик не найден")
        raise HTTPException(status_code=409,
                            detail="Решение по этому отклику уже принято")
    # письмо подростку о решении
    background.add_task(notify.notify_application_status, application["id"])
    return application


# ---------- модератор ----------

@app.get("/moderation/pending", response_model=list[VacancyFull])
def get_pending(user=Depends(moderator_only)):
    return repository.get_pending_full()


@app.post("/moderation/{vacancy_id}", response_model=VacancyOut)
def moderate(vacancy_id: int, body: ModerationDecision, background: BackgroundTasks,
             user=Depends(moderator_only)):
    status = "rejected"
    if body.approve:
        status = "approved"
    vacancy = repository.set_vacancy_status(vacancy_id, status)
    if vacancy is None:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    # письмо работодателю о решении модератора
    background.add_task(notify.notify_vacancy_status, vacancy["id"])
    return vacancy


@app.get("/moderation/all", response_model=list[VacancyFull])
def get_all_for_moderator(user=Depends(moderator_only)):
    # все вакансии любого статуса, чтобы модератор мог убрать лишние
    return repository.get_all_vacancies_full()


@app.delete("/moderation/{vacancy_id}")
def delete_vacancy(vacancy_id: int, user=Depends(moderator_only)):
    deleted = repository.delete_vacancy(vacancy_id)
    if deleted is None:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    return {"detail": "Вакансия удалена"}


@app.get("/analytics")
def analytics(user=Depends(moderator_only)):
    all_vacancies = repository.get_all_vacancies()
    approved = []
    for v in all_vacancies:
        if v["status"] == "approved":
            approved.append(v)
    top = best_paid(approved)
    best_title = None
    if top is not None:
        best_title = top["title"]
    return {
        "by_status": count_by_status(all_vacancies),
        "average_pay": average_pay(approved),
        "average_income": average_income(approved),
        "best_vacancy": best_title,
        "applications_per_vacancy": applications_per_vacancy(repository.get_applications()),
    }


@app.get("/export/vacancies")
def download_vacancies(user=Depends(moderator_only)):
    path = export_vacancies(repository.get_all_vacancies())
    return FileResponse(path, filename="vacancies.csv", media_type="text/csv")


@app.get("/export/report")
def download_report(user=Depends(moderator_only)):
    path = export_summary(repository.get_all_vacancies())
    return FileResponse(path, filename="report.csv", media_type="text/csv")


@app.get("/export/json")
def download_json(user=Depends(moderator_only)):
    db_to_json()
    return FileResponse(FILE_NAME, filename="teenwork.json",
                        media_type="application/json")