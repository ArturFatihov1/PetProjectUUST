"""Базовый репозиторий с типовыми операциями над документом Beanie."""

from typing import Any, Generic, Type, TypeVar

from beanie import Document, PydanticObjectId

DocumentType = TypeVar("DocumentType", bound=Document)


class BaseRepository(Generic[DocumentType]):
    """Обёртка над коллекцией: чтение, создание, изменение и удаление."""

    def __init__(self, model: Type[DocumentType]) -> None:
        self.model = model

    async def get(self, document_id: PydanticObjectId) -> DocumentType | None:
        """Возвращает документ по идентификатору или None."""
        return await self.model.get(document_id)

    async def list(self, skip: int = 0, limit: int = 100) -> list[DocumentType]:
        """Возвращает страницу документов."""
        return await self.model.find_all().skip(skip).limit(limit).to_list()

    async def count(self) -> int:
        """Возвращает общее число документов в коллекции."""
        return await self.model.find_all().count()

    async def create(self, document: DocumentType) -> DocumentType:
        """Сохраняет новый документ."""
        return await document.create()

    async def update(
        self,
        document: DocumentType,
        changes: dict[str, Any],
    ) -> DocumentType:
        """Применяет частичные изменения и возвращает обновлённый документ."""
        if changes:
            await document.update({"$set": changes})
        updated = await self.get(document.id)
        return updated or document

    async def delete(self, document: DocumentType) -> None:
        """Удаляет документ из коллекции."""
        await document.delete()
