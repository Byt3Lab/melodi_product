from __future__ import annotations

from typing import Any, List, Optional, TypedDict


class ListProductsPayload(TypedDict, total=False):
    search: str
    product_type: str
    category_id: int
    source_module: str
    branch_id: str
    active_only: bool
    ids: List[str]
    limit: int
    offset: int


class ResolvePricePayload(TypedDict, total=False):
    product_id: str
    quantity: float | str
    branch_id: str


class BeforeDeleteFilterPayload(TypedDict, total=False):
    entity: Any
    entity_id: Any
    session: Any
    allowed: bool
    reason: Optional[str]
