import hashlib
import hmac
import os
import secrets
import smtplib
from email.message import EmailMessage

from fastapi import Depends, HTTPException, Request

from db import users

# на настоящем сервере ключ задают переменной окружения
SECRET_KEY = os.environ.get("TEENWORK_SECRET", "dev-secret-change-me")
BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8000")

SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")


# ---------- пароли ----------

def hash_password(password):
    # пароль в базе не хранится, только соль и хэш
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200000)
    return salt.hex() + ":" + digest.hex()


def check_password(password, stored):
    try:
        salt_hex, digest_hex = stored.split(":")
    except ValueError:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt_hex), 200000)
    return hmac.compare_digest(digest.hex(), digest_hex)


# ---------- код подтверждения почты ----------

def make_code():
    # 6 случайных цифр; secrets надёжнее обычного random
    return str(secrets.randbelow(1000000)).zfill(6)


def hash_code(user_id, code):
    # в базе хранится хэш кода, а не сам код
    text = SECRET_KEY + ":" + str(user_id) + ":" + code
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def issue_code(user):
    # создаёт код, сохраняет его хэш в базе и возвращает сам код для письма
    code = make_code()
    users.save_email_code(user["id"], hash_code(user["id"], code))
    return code


# ---------- письма ----------

def send_email(to, subject, text):
    if SMTP_HOST == "":
        # SMTP не настроен: показываем письмо в терминале
        print("\n=== ПИСЬМО (SMTP не настроен, оно не отправлено) ===")
        print("Кому:", to)
        print("Тема:", subject)
        print(text)
        print("=== конец письма ===\n")
        return True
    message = EmailMessage()
    message["From"] = SMTP_USER
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(message)
        return True
    except (smtplib.SMTPException, OSError) as error:
        print("Не удалось отправить письмо на", to, "-", error)
        return False


def send_code_email(user, code):
    text = ("Здравствуйте, " + user["name"] + "!\n\n"
            "Ваш код подтверждения в TeenWork:\n\n"
            "    " + code + "\n\n"
            "Код действует 10 минут. Введите его на сайте.\n"
            "Если вы не регистрировались, просто проигнорируйте это письмо.")
    send_email(user["email"], "Код подтверждения TeenWork: " + code, text)


# ---------- кто сейчас вошёл ----------

def current_user(request: Request):
    user_id = request.session.get("user_id")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Войдите в аккаунт")
    user = users.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Войдите в аккаунт")
    return user


def require_role(*roles):
    def checker(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(status_code=403,
                                detail="Это действие недоступно для вашей роли")
        return user
    return checker


teen_only = require_role("teen")
employer_only = require_role("employer")
moderator_only = require_role("moderator")


def verified_employer(user=Depends(employer_only)):
    if not user["email_verified"]:
        raise HTTPException(status_code=403,
                            detail="Подтвердите почту, чтобы публиковать вакансии")
    return user