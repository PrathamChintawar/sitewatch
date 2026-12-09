from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.ownership import (
    delete_rule_for_user,
    monitor_for_user,
    rule_for_user,
    rules_for_user,
    update_rule_for_user,
)
from app.api.pagination import (
    Pagination,
    apply_pagination,
    get_pagination,
    page_response,
)
from app.api.schemas import PageResponse, RuleCreate, RuleResponse, RuleUpdate
from app.core.database import get_db
from app.models import Monitor, Rule, User

router = APIRouter(
    prefix="/monitors/{monitor_id}/rules",
    tags=["rules"],
)


@router.get("", response_model=PageResponse[RuleResponse])
def list_rules(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[Pagination, Depends(get_pagination)],
) -> dict[str, object]:
    _require_owned_monitor(db, current_user, monitor_id)
    statement = rules_for_user(current_user.id, monitor_id).order_by(Rule.id.asc())
    total = db.scalar(
        select(func.count())
        .select_from(Rule)
        .join(Monitor, Rule.monitor_id == Monitor.id)
        .where(
            Monitor.user_id == current_user.id,
            Monitor.id == monitor_id,
        )
    ) or 0
    items = db.scalars(apply_pagination(statement, page)).all()
    return page_response(items, total, page)


@router.post("", response_model=RuleResponse, status_code=status.HTTP_201_CREATED)
def create_rule(
    monitor_id: UUID,
    payload: RuleCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Rule:
    _require_owned_monitor(db, current_user, monitor_id)
    rule = Rule(
        monitor_id=monitor_id,
        type="trigger",
        config=payload.config.model_dump(mode="json", exclude_none=True),
    )
    db.add(rule)
    db.commit()
    return rule


@router.get("/{rule_id}", response_model=RuleResponse)
def get_rule(
    monitor_id: UUID,
    rule_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Rule:
    return _get_owned_rule(db, current_user, monitor_id, rule_id)


@router.patch("/{rule_id}", response_model=RuleResponse)
def update_rule(
    monitor_id: UUID,
    rule_id: UUID,
    payload: RuleUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Rule:
    rule = _get_owned_rule(db, current_user, monitor_id, rule_id)
    if rule.type != "trigger":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ignore_rule_read_only"},
        )

    result = db.execute(
        update_rule_for_user(
            current_user.id,
            monitor_id,
            rule_id,
            {
                "config": payload.config.model_dump(
                    mode="json",
                    exclude_none=True,
                )
            },
        )
    )
    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rule not found",
        )
    db.commit()
    updated_rule = db.scalar(
        rule_for_user(current_user.id, monitor_id, rule_id).execution_options(
            populate_existing=True
        )
    )
    if updated_rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rule not found",
        )
    return updated_rule


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    monitor_id: UUID,
    rule_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    _get_owned_rule(db, current_user, monitor_id, rule_id)
    result = db.execute(
        delete_rule_for_user(current_user.id, monitor_id, rule_id)
    )
    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rule not found",
        )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _require_owned_monitor(db: Session, user: User, monitor_id: UUID) -> None:
    if db.scalar(monitor_for_user(user.id, monitor_id)) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found",
        )


def _get_owned_rule(
    db: Session,
    user: User,
    monitor_id: UUID,
    rule_id: UUID,
) -> Rule:
    rule = db.scalar(rule_for_user(user.id, monitor_id, rule_id))
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rule not found",
        )
    return rule
