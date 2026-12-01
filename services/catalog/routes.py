"""Маршруты сервиса К2: справочники и предложения исполнителей."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlmodel import Session, select

from services.catalog.database import get_session
from services.catalog.models import (
    Category,
    CategoryCreate,
    CategoryRead,
    CategoryUpdate,
    ExecutorService,
    ExecutorServiceCreate,
    ExecutorServiceModerate,
    ExecutorServiceRead,
    ExecutorServiceUpdate,
    OfferRead,
    Service,
    ServiceCreate,
    ServiceRead,
    ServiceUpdate,
)
from shared.clients import audit, call, notify
from shared.clock import utcnow

router = APIRouter(tags=["catalog"])

ACTIVE_OFFER_LIMIT = 5


async def _identity_user(user_id: int) -> dict:
    return await call("identity", "GET", f"/users/{user_id}")


async def _require_admin(admin_id: int) -> dict:
    user = await _identity_user(admin_id)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Требуются права администратора")
    return user


async def _require_verified_executor(executor_id: int) -> dict:
    user = await _identity_user(executor_id)
    if user["role"] != "executor":
        raise HTTPException(status_code=409, detail="Услугу публикует исполнитель")
    verification = await call("identity", "GET", f"/verification/status/{executor_id}")
    if verification["status"] != "approved":
        raise HTTPException(status_code=409, detail="Исполнитель не прошёл верификацию")
    return user


def _offer(offer: ExecutorService, service: Service, category: Category) -> OfferRead:
    return OfferRead(
        id=offer.id,
        executor_id=offer.executor_id,
        service_id=offer.service_id,
        service_name=service.name,
        category_id=category.id,
        category_name=category.name,
        base_price=service.base_price,
        price=offer.price,
        description=offer.description,
        is_public=offer.is_public,
        status=offer.status,
    )


@router.get("/health", summary="Проверка доступности сервиса")
def health(session: Session = Depends(get_session)) -> dict:
    offers = session.exec(select(func.count()).select_from(ExecutorService)).one()
    return {"service": "catalog", "status": "ok", "offers": offers}


@router.get(
    "/catalog",
    response_model=list[OfferRead],
    summary="Витрина каталога",
    description="Публичные активные предложения с названием услуги и категории.",
)
def catalog(session: Session = Depends(get_session)) -> list[OfferRead]:
    offers = session.exec(
        select(ExecutorService).where(
            ExecutorService.status == "active",
            ExecutorService.is_public == True,  # noqa: E712
        )
    ).all()
    services = {item.id: item for item in session.exec(select(Service)).all()}
    categories = {item.id: item for item in session.exec(select(Category)).all()}
    result = []
    for offer in offers:
        service = services.get(offer.service_id)
        if not service or service.status != "active":
            continue
        category = categories.get(service.category_id)
        if not category:
            continue
        result.append(_offer(offer, service, category))
    return result


@router.get(
    "/categories",
    response_model=list[CategoryRead],
    summary="UC-14. Справочник категорий",
)
def list_categories(
    category_status: str | None = Query(default=None, alias="status"),
    session: Session = Depends(get_session),
) -> list[CategoryRead]:
    statement = select(Category)
    if category_status:
        statement = statement.where(Category.status == category_status)
    items = session.exec(statement.order_by(Category.id)).all()
    return [CategoryRead.model_validate(item, from_attributes=True) for item in items]


@router.post(
    "/categories",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-14. Добавить категорию",
)
async def create_category(
    body: CategoryCreate,
    session: Session = Depends(get_session),
) -> CategoryRead:
    admin = await _require_admin(body.admin_id)
    duplicate = session.exec(select(Category).where(Category.name == body.name)).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="Категория уже существует")
    item = Category(name=body.name)
    session.add(item)
    session.commit()
    session.refresh(item)
    await audit(admin["id"], "category", item.id, f"Добавлена категория {item.name}")
    return CategoryRead.model_validate(item, from_attributes=True)


@router.patch(
    "/categories/{category_id}",
    response_model=CategoryRead,
    summary="UC-14. Изменить категорию",
)
async def update_category(
    category_id: int,
    body: CategoryUpdate,
    session: Session = Depends(get_session),
) -> CategoryRead:
    admin = await _require_admin(body.admin_id)
    item = session.get(Category, category_id)
    if not item:
        raise HTTPException(status_code=404, detail="Категория не найдена")
    data = body.model_dump(exclude_unset=True, exclude={"admin_id"})
    if data.get("name"):
        duplicate = session.exec(
            select(Category).where(Category.name == data["name"], Category.id != category_id)
        ).first()
        if duplicate:
            raise HTTPException(status_code=409, detail="Категория уже существует")
    for key, value in data.items():
        setattr(item, key, value)
    session.add(item)
    session.commit()
    session.refresh(item)
    await audit(admin["id"], "category", item.id, "Изменена категория")
    return CategoryRead.model_validate(item, from_attributes=True)


@router.get(
    "/services",
    response_model=list[ServiceRead],
    summary="UC-14. Справочник услуг",
)
def list_services(
    category_id: int | None = None,
    service_status: str | None = Query(default=None, alias="status"),
    session: Session = Depends(get_session),
) -> list[ServiceRead]:
    statement = select(Service)
    if category_id:
        statement = statement.where(Service.category_id == category_id)
    if service_status:
        statement = statement.where(Service.status == service_status)
    items = session.exec(statement.order_by(Service.id)).all()
    return [ServiceRead.model_validate(item, from_attributes=True) for item in items]


@router.post(
    "/services",
    response_model=ServiceRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-14. Добавить услугу",
)
async def create_service(
    body: ServiceCreate,
    session: Session = Depends(get_session),
) -> ServiceRead:
    admin = await _require_admin(body.admin_id)
    category = session.get(Category, body.category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Категория не найдена")
    duplicate = session.exec(
        select(Service).where(
            Service.name == body.name,
            Service.category_id == body.category_id,
        )
    ).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="Услуга уже существует в категории")
    item = Service(**body.model_dump(exclude={"admin_id"}))
    session.add(item)
    session.commit()
    session.refresh(item)
    await audit(admin["id"], "service", item.id, f"Добавлена услуга {item.name}")
    return ServiceRead.model_validate(item, from_attributes=True)


@router.patch(
    "/services/{service_id}",
    response_model=ServiceRead,
    summary="UC-14. Изменить услугу",
)
async def update_service(
    service_id: int,
    body: ServiceUpdate,
    session: Session = Depends(get_session),
) -> ServiceRead:
    admin = await _require_admin(body.admin_id)
    item = session.get(Service, service_id)
    if not item:
        raise HTTPException(status_code=404, detail="Услуга не найдена")
    data = body.model_dump(exclude_unset=True, exclude={"admin_id"})
    if data.get("category_id") and not session.get(Category, data["category_id"]):
        raise HTTPException(status_code=404, detail="Категория не найдена")
    for key, value in data.items():
        setattr(item, key, value)
    item.updated_at = utcnow()
    session.add(item)
    session.commit()
    session.refresh(item)
    await audit(admin["id"], "service", item.id, "Изменена услуга")
    return ServiceRead.model_validate(item, from_attributes=True)


@router.get(
    "/executor-services",
    response_model=list[ExecutorServiceRead],
    summary="UC-10. Услуги исполнителя",
)
def list_executor_services(
    executor_id: int | None = None,
    offer_status: str | None = Query(default=None, alias="status"),
    session: Session = Depends(get_session),
) -> list[ExecutorServiceRead]:
    statement = select(ExecutorService)
    if executor_id:
        statement = statement.where(ExecutorService.executor_id == executor_id)
    if offer_status:
        statement = statement.where(ExecutorService.status == offer_status)
    items = session.exec(statement.order_by(ExecutorService.id)).all()
    return [ExecutorServiceRead.model_validate(item, from_attributes=True) for item in items]


@router.get(
    "/executor-services/{offer_id}",
    response_model=OfferRead,
    summary="Карточка предложения исполнителя",
)
def get_executor_service(
    offer_id: int,
    session: Session = Depends(get_session),
) -> OfferRead:
    offer = session.get(ExecutorService, offer_id)
    if not offer:
        raise HTTPException(status_code=404, detail="Предложение не найдено")
    service = session.get(Service, offer.service_id)
    category = session.get(Category, service.category_id) if service else None
    if not service or not category:
        raise HTTPException(status_code=409, detail="Справочник услуги повреждён")
    return _offer(offer, service, category)


@router.post(
    "/executor-services",
    response_model=ExecutorServiceRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-10. Добавить услугу исполнителя",
    description="Проверяет верификацию, лимит пяти активных услуг и минимальную цену 50 рублей.",
)
async def create_executor_service(
    body: ExecutorServiceCreate,
    session: Session = Depends(get_session),
) -> ExecutorServiceRead:
    executor = await _require_verified_executor(body.executor_id)
    service = session.get(Service, body.service_id)
    if not service or service.status != "active":
        raise HTTPException(status_code=409, detail="Услуга недоступна для публикации")

    duplicate = session.exec(
        select(ExecutorService).where(
            ExecutorService.executor_id == body.executor_id,
            ExecutorService.service_id == body.service_id,
            ExecutorService.status != "archive",
        )
    ).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="Услуга уже добавлена исполнителем")

    active_count = session.exec(
        select(func.count())
        .select_from(ExecutorService)
        .where(
            ExecutorService.executor_id == body.executor_id,
            ExecutorService.status == "active",
        )
    ).one()
    if active_count >= ACTIVE_OFFER_LIMIT:
        raise HTTPException(status_code=409, detail="Достигнут лимит пяти активных услуг")

    item = ExecutorService(**body.model_dump(), status="moderation")
    session.add(item)
    session.commit()
    session.refresh(item)

    await notify(
        executor["id"],
        "Модерация услуги",
        f"Услуга «{service.name}» отправлена на проверку цены.",
    )
    return ExecutorServiceRead.model_validate(item, from_attributes=True)


@router.patch(
    "/executor-services/{offer_id}",
    response_model=ExecutorServiceRead,
    summary="UC-10. Изменить услугу исполнителя",
)
async def update_executor_service(
    offer_id: int,
    body: ExecutorServiceUpdate,
    session: Session = Depends(get_session),
) -> ExecutorServiceRead:
    item = session.get(ExecutorService, offer_id)
    if not item:
        raise HTTPException(status_code=404, detail="Предложение не найдено")
    if item.executor_id != body.executor_id:
        raise HTTPException(status_code=403, detail="Предложение принадлежит другому исполнителю")

    data = body.model_dump(exclude_unset=True, exclude={"executor_id"})
    if "price" in data and data["price"] != item.price:
        item.status = "moderation"
    for key, value in data.items():
        setattr(item, key, value)
    item.updated_at = utcnow()
    session.add(item)
    session.commit()
    session.refresh(item)
    return ExecutorServiceRead.model_validate(item, from_attributes=True)


@router.post(
    "/executor-services/{offer_id}/moderate",
    response_model=ExecutorServiceRead,
    summary="UC-10. Модерация цены услуги",
)
async def moderate_executor_service(
    offer_id: int,
    body: ExecutorServiceModerate,
    session: Session = Depends(get_session),
) -> ExecutorServiceRead:
    admin = await _require_admin(body.admin_id)
    item = session.get(ExecutorService, offer_id)
    if not item:
        raise HTTPException(status_code=404, detail="Предложение не найдено")
    item.status = body.status
    item.updated_at = utcnow()
    session.add(item)
    session.commit()
    session.refresh(item)
    await notify(
        item.executor_id,
        "Модерация услуги",
        f"Статус предложения: {body.status}.",
    )
    await audit(admin["id"], "executor_service", item.id, f"Модерация: {body.status}")
    return ExecutorServiceRead.model_validate(item, from_attributes=True)
