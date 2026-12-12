from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from db import users
from web import auth
from web.schemas import RegisterRequest, LoginRequest, UserOut, VerifyRequest

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterRequest, request: Request, background: BackgroundTasks):
    user = users.create_user(body.name, body.email, auth.hash_password(body.password),
                             body.role, body.age, body.company_name)
    if user is None:
        raise HTTPException(status_code=409, detail="Этот email уже зарегистрирован")
    request.session["user_id"] = user["id"]
    # код сохраняется сразу, а письмо уходит в фоне
    code = auth.issue_code(user)
    background.add_task(auth.send_code_email, user, code)
    return user


@router.post("/verify", response_model=UserOut)
def verify(body: VerifyRequest, user=Depends(auth.current_user)):
    if user["email_verified"]:
        return user
    result = users.check_email_code(user["id"], auth.hash_code(user["id"], body.code))
    if result == "wrong":
        raise HTTPException(status_code=400, detail="Неверный код")
    if result == "expired":
        raise HTTPException(status_code=400,
                            detail="Код устарел, запросите новый")
    if result == "locked":
        raise HTTPException(status_code=429,
                            detail="Слишком много неверных попыток, запросите новый код")
    return users.get_user_by_id(user["id"])


@router.post("/resend")
def resend(background: BackgroundTasks, user=Depends(auth.current_user)):
    if user["email_verified"]:
        raise HTTPException(status_code=400, detail="Почта уже подтверждена")
    wait = users.code_cooldown(user["id"])
    if wait > 0:
        raise HTTPException(status_code=429,
                            detail="Новый код можно запросить через " + str(wait) + " сек.")
    code = auth.issue_code(user)
    background.add_task(auth.send_code_email, user, code)
    return {"detail": "Новый код отправлен"}


@router.post("/login", response_model=UserOut)
def login(body: LoginRequest, request: Request):
    user = users.get_user_by_email(body.email)
    if user is None or user["password_hash"] is None:
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    if not auth.check_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    request.session["user_id"] = user["id"]
    return user


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"detail": "Вы вышли из аккаунта"}


@router.get("/me", response_model=UserOut)
def me(user=Depends(auth.current_user)):
    return user