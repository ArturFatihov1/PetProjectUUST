"""Бизнес-логика регистрации и входа пользователей."""

from core.exceptions import ConflictError, UnauthorizedError
from core.security import hash_password, verify_password
from database.repositories.users import UserRepository
from models.users import User
from schemas.users import UserCreate, UserSignIn


class UserService:
    """Правила регистрации и проверки учётных данных."""

    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    async def register(self, payload: UserCreate) -> User:
        """Создаёт пользователя, если адрес ещё не занят."""
        email = str(payload.email).lower()
        if await self.repository.get_by_email(email) is not None:
            raise ConflictError("User with email provided exists already.")
        user = User(
            email=email,
            password_hash=hash_password(payload.password),
        )
        return await self.repository.create(user)

    async def authenticate(self, payload: UserSignIn) -> User:
        """Проверяет пару email и пароль, не раскрывая причину отказа."""
        email = str(payload.email).lower()
        user = await self.repository.get_by_email(email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password")
        return user
