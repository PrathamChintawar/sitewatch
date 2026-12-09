from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.ownership import (
    delete_mask_for_user,
    mask_for_user,
    masks_for_user,
    monitor_for_user,
    update_mask_for_user,
)
from app.api.pagination import (
    Pagination,
    apply_pagination,
    get_pagination,
    page_response,
)
from app.api.schemas import MaskCreate, MaskResponse, MaskUpdate, PageResponse
from app.core.database import get_db
from app.models import Mask, Monitor, User

router = APIRouter(
    prefix="/monitors/{monitor_id}/masks",
    tags=["masks"],
)


@router.get("", response_model=PageResponse[MaskResponse])
def list_masks(
    monitor_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: Annotated[Pagination, Depends(get_pagination)],
) -> dict[str, object]:
    _require_owned_monitor(db, current_user, monitor_id)
    statement = masks_for_user(current_user.id, monitor_id).order_by(Mask.id.asc())
    total = db.scalar(
        select(func.count())
        .select_from(Mask)
        .join(Monitor, Mask.monitor_id == Monitor.id)
        .where(
            Monitor.user_id == current_user.id,
            Monitor.id == monitor_id,
        )
    ) or 0
    items = db.scalars(apply_pagination(statement, page)).all()
    return page_response(items, total, page)


@router.post("", response_model=MaskResponse, status_code=status.HTTP_201_CREATED)
def create_mask(
    monitor_id: UUID,
    payload: MaskCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Mask:
    _require_owned_monitor(db, current_user, monitor_id)
    mask = Mask(
        monitor_id=monitor_id,
        selector=payload.selector,
        dom_path=payload.dom_path,
        source="user",
        active=payload.active,
        reason=payload.reason,
    )
    db.add(mask)
    db.commit()
    return mask


@router.get("/{mask_id}", response_model=MaskResponse)
def get_mask(
    monitor_id: UUID,
    mask_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Mask:
    return _get_owned_mask(db, current_user, monitor_id, mask_id)


@router.patch("/{mask_id}", response_model=MaskResponse)
def update_mask(
    monitor_id: UUID,
    mask_id: UUID,
    payload: MaskUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Mask:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one mask field must be provided",
        )

    mask = _get_owned_mask(db, current_user, monitor_id, mask_id)
    _require_user_mask(mask)
    if "selector" in updates:
        updates["dom_path"] = None
    elif "dom_path" in updates:
        updates["selector"] = None

    result = db.execute(
        update_mask_for_user(
            current_user.id,
            monitor_id,
            mask_id,
            updates,
        )
    )
    if result.rowcount == 0:
        db.rollback()
        mask = _get_owned_mask(db, current_user, monitor_id, mask_id)
        _require_user_mask(mask)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mask not found",
        )
    db.commit()
    updated_mask = db.scalar(
        mask_for_user(current_user.id, monitor_id, mask_id).execution_options(
            populate_existing=True
        )
    )
    if updated_mask is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mask not found",
        )
    return updated_mask


@router.delete("/{mask_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_mask(
    monitor_id: UUID,
    mask_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Response:
    mask = _get_owned_mask(db, current_user, monitor_id, mask_id)
    _require_user_mask(mask)
    result = db.execute(
        delete_mask_for_user(current_user.id, monitor_id, mask_id)
    )
    if result.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mask not found",
        )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _require_owned_monitor(db: Session, user: User, monitor_id: UUID) -> None:
    if db.scalar(monitor_for_user(user.id, monitor_id)) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Monitor not found",
        )


def _get_owned_mask(
    db: Session,
    user: User,
    monitor_id: UUID,
    mask_id: UUID,
) -> Mask:
    mask = db.scalar(mask_for_user(user.id, monitor_id, mask_id))
    if mask is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mask not found",
        )
    return mask


def _require_user_mask(mask: Mask) -> None:
    if mask.source != "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "auto_mask_read_only"},
        )
