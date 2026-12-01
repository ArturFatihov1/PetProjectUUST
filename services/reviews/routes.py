"""Маршруты сервиса К5: отзывы и пересчёт рейтинга."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlmodel import Session, select

from services.reviews.database import get_session
from services.reviews.models import (
    ExecutorRating,
    RatingRead,
    Review,
    ReviewCreate,
    ReviewRead,
)
from shared.clients import ServiceCallError, audit, call, notify
from shared.clock import utcnow

router = APIRouter(tags=["reviews"])


async def _order(order_id: int) -> dict:
    try:
        return await call("orders", "GET", f"/orders/{order_id}")
    except ServiceCallError as exc:
        if exc.status_code == 404:
            raise HTTPException(status_code=404, detail="Заказ не найден")
        raise


def _recalculate(session: Session, executor_id: int) -> ExecutorRating:
    avg_rating, review_count = session.exec(
        select(func.avg(Review.rating), func.count())
        .select_from(Review)
        .where(Review.executor_id == executor_id)
    ).one()

    rating = session.get(ExecutorRating, executor_id)
    if not rating:
        rating = ExecutorRating(executor_id=executor_id)
    rating.avg_rating = round(float(avg_rating or 0.0), 2)
    rating.review_count = int(review_count or 0)
    rating.updated_at = utcnow()
    session.add(rating)
    session.commit()
    session.refresh(rating)
    return rating


@router.get("/health", summary="Проверка доступности сервиса")
def health(session: Session = Depends(get_session)) -> dict:
    reviews = session.exec(select(func.count()).select_from(Review)).one()
    return {"service": "reviews", "status": "ok", "reviews": reviews}


@router.post(
    "/reviews",
    response_model=ReviewRead,
    status_code=status.HTTP_201_CREATED,
    summary="UC-5. Оставить отзыв",
    description="Один отзыв на завершённый заказ, после сохранения рейтинг пересчитывается.",
)
async def create_review(
    body: ReviewCreate,
    session: Session = Depends(get_session),
) -> ReviewRead:
    order = await _order(body.order_id)
    if order["owner_id"] != body.author_id:
        raise HTTPException(status_code=403, detail="Отзыв оставляет владелец заказа")
    if order["status"] != "completed":
        raise HTTPException(status_code=409, detail="Отзыв доступен после завершения заказа")
    if not order.get("executor_id"):
        raise HTTPException(status_code=409, detail="У заказа не указан исполнитель")

    duplicate = session.exec(select(Review).where(Review.order_id == body.order_id)).first()
    if duplicate:
        raise HTTPException(status_code=409, detail="Отзыв по заказу уже оставлен")

    review = Review(
        order_id=body.order_id,
        author_id=body.author_id,
        executor_id=order["executor_id"],
        rating=body.rating,
        text=body.text,
    )
    session.add(review)
    session.commit()
    session.refresh(review)
    rating = _recalculate(session, review.executor_id)

    await notify(
        review.executor_id,
        "Новый отзыв",
        f"Получена оценка {review.rating} по заказу №{order['number']}.",
    )
    await audit(
        review.author_id,
        "review",
        review.id,
        f"Отзыв по заказу №{order['number']}, рейтинг {rating.avg_rating}",
    )
    return ReviewRead.model_validate(review, from_attributes=True)


@router.get(
    "/reviews",
    response_model=list[ReviewRead],
    summary="Список отзывов",
)
def list_reviews(
    executor_id: int | None = None,
    order_id: int | None = None,
    author_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[ReviewRead]:
    statement = select(Review)
    if executor_id:
        statement = statement.where(Review.executor_id == executor_id)
    if order_id:
        statement = statement.where(Review.order_id == order_id)
    if author_id:
        statement = statement.where(Review.author_id == author_id)
    items = session.exec(statement.order_by(Review.id.desc())).all()
    return [ReviewRead.model_validate(item, from_attributes=True) for item in items]


@router.get(
    "/ratings",
    response_model=list[RatingRead],
    summary="Рейтинги исполнителей",
)
def list_ratings(session: Session = Depends(get_session)) -> list[RatingRead]:
    items = session.exec(select(ExecutorRating).order_by(ExecutorRating.executor_id)).all()
    return [RatingRead.model_validate(item, from_attributes=True) for item in items]


@router.get(
    "/ratings/{executor_id}",
    response_model=RatingRead,
    summary="Рейтинг исполнителя",
)
def get_rating(executor_id: int, session: Session = Depends(get_session)) -> RatingRead:
    rating = session.get(ExecutorRating, executor_id)
    if not rating:
        raise HTTPException(status_code=404, detail="Отзывов об исполнителе пока нет")
    return RatingRead.model_validate(rating, from_attributes=True)
