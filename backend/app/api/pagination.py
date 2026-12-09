from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypeVar

from fastapi import Query
from sqlalchemy import Select

T = TypeVar("T")


@dataclass(frozen=True)
class Pagination:
    limit: int
    offset: int


def get_pagination(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> Pagination:
    return Pagination(limit=limit, offset=offset)


def apply_pagination(
    statement: Select[tuple[T]],
    page: Pagination,
) -> Select[tuple[T]]:
    return statement.limit(page.limit).offset(page.offset)


def page_response(
    items: Sequence[T],
    total: int,
    page: Pagination,
) -> dict[str, object]:
    return {
        "items": list(items),
        "total": total,
        "limit": page.limit,
        "offset": page.offset,
    }
