# TeenWork

Сервис подработок для подростков 14–17 лет. Учебный проект (24 ноября – 18 декабря 2026).

Подросток видит вакансии, подходящие по возрасту (14+ или 16+), ищет их и откликается. Работодатель публикует вакансии и принимает или отклоняет отклики. Модератор проверяет вакансии перед публикацией.

## Роли

| Роль | Что может |
|---|---|
| Подросток | смотреть вакансии по своему возрасту, искать и фильтровать, откликаться, видеть статусы откликов |
| Работодатель | публиковать вакансии (после подтверждения почты), видеть отклики, принимать и отклонять их |
| Модератор | одобрять и отклонять вакансии, удалять вакансии, смотреть аналитику, скачивать CSV и JSON |

## Технологии

- Python 3.13, FastAPI, pydantic (проверка входных данных)
- PostgreSQL (библиотека psycopg)
- Сайт на чистом HTML, CSS и JavaScript без фреймворков
- Обмен данными: JSON и CSV
- Аналитика на `map`, `filter`, `reduce`, `lambda`

## Структура проекта

```
console/     консольная версия (меню трёх ролей), данные в JSON, без аккаунтов
analytics/   статистика на map / filter / reduce / lambda
exchange/    сохранение и загрузка JSON и CSV
db/          подключение, схема, миграции, запросы, синхронизация с JSON/CSV, демо-данные
web/         сайт: FastAPI (main.py, auth.py, schemas.py, notify.py) и static/ (index.html, style.css, app.js)
docs/        описание сущностей базы данных
check.py, check_api.py, run_all.py   автоматические проверки
```

## Установка (Windows, PowerShell)

Нужны Python 3.13 и PostgreSQL (удобно вместе с pgAdmin).

```powershell
git clone https://github.com/DoubleG09/teenwork.git
cd teenwork
python -m venv venv
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
venv\Scripts\activate
pip install -r requirements.txt
```

`Set-ExecutionPolicy` нужно выполнить один раз, чтобы PowerShell разрешил запускать `venv\Scripts\activate` и `.ps1`-файлы.

## База данных

1. В pgAdmin создайте пустую базу `teenwork`. Подключение настроено в `db/connection.py`: `localhost`, порт 5432, пользователь `postgres`.
2. Пароль PostgreSQL в коде не хранится. Он берётся из переменной окружения `TEENWORK_DB_PASSWORD`. Скрипт `env.ps1` спрашивает пароль и задаёт эту переменную.
3. Создайте таблицы и демо-данные (по порядку):

```powershell
. .\env.ps1
python -m db.init_db
python -m db.migrate db\migration_auth.sql
python -m db.migrate db\migration_vacancies.sql
python -m db.migrate db\migration_codes.sql
python -m db.create_moderator
python -m db.seed_demo
```

- `init_db` удаляет таблицы и создаёт их заново. Не запускайте его на базе с нужными данными.
- Миграции добавляют аккаунты (почта, пароль), описание и категории вакансий, коды подтверждения.
- `create_moderator` спросит почту и пароль модератора (не короче 8 символов).
- `seed_demo` добавляет 9 демо-вакансий (необязательно).

Описание таблиц: `docs/db_entities.md`.

## Переменные окружения

| Переменная | Зачем | Обязательна |
|---|---|---|
| `TEENWORK_DB_PASSWORD` | пароль PostgreSQL | да |
| `TEENWORK_SECRET` | ключ подписи сессий и кодов (на настоящем сервере задать свой) | нет, есть значение для разработки |
| `BASE_URL` | адрес сайта для ссылок в письмах | нет, по умолчанию `http://127.0.0.1:8000` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | настоящая отправка писем | нет |

Если `SMTP_HOST` не задан, письма и коды подтверждения печатаются в терминале сервера. Для Gmail используйте порт 587 и пароль приложения (не обычный пароль от аккаунта):

```powershell
$env:SMTP_HOST = "smtp.gmail.com"
$env:SMTP_PORT = "587"
$env:SMTP_USER = "ваша_почта@gmail.com"
$env:SMTP_PASSWORD = "пароль_приложения"
```

Свой файл `start.ps1` с этими строками удобно держать рядом с проектом: он добавлен в `.gitignore` и в Git не попадает.

## Запуск

Все команды выполняются из корня проекта (так находятся папки `web/static` и `data`).

Сайт:

```powershell
venv\Scripts\activate
. .\env.ps1
python -m uvicorn web.main:app --reload
```

Адреса: http://127.0.0.1:8000/ (сайт) и http://127.0.0.1:8000/docs (документация API).

Консольная версия (работает на JSON, без аккаунтов):

```powershell
python -m console.main
```

## Автоматические проверки

```powershell
. .\env.ps1
python run_all.py
```

`run_all.py` запускает три набора проверок и показывает итог (сейчас 127 проверок):

- `check.py`: консольная часть, аналитика, JSON и CSV
- `python -m db.test_db`: ограничения базы данных (CHECK, FOREIGN KEY, UNIQUE)
- `check_api.py`: сайт и API от имени подростка, работодателя и модератора, включая запрещённые действия

Тесты API создают тестовые записи (почты `autotest-...`) и сами их удаляют. Письма в тестах не отправляются, выгрузки пишутся в `data/test_api*`.

## Как устроена защита

1. **pydantic** проверяет входные данные: возраст подростка 14–17, оплата и часы больше нуля, роль, код из 6 цифр, фильтры поиска.
2. **Роли** проверяет `web/auth.py`: нет входа даёт 401, не та роль даёт 403.
3. **База данных** защищает сама: CHECK, FOREIGN KEY, UNIQUE (например, один отклик на вакансию).

Пароль хранится как «соль:хэш» (PBKDF2). Вход держится на подписанной cookie-сессии на 7 дней. Код подтверждения почты: 6 цифр, в базе только хэш, действует 10 минут, 5 попыток, новый код не чаще раза в минуту. Решение по отклику можно принять один раз.

## Адреса API

| Кто | Адрес |
|---|---|
| Все | `GET /vacancies` (параметры: `age` 14–17, `search`, `city`, `category`, `min_pay`, `sort` = `new`, `pay` или `income`), `GET /vacancies/{id}`, `GET /meta/filters` |
| Аккаунты | `POST /auth/register`, `/auth/verify`, `/auth/resend`, `/auth/login`, `/auth/logout`, `GET /auth/me` |
| Подросток | `POST /applications`, `GET /my/applications` |
| Работодатель | `POST /vacancies`, `GET /employer/vacancies`, `GET /employer/applications`, `PATCH /applications/{id}` |
| Модератор | `GET /moderation/pending`, `GET /moderation/all`, `POST /moderation/{id}`, `DELETE /moderation/{id}`, `GET /analytics`, `GET /export/vacancies`, `/export/report`, `/export/json` |

## Обмен данными JSON и CSV

```powershell
python -m db.sync db_to_json      # база в data/teenwork.json
python -m db.sync json_to_db      # data/teenwork.json в базу
python -m db.sync db_to_csv       # вакансии из базы в CSV
python -m db.sync csv_to_db data\vacancies.csv
```

Консольная версия работает с `data/teenwork.json`. Мост между консолью и базой: `db/sync.py`.

## Известные ограничения

- Число попыток входа по паролю не ограничено (для кода подтверждения ограничение есть).
- Пароль PostgreSQL и ключ сессий для настоящего сервера нужно задавать переменными окружения.
- Консоль не знает про аккаунты, а у работодателя в консоли нет просмотра откликов (это есть на сайте).
- Демо-компании из `seed_demo` без почты, письма им не отправляются.

## Этапы проекта

1. Консоль и роли
2. Строки, списки, словари, поиск, сортировка
3. `map` / `filter` / `reduce` / JSON / CSV
4. PostgreSQL
5. Бэкенд FastAPI и CRUD
6. Веб-интерфейс
7. Тесты и исправления