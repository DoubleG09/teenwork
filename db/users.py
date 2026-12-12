import hmac

from psycopg import errors
from db.connection import get_connection

USER_COLUMNS = "id, name, age, role, email, password_hash, email_verified, company_name"


def create_user(name, email, password_hash, role, age=None, company_name=None):
    # возвращает пользователя или None, если такой email уже есть
    try:
        with get_connection() as conn:
            return conn.execute(
                "INSERT INTO users (name, email, password_hash, role, age, company_name) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING " + USER_COLUMNS,
                (name, email.lower(), password_hash, role, age, company_name)).fetchone()
    except errors.UniqueViolation:
        return None


def get_user_by_email(email):
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + USER_COLUMNS + " FROM users WHERE LOWER(email) = %s",
            (email.lower(),)).fetchone()


def get_user_by_id(user_id):
    with get_connection() as conn:
        return conn.execute(
            "SELECT " + USER_COLUMNS + " FROM users WHERE id = %s",
            (user_id,)).fetchone()


def set_email_verified(user_id):
    with get_connection() as conn:
        conn.execute("UPDATE users SET email_verified = TRUE WHERE id = %s", (user_id,))


# ---------- код подтверждения ----------

def save_email_code(user_id, code_hash):
    # время отправки ставит сама база (NOW()), попытки обнуляются
    with get_connection() as conn:
        conn.execute(
            "UPDATE users SET email_code_hash = %s, email_code_sent_at = NOW(), "
            "email_code_attempts = 0 WHERE id = %s", (code_hash, user_id))


def code_cooldown(user_id):
    # сколько секунд ждать до нового кода (0, если можно отправлять)
    with get_connection() as conn:
        row = conn.execute(
            "SELECT GREATEST(0, CEIL(60 - EXTRACT(EPOCH FROM (NOW() - email_code_sent_at)))) "
            "AS seconds_left FROM users WHERE id = %s AND email_code_sent_at IS NOT NULL",
            (user_id,)).fetchone()
    if row is None:
        return 0
    return int(row["seconds_left"])


def check_email_code(user_id, code_hash):
    # возвращает: "ok", "wrong", "expired" или "locked"
    with get_connection() as conn:
        row = conn.execute(
            "SELECT email_code_hash, email_code_attempts, "
            "(email_code_sent_at IS NOT NULL AND "
            " email_code_sent_at > NOW() - INTERVAL '10 minutes') AS fresh "
            "FROM users WHERE id = %s", (user_id,)).fetchone()
        if row is None or row["email_code_hash"] is None or not row["fresh"]:
            return "expired"
        if row["email_code_attempts"] >= 5:
            return "locked"
        if not hmac.compare_digest(row["email_code_hash"], code_hash):
            conn.execute(
                "UPDATE users SET email_code_attempts = email_code_attempts + 1 "
                "WHERE id = %s", (user_id,))
            return "wrong"
        conn.execute(
            "UPDATE users SET email_verified = TRUE, email_code_hash = NULL, "
            "email_code_attempts = 0 WHERE id = %s", (user_id,))
        return "ok"