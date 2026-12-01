"""Маршруты пользователей: регистрация и вход."""

from fastapi import APIRouter, status

from api.dependencies import UserServiceDep
from schemas.common import ErrorResponse, Message
from schemas.users import UserCreate, UserRead, UserRegistered, UserSignIn

router = APIRouter(prefix="/user", tags=["users"])


@router.post(
    "/signup",
    response_model=UserRegistered,
    status_code=status.HTTP_201_CREATED,
    summary="Зарегистрировать пользователя",
    responses={
        409: {"model": ErrorResponse, "description": "Email уже занят"},
        422: {"description": "Ошибка валидации тела запроса"},
    },
)
async def sign_user_up(payload: UserCreate, service: UserServiceDep) -> UserRegistered:
    """Создаёт пользователя с хешем пароля."""
    user = await service.register(payload)
    return UserRegistered(user=UserRead.from_document(user))


@router.post(
    "/signin",
    response_model=Message,
    summary="Войти в систему",
    responses={401: {"model": ErrorResponse, "description": "Неверные учётные данные"}},
)
async def sign_user_in(payload: UserSignIn, service: UserServiceDep) -> Message:
    """Проверяет email и пароль, не выдавая токен доступа."""
    await service.authenticate(payload)
    return Message(message="User signed in successfully.")
