from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.ownership import (
    change_event_for_user,
    rules_for_user,
    update_change_event_feedback_for_user,
)
from app.api.schemas import NotRelevantResponse
from app.core.database import get_db
from app.models import ChangeEvent, Rule, User

router = APIRouter(prefix="/change-events", tags=["change-events"])


@router.post(
    "/{event_id}/not-relevant",
    response_model=NotRelevantResponse,
    status_code=status.HTTP_201_CREATED,
)
def mark_event_not_relevant(
    event_id: UUID,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> NotRelevantResponse:
    event = db.scalar(
        change_event_for_user(
            current_user.id,
            event_id,
            for_update=True,
        )
    )
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Change event not found",
        )

    existing_rule = _existing_not_relevant_rule(
        db,
        current_user,
        event,
    )
    if event.user_feedback == "not_relevant" and existing_rule is not None:
        response.status_code = status.HTTP_200_OK
        return NotRelevantResponse(
            change_event=event,
            rule=existing_rule,
        )

    update_result = db.execute(
        update_change_event_feedback_for_user(
            current_user.id,
            event.id,
            event.monitor_id,
        )
    )
    if update_result.rowcount == 0:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Change event not found",
        )

    rule = Rule(
        monitor_id=event.monitor_id,
        type="ignore",
        config={
            "source": "not_relevant",
            "change_event_id": str(event.id),
        },
    )
    db.add(rule)
    db.commit()
    updated_event = db.scalar(
        change_event_for_user(current_user.id, event.id)
    )
    if updated_event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Change event not found",
        )
    return NotRelevantResponse(
        change_event=updated_event,
        rule=rule,
    )


def _existing_not_relevant_rule(
    db: Session,
    user: User,
    event: ChangeEvent,
) -> Rule | None:
    rules = db.scalars(
        rules_for_user(user.id, event.monitor_id).where(Rule.type == "ignore")
    ).all()
    return next(
        (
            rule
            for rule in rules
            if rule.config.get("source") == "not_relevant"
            and rule.config.get("change_event_id") == str(event.id)
        ),
        None,
    )
