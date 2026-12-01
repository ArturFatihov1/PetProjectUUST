"""Репозиторий пользователей: доступ к коллекции users."""

from database.repositories.base import BaseRepository
from models.users import User


class UserRepository(BaseRepository[User]):
    """Операции чтения и записи для документов User."""

    def __init__(self) -> None:
        super().__init__(User)

    async def get_by_email(self, email: str) -> User | None:
        """Ищет пользователя по адресу электронной почты."""
        return await User.find_one(User.email == email)
