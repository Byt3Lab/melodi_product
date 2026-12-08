from __future__ import annotations

from typing import Any, Sequence

from sqlalchemy import delete as sqla_delete, func, or_, select

from modules.melodi_product.config import ProductConfig
from modules.melodi_product.models.product_model import (
    ProductCategoryModel,
    ProductModel,
    ProductPriceRuleModel,
    UnitOfMeasureModel,
)


class ProductRepository:
    def __init__(self, module: Any) -> None:
        self.module = module

    def _clamp_pagination(self, limit: int | None, offset: int | None) -> tuple[int, int]:
        lim = ProductConfig.DEFAULT_LIMIT if limit is None else max(1, min(int(limit), ProductConfig.MAX_LIMIT))
        off = 0 if offset is None else max(0, int(offset))
        return lim, off

    async def get_stats(self) -> dict[str, int]:
        async with self.module.app.db.get_session() as session:
            products = int((await session.execute(select(func.count(ProductModel.id)))).scalar() or 0)
            active = int(
                (await session.execute(select(func.count(ProductModel.id)).where(ProductModel.is_active.is_(True)))).scalar()
                or 0
            )
            categories = int((await session.execute(select(func.count(ProductCategoryModel.id)))).scalar() or 0)
            uoms = int((await session.execute(select(func.count(UnitOfMeasureModel.id)))).scalar() or 0)
            return {"products": products, "active_products": active, "categories": categories, "uoms": uoms}

    # ─── Categories ────────────────────────────────────────────────────────────

    async def list_categories(self, *, active_only: bool = False, limit: int | None = None, offset: int | None = None):
        lim, off = self._clamp_pagination(limit, offset)
        async with self.module.app.db.get_session() as session:
            stmt = select(ProductCategoryModel)
            if active_only:
                stmt = stmt.where(ProductCategoryModel.is_active.is_(True))
            total = int((await session.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
            rows = (await session.execute(stmt.order_by(ProductCategoryModel.name.asc()).limit(lim).offset(off))).scalars().all()
            return list(rows), total

    async def get_category(self, cat_id: int, session: Any = None) -> ProductCategoryModel | None:
        if session is not None:
            return (await session.execute(select(ProductCategoryModel).where(ProductCategoryModel.id == int(cat_id)))).scalar_one_or_none()
        async with self.module.app.db.get_session() as own:
            return (await own.execute(select(ProductCategoryModel).where(ProductCategoryModel.id == int(cat_id)))).scalar_one_or_none()

    async def get_category_by_code(self, code: str) -> ProductCategoryModel | None:
        async with self.module.app.db.get_session() as session:
            return (await session.execute(select(ProductCategoryModel).where(ProductCategoryModel.code == code.strip().upper()))).scalar_one_or_none()

    async def create_category(self, data: dict[str, Any]) -> ProductCategoryModel:
        async with self.module.app.db.get_session() as session:
            obj = ProductCategoryModel(**data)
            session.add(obj)
            await session.commit()
            await session.refresh(obj)
            return obj

    async def update_category(self, cat_id: int, data: dict[str, Any]) -> ProductCategoryModel | None:
        async with self.module.app.db.get_session() as session:
            obj = await self.get_category(cat_id, session=session)
            if not obj:
                return None
            for k, v in data.items():
                setattr(obj, k, v)
            await session.commit()
            await session.refresh(obj)
            return obj

    async def delete_category(self, cat_id: int, session: Any) -> None:
        await session.execute(sqla_delete(ProductCategoryModel).where(ProductCategoryModel.id == int(cat_id)))

    # ─── UoMs ──────────────────────────────────────────────────────────────────

    async def list_uoms(self, *, active_only: bool = False):
        async with self.module.app.db.get_session() as session:
            stmt = select(UnitOfMeasureModel)
            if active_only:
                stmt = stmt.where(UnitOfMeasureModel.is_active.is_(True))
            rows = (await session.execute(stmt.order_by(UnitOfMeasureModel.name.asc()))).scalars().all()
            return list(rows)

    async def get_uom_by_code(self, code: str) -> UnitOfMeasureModel | None:
        async with self.module.app.db.get_session() as session:
            return (await session.execute(select(UnitOfMeasureModel).where(UnitOfMeasureModel.code == code.strip().upper()))).scalar_one_or_none()

    async def create_uom(self, data: dict[str, Any]) -> UnitOfMeasureModel:
        async with self.module.app.db.get_session() as session:
            obj = UnitOfMeasureModel(**data)
            session.add(obj)
            await session.commit()
            await session.refresh(obj)
            return obj

    async def delete_uom(self, uom_id: int, session: Any) -> None:
        await session.execute(sqla_delete(UnitOfMeasureModel).where(UnitOfMeasureModel.id == int(uom_id)))

    # ─── Products ──────────────────────────────────────────────────────────────

    async def list_products(
        self,
        *,
        search: str | None = None,
        product_type: str | None = None,
        category_id: int | None = None,
        source_module: str | None = None,
        branch_id: str | None = None,
        active_only: bool = False,
        ids: Sequence[str] | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> tuple[list[ProductModel], int]:
        lim, off = self._clamp_pagination(limit, offset)
        async with self.module.app.db.get_session() as session:
            stmt = select(ProductModel)
            if active_only:
                stmt = stmt.where(ProductModel.is_active.is_(True))
            if product_type in ProductConfig.VALID_TYPES:
                stmt = stmt.where(ProductModel.product_type == product_type)
            if category_id is not None:
                stmt = stmt.where(ProductModel.category_id == int(category_id))
            if source_module:
                stmt = stmt.where(ProductModel.source_module == source_module.strip())
            if branch_id:
                stmt = stmt.where(ProductModel.branch_id == branch_id.strip())
            if ids:
                norm_ids = [str(i).strip() for i in ids if i]
                if norm_ids:
                    stmt = stmt.where(ProductModel.id.in_(norm_ids))
            if search:
                q = search.strip().lower()
                stmt = stmt.where(
                    or_(
                        func.lower(ProductModel.sku).contains(q),
                        func.lower(ProductModel.name).contains(q),
                        func.lower(func.coalesce(ProductModel.barcode, "")).contains(q),
                        func.lower(func.coalesce(ProductModel.source_reference, "")).contains(q),
                    )
                )

            total = int((await session.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0)
            rows = (
                await session.execute(stmt.order_by(ProductModel.name.asc()).limit(lim).offset(off))
            ).scalars().all()
            return list(rows), total

    async def get_product(self, product_id: str, session: Any = None) -> ProductModel | None:
        if session is not None:
            return (await session.execute(select(ProductModel).where(ProductModel.id == product_id))).scalar_one_or_none()
        async with self.module.app.db.get_session() as own:
            return (await own.execute(select(ProductModel).where(ProductModel.id == product_id))).scalar_one_or_none()

    async def get_product_by_sku(self, sku: str) -> ProductModel | None:
        async with self.module.app.db.get_session() as session:
            return (await session.execute(select(ProductModel).where(ProductModel.sku == sku.strip().upper()))).scalar_one_or_none()

    async def create_product(self, data: dict[str, Any]) -> ProductModel:
        async with self.module.app.db.get_session() as session:
            obj = ProductModel(**data)
            session.add(obj)
            await session.commit()
            await session.refresh(obj)
            return obj

    async def update_product(self, product_id: str, data: dict[str, Any]) -> ProductModel | None:
        async with self.module.app.db.get_session() as session:
            obj = await self.get_product(product_id, session=session)
            if not obj:
                return None
            for k, v in data.items():
                setattr(obj, k, v)
            await session.commit()
            await session.refresh(obj)
            return obj

    async def delete_product(self, product_id: str, session: Any) -> None:
        await session.execute(sqla_delete(ProductModel).where(ProductModel.id == product_id))

    async def add_price_rule(self, data: dict[str, Any]) -> ProductPriceRuleModel:
        async with self.module.app.db.get_session() as session:
            obj = ProductPriceRuleModel(**data)
            session.add(obj)
            await session.commit()
            await session.refresh(obj)
            return obj
