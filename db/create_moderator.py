import getpass

from db.connection import get_connection
from web.auth import hash_password


def main():
    email = input("Email модератора: ").strip().lower()
    password = getpass.getpass("Пароль (не короче 8 символов): ")
    if len(password) < 8:
        print("Пароль слишком короткий")
        return
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE role = 'moderator' ORDER BY id LIMIT 1").fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO users (name, role, email, password_hash, email_verified) "
                "VALUES ('Модератор', 'moderator', %s, %s, TRUE)",
                (email, hash_password(password)))
        else:
            conn.execute(
                "UPDATE users SET email = %s, password_hash = %s, email_verified = TRUE "
                "WHERE id = %s", (email, hash_password(password), row["id"]))
    print("Аккаунт модератора готов")


if __name__ == "__main__":
    main()