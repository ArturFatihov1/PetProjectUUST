"""Маршруты сервиса К1: регистрация, питомцы, верификация, модерация."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlmodel import Session, select

from services.identity.database import get_session
from services.identity.models import (
    AuthSession,
    EmailConfirm,
    LoginResponse,
    ModerationAction,
    ModerationCreate,
    ModerationRead,
    Pet,
    PetCreate,
    PetRead,
    User,
    UserCreate,
    UserLogin,
    UserRead,
    VerificationCreate,
    VerificationDecision,
    VerificationRead,
    VerificationRequest,
    VerificationStatusRead,
)
from shared.clients import audit, notify
from shared.clock import utcnow
from shared.security import (
    TOKEN_TTL_DAYS,
    hash_password,
    hash_token,
    new_session_token,
    verify_password,
)

router = APIRouter(tags=["identity"])

DEMO_EMAIL_CODE = "1234"


def _user_or_404(session: Session, user_id: int) -> User:
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return user


def _as_utc(value: datetime) -> datetime:
    """SQLite возвращает время без часового пояса, сравниваем в UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _bearer_token(authorization: str | None) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется авторизация",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token.strip()


def _user_by_token(session: Session, token: str) -> User:
    auth_session = session.exec(
        select(AuthSession).where(AuthSession.token_hash == hash_token(token))
    ).first()
    if (
        not auth_session
        or auth_session.revoked_at is not None
        or _as_utc(auth_session.expires_at) <= utcnow()
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Сессия недействительна или истекла",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = session.get(User, auth_session.user_id)
    if not user:
        raise HTTPException(status_code=401, detail="Пользователь сессии не найден")
    if user.status == "blocked":
        raise HTTPException(status_code=403, detail="Учётная запись заблокирована")
    return user


def _require_admin(session: Session, admin_id: int) -> User:
    admin = _user_or_404(session, admin_id)
    if admin.role != "admin":
        raise HTTPException(status_code=403, detail="Требуются права администратора")
    return admin


@router.get("/health", summary="Проверка доступности сервиса")
def health(session: Session = Depends(get_session)) -> dict:
    users = session.exec(select(func.count()).select_from(User)).one()
    return {"service": "identity", "status": "ok", "users": users}


@router.post(
    "/users",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-4. Зарегистрироваться",
    description="Создаёт учётную запись владельца или исполнителя и отправляет код подтверждения.",
)
async def register_user(
    body: UserCreate,
    session: Session = Depends(get_session),
) -> UserRead:
    email = str(body.email).strip().lower()
    existing = session.exec(select(User).where(User.email == email)).first()
    if existing:
        raise HTTPException(status_code=409, detail="Почтовый адрес уже занят")

    user = User(
        email=email,
        password_hash=hash_password(body.password),
        role=body.role,
        full_name=body.full_name,
        city=body.city,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    await notify(
        user.id,
        "Подтверждение почты",
        f"Код подтверждения: {DEMO_EMAIL_CODE}. Демонстрационный режим PetCare.",
    )
    await audit(user.id, "user", user.id, f"Зарегистрирован пользователь {user.email}")
    return UserRead.model_validate(user, from_attributes=True)


@router.post(
    "/users/{user_id}/confirm-email",
    response_model=UserRead,
    summary="UC-4. Подтвердить почту",
    description="Проверяет код из четырёх цифр. В демонстрационной версии код 1234.",
)
def confirm_email(
    user_id: int,
    body: EmailConfirm,
    session: Session = Depends(get_session),
) -> UserRead:
    user = _user_or_404(session, user_id)
    if body.code != DEMO_EMAIL_CODE:
        raise HTTPException(status_code=400, detail="Неверный код подтверждения")
    user.email_confirmed = True
    session.add(user)
    session.commit()
    session.refresh(user)
    return UserRead.model_validate(user, from_attributes=True)


@router.post(
    "/auth/login",
    response_model=LoginResponse,
    summary="UC-4. Войти в систему",
    description=(
        "Проверяет почту и пароль, создаёт серверную сессию и возвращает токен доступа. "
        "Одинаковый ответ для неизвестной почты и неверного пароля не раскрывает наличие аккаунта."
    ),
)
async def login(
    body: UserLogin,
    request: Request,
    session: Session = Depends(get_session),
) -> LoginResponse:
    email = str(body.email).strip().lower()
    user = session.exec(select(User).where(User.email == email)).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный адрес почты или пароль")
    if user.status == "blocked":
        raise HTTPException(status_code=403, detail="Учётная запись заблокирована")
    if not user.email_confirmed:
        raise HTTPException(status_code=403, detail="Почта не подтверждена")

    token = new_session_token()
    expires_at = utcnow() + timedelta(days=TOKEN_TTL_DAYS)
    session.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=expires_at,
            user_agent=request.headers.get("user-agent", "")[:300],
        )
    )
    session.commit()
    await audit(user.id, "auth_session", None, "Выполнен вход в систему")

    return LoginResponse(
        message="Вход выполнен",
        access_token=token,
        expires_at=expires_at,
        user=UserRead.model_validate(user, from_attributes=True),
    )


@router.get(
    "/auth/me",
    response_model=UserRead,
    summary="Текущий пользователь",
    description="Проверяет токен доступа и возвращает профиль активной сессии.",
)
def current_user(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> UserRead:
    user = _user_by_token(session, _bearer_token(authorization))
    return UserRead.model_validate(user, from_attributes=True)


@router.post(
    "/auth/logout",
    summary="Выйти из системы",
    description="Отзывает текущую серверную сессию. Повторный вызов безопасен.",
)
def logout(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> dict:
    token = _bearer_token(authorization)
    auth_session = session.exec(
        select(AuthSession).where(AuthSession.token_hash == hash_token(token))
    ).first()
    if auth_session and auth_session.revoked_at is None:
        auth_session.revoked_at = utcnow()
        session.add(auth_session)
        session.commit()
    return {"message": "Выход выполнен"}


@router.get(
    "/users",
    response_model=list[UserRead],
    summary="Список пользователей",
    description="Возвращает пользователей с фильтрами по роли и статусу.",
)
def list_users(
    role: str | None = Query(default=None),
    user_status: str | None = Query(default=None, alias="status"),
    session: Session = Depends(get_session),
) -> list[UserRead]:
    statement = select(User)
    if role:
        statement = statement.where(User.role == role)
    if user_status:
        statement = statement.where(User.status == user_status)
    users = session.exec(statement.order_by(User.id)).all()
    return [UserRead.model_validate(item, from_attributes=True) for item in users]


@router.get("/users/{user_id}", response_model=UserRead, summary="Профиль пользователя")
def get_user(user_id: int, session: Session = Depends(get_session)) -> UserRead:
    user = _user_or_404(session, user_id)
    return UserRead.model_validate(user, from_attributes=True)


@router.post(
    "/users/{user_id}/pets",
    response_model=PetRead,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить питомца",
)
def create_pet(
    user_id: int,
    body: PetCreate,
    session: Session = Depends(get_session),
) -> PetRead:
    user = _user_or_404(session, user_id)
    if user.role != "owner":
        raise HTTPException(status_code=409, detail="Питомец привязывается к владельцу")
    pet = Pet(owner_id=user_id, **body.model_dump())
    session.add(pet)
    session.commit()
    session.refresh(pet)
    return PetRead.model_validate(pet, from_attributes=True)


@router.get(
    "/users/{user_id}/pets",
    response_model=list[PetRead],
    summary="Питомцы владельца",
)
def list_pets(user_id: int, session: Session = Depends(get_session)) -> list[PetRead]:
    _user_or_404(session, user_id)
    pets = session.exec(select(Pet).where(Pet.owner_id == user_id).order_by(Pet.id)).all()
    return [PetRead.model_validate(item, from_attributes=True) for item in pets]


@router.post(
    "/verification",
    response_model=VerificationRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-9. Пройти верификацию",
    description="Создаёт заявку на проверку паспорта и сертификата исполнителя.",
)
async def submit_verification(
    body: VerificationCreate,
    session: Session = Depends(get_session),
) -> VerificationRead:
    executor = _user_or_404(session, body.executor_id)
    if executor.role != "executor":
        raise HTTPException(status_code=409, detail="Заявку подаёт исполнитель")

    pending = session.exec(
        select(VerificationRequest).where(
            VerificationRequest.executor_id == body.executor_id,
            VerificationRequest.status == "pending",
        )
    ).first()
    if pending:
        raise HTTPException(status_code=409, detail="Заявка уже находится на проверке")

    request = VerificationRequest(**body.model_dump())
    session.add(request)
    session.commit()
    session.refresh(request)

    await notify(
        executor.id,
        "Верификация",
        "Заявка на проверку документов принята и находится на проверке.",
    )
    await audit(executor.id, "verification_request", request.id, "Подана заявка на верификацию")
    return VerificationRead.model_validate(request, from_attributes=True)


@router.get(
    "/verification",
    response_model=list[VerificationRead],
    summary="Очередь заявок на верификацию",
)
def list_verification(
    request_status: str | None = Query(default=None, alias="status"),
    session: Session = Depends(get_session),
) -> list[VerificationRead]:
    statement = select(VerificationRequest)
    if request_status:
        statement = statement.where(VerificationRequest.status == request_status)
    requests = session.exec(statement.order_by(VerificationRequest.id)).all()
    return [VerificationRead.model_validate(item, from_attributes=True) for item in requests]


@router.get(
    "/verification/status/{executor_id}",
    response_model=VerificationStatusRead,
    summary="Статус верификации исполнителя",
)
def verification_status(
    executor_id: int,
    session: Session = Depends(get_session),
) -> VerificationStatusRead:
    request = session.exec(
        select(VerificationRequest)
        .where(VerificationRequest.executor_id == executor_id)
        .order_by(VerificationRequest.id.desc())
    ).first()
    if not request:
        return VerificationStatusRead(executor_id=executor_id, status="not_submitted")
    return VerificationStatusRead(
        executor_id=executor_id,
        status=request.status,
        request_id=request.id,
    )


@router.post(
    "/verification/{request_id}/decision",
    response_model=VerificationRead,
    summary="UC-16. Верифицировать исполнителя",
    description="Администратор подтверждает или отклоняет заявку с указанием причины.",
)
async def decide_verification(
    request_id: int,
    body: VerificationDecision,
    session: Session = Depends(get_session),
) -> VerificationRead:
    admin = _require_admin(session, body.admin_id)
    request = session.get(VerificationRequest, request_id)
    if not request:
        raise HTTPException(status_code=404, detail="Заявка не найдена")
    if request.status != "pending":
        raise HTTPException(status_code=409, detail="Заявка уже обработана")
    if body.status == "rejected" and not body.rejection_reason:
        raise HTTPException(status_code=422, detail="Укажите причину отклонения")

    request.status = body.status
    request.decided_at = utcnow()
    request.decided_by = admin.id
    request.rejection_reason = body.rejection_reason
    session.add(request)
    session.commit()
    session.refresh(request)

    await notify(
        request.executor_id,
        "Верификация",
        "Документы подтверждены." if body.status == "approved" else f"Заявка отклонена: {body.rejection_reason}",
    )
    await audit(admin.id, "verification_request", request.id, f"Решение по верификации: {body.status}")
    return VerificationRead.model_validate(request, from_attributes=True)


@router.post(
    "/moderation",
    response_model=ModerationRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-15. Блокировать пользователей",
    description="Администратор выносит предупреждение или блокирует учётную запись.",
)
async def moderate_user(
    body: ModerationCreate,
    session: Session = Depends(get_session),
) -> ModerationRead:
    admin = _require_admin(session, body.admin_id)
    user = _user_or_404(session, body.user_id)
    if user.role == "admin":
        raise HTTPException(status_code=409, detail="Учётная запись администратора защищена")

    action = ModerationAction(**body.model_dump())
    user.status = "warned" if body.action == "warning" else "blocked"
    session.add(action)
    session.add(user)
    session.commit()
    session.refresh(action)

    await notify(
        user.id,
        "Модерация",
        f"Мера: {body.action}. Причина: {body.reason}",
    )
    await audit(admin.id, "user", user.id, f"Мера модерации: {body.action}")
    return ModerationRead.model_validate(action, from_attributes=True)


@router.get(
    "/moderation",
    response_model=list[ModerationRead],
    summary="Журнал мер модерации",
)
def list_moderation(session: Session = Depends(get_session)) -> list[ModerationRead]:
    actions = session.exec(select(ModerationAction).order_by(ModerationAction.id)).all()
    return [ModerationRead.model_validate(item, from_attributes=True) for item in actions]
