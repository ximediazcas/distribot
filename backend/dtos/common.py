import math
from typing import Generic, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PagedResponseDTO(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    per_page: int
    pages: int

    @classmethod
    def from_repo(
        cls,
        items: list,
        total: int,
        page: int,
        per_page: int,
    ) -> "PagedResponseDTO":
        pages = math.ceil(total / per_page) if per_page > 0 else 0
        return cls(items=items, total=total, page=page, per_page=per_page, pages=pages)

    model_config = {"arbitrary_types_allowed": True}


class ErrorDTO(BaseModel):
    code: str
    message: str
    detail: Optional[str] = None
