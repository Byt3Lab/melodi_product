from contextlib import asynccontextmanager
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any, AsyncGenerator

from sqlalchemy import select, delete, update, or_, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from core.orm.model import text
from ..models.product_model import (
    BrandModel,
    ProductCategoryModel,
    UomCategoryModel,
    ProductUomModel,
    ProductTemplateTypeModel,
    ProductTemplateModel,
    ProductTemplateAttributeModel,
    ProductAttributeModel,
    ProductAttributeValueModel,
    ProductModel,
    ProductVariantAttributeValueModel,
    ProductPriceModel,
    ProductVolumePriceModel,
    PromotionModel,
    PromotionProductModel,
    PromotionCategoryModel,
)


class ProductRepository:
    """Repository centralisé pour la gestion asynchrone des données du catalogue produit."""

    def __init__(self, module):
        self.module = module

    def get_session(self) -> AsyncSession:
        return self.module.app.db.get_session()

    @asynccontextmanager
    async def _session_scope(self, session: Optional[AsyncSession] = None) -> AsyncGenerator[AsyncSession, None]:
        """Gère le cycle de vie de la session : utilise la session fournie (sans commit) ou en ouvre une nouvelle."""
        if session is not None:
            yield session
        else:
            async with self.get_session() as s:
                s.expire_on_commit = False
                yield s
                await s.commit()

    async def get_dashboard_stats(self, limit: int = 10) -> dict:
        """Agrège les statistiques du catalogue et l'activité récente en une seule session."""
        async with self.get_session() as session:
            session.expire_on_commit = False
            p_count = (await session.execute(select(func.count(ProductModel.id)))).scalar() or 0
            t_count = (await session.execute(select(func.count(ProductTemplateModel.id)))).scalar() or 0
            c_count = (await session.execute(select(func.count(ProductCategoryModel.id)))).scalar() or 0
            b_count = (await session.execute(select(func.count(BrandModel.id)))).scalar() or 0

            now = datetime.utcnow()
            promo_stmt = select(func.count(PromotionModel.id)).where(
                PromotionModel.is_active.is_(True),
                PromotionModel.start_date <= now,
                PromotionModel.end_date >= now,
            )
            promo_count = (await session.execute(promo_stmt)).scalar() or 0

            # Produits récents (5 derniers)
            recent_prod_stmt = (
                select(ProductModel)
                .options(selectinload(ProductModel.template))
                .order_by(ProductModel.created_at.desc())
                .limit(5)
            )
            recent_prods = list((await session.execute(recent_prod_stmt)).scalars().all())

        # Historique récent des prix (10 derniers)
        recent_history = await self.get_price_history(limit=limit)

        return {
            "counts": {
                "products": p_count,
                "templates": t_count,
                "categories": c_count,
                "brands": b_count,
                "promotions": promo_count,
                "active_promotions": promo_count,
            },
            "recent_history": [h.to_dict() for h in recent_history],
            "recent_products": [p.to_dict() for p in recent_prods],
        }

    # ── BRANDS ─────────────────────────────────────────────────────────────
    async def get_all_brands(self, active_only: bool = False) -> List[BrandModel]:
        async with self.get_session() as session:
            stmt = select(BrandModel).order_by(BrandModel.name)
            if active_only:
                stmt = stmt.where(BrandModel.is_active.is_(True))
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_brand_by_id(self, brand_id: str, session: Optional[AsyncSession] = None) -> Optional[BrandModel]:
        async with self._session_scope(session) as s:
            return await s.get(BrandModel, brand_id)

    async def create_brand(self, data: dict) -> BrandModel:
        async with self.get_session() as session:
            brand = BrandModel(
                id=data.get("id") or str(uuid.uuid4()),
                code=data.get("code") or None,
                name=data["name"],
                description=data.get("description"),
                logo_url=data.get("logo_url"),
                is_active=data.get("is_active", True),
                created_at=datetime.utcnow(),
            )
            session.add(brand)
            await session.commit()
            return brand

    async def update_brand(self, brand_id: str, data: dict) -> Optional[BrandModel]:
        async with self.get_session() as session:
            brand = await session.get(BrandModel, brand_id)
            if not brand:
                return None
            for key in ["code", "name", "description", "logo_url", "is_active"]:
                if key in data:
                    setattr(brand, key, data[key])
            await session.commit()
            return brand

    async def delete_brand(self, brand_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            brand = await s.get(BrandModel, brand_id)
            if not brand:
                return False
            await s.delete(brand)
            return True

    # ── CATEGORIES ─────────────────────────────────────────────────────────
    async def get_all_categories(self, active_only: bool = False) -> List[ProductCategoryModel]:
        async with self.get_session() as session:
            stmt = select(ProductCategoryModel).order_by(
                ProductCategoryModel.position, ProductCategoryModel.name
            )
            if active_only:
                stmt = stmt.where(ProductCategoryModel.is_active.is_(True))
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_category_by_id(self, category_id: str, session: Optional[AsyncSession] = None) -> Optional[ProductCategoryModel]:
        async with self._session_scope(session) as s:
            stmt = select(ProductCategoryModel).where(ProductCategoryModel.id == category_id)
            res = await s.execute(stmt)
            return res.scalar_one_or_none()

    async def create_category(self, data: dict) -> ProductCategoryModel:
        async with self.get_session() as session:
            cat = ProductCategoryModel(
                id=data.get("id") or str(uuid.uuid4()),
                code=data["code"],
                name=data["name"],
                description=data.get("description"),
                parent_id=data.get("parent_id") or None,
                translations=data.get("translations") or {},
                media=data.get("media") or [],
                position=int(data.get("position") or 0),
                is_active=data.get("is_active", True),
                created_at=datetime.utcnow(),
            )
            session.add(cat)
            await session.commit()
            return cat

    async def update_category(self, category_id: str, data: dict) -> Optional[ProductCategoryModel]:
        async with self.get_session() as session:
            cat = await session.get(ProductCategoryModel, category_id)
            if not cat:
                return None
            for key in ["code", "name", "description", "parent_id", "translations", "media", "position", "is_active"]:
                if key in data:
                    val = data[key]
                    if key == "parent_id" and val == category_id:
                        continue  # prevent self reference
                    setattr(cat, key, val)
            await session.commit()
            return cat

    async def delete_category(self, category_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            cat = await s.get(ProductCategoryModel, category_id)
            if not cat:
                return False
            await s.delete(cat)
            return True

    # ── UOM CATEGORIES & UOM ───────────────────────────────────────────────
    async def get_all_uom_categories(self) -> List[UomCategoryModel]:
        async with self.get_session() as session:
            session.expire_on_commit = False
            stmt = select(UomCategoryModel).options(selectinload(UomCategoryModel.uoms)).order_by(UomCategoryModel.name)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_uom_category_by_id(self, category_id: str, session: Optional[AsyncSession] = None) -> Optional[UomCategoryModel]:
        async with self._session_scope(session) as s:
            stmt = (
                select(UomCategoryModel)
                .options(selectinload(UomCategoryModel.uoms))
                .where(UomCategoryModel.id == category_id)
            )
            return (await s.execute(stmt)).scalar_one_or_none()

    async def update_uom_category(self, category_id: str, name: str, session: Optional[AsyncSession] = None) -> Optional[UomCategoryModel]:
        async with self._session_scope(session) as s:
            cat = await s.get(UomCategoryModel, category_id)
            if not cat:
                return None
            cat.name = name
            return cat

    async def delete_uom_category(self, category_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            cat = await s.get(UomCategoryModel, category_id)
            if not cat:
                return False
            await s.delete(cat)
            return True

    async def is_uom_in_use(self, uom_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            stmt = select(func.count(ProductTemplateModel.id)).where(ProductTemplateModel.uom_id == uom_id)
            count = (await s.execute(stmt)).scalar() or 0
            return count > 0

    async def create_uom_category(self, name: str, base_uom_id: Optional[str] = None, uom_ids: Optional[List[str]] = None) -> UomCategoryModel:
        async with self.get_session() as session:
            session.expire_on_commit = False
            cat_id = str(uuid.uuid4())
            cat = UomCategoryModel(id=cat_id, name=name)
            session.add(cat)
            await session.flush()

            if base_uom_id:
                base_uom = await session.get(ProductUomModel, base_uom_id)
                if base_uom:
                    base_uom.category_id = cat_id
                    base_uom.is_base_unit = True
                    base_uom.ratio_to_base = 1.0

            if uom_ids:
                for uid in uom_ids:
                    if uid and uid != base_uom_id:
                        u_obj = await session.get(ProductUomModel, uid)
                        if u_obj:
                            u_obj.category_id = cat_id

            await session.commit()
            return cat

    async def get_all_uom(self) -> List[ProductUomModel]:
        async with self.get_session() as session:
            session.expire_on_commit = False
            stmt = select(ProductUomModel).order_by(ProductUomModel.name)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_all_uoms(self) -> List[ProductUomModel]:
        return await self.get_all_uom()

    async def get_uom_by_id(self, uom_id: str, session: Optional[AsyncSession] = None) -> Optional[ProductUomModel]:
        async with self._session_scope(session) as s:
            stmt = select(ProductUomModel).where(ProductUomModel.id == uom_id)
            res = await s.execute(stmt)
            return res.scalar_one_or_none()

    async def create_uom(self, data: dict) -> ProductUomModel:
        async with self.get_session() as session:
            session.expire_on_commit = False
            # Calcul du ratio par rapport à une unité de référence existante si fournie
            ref_uom_id = data.get("reference_uom_id")
            uom_type = data.get("uom_type", "base")  # 'base', 'bigger', 'smaller'
            factor = float(data.get("conversion_factor") or 1.0)
            ratio = float(data.get("ratio_to_base") or 1.0)
            is_base = bool(data.get("is_base_unit", False))

            if ref_uom_id:
                ref_uom = await session.get(ProductUomModel, ref_uom_id)
                if ref_uom:
                    ref_ratio = float(ref_uom.ratio_to_base or 1.0)
                    if uom_type == "bigger":
                        ratio = ref_ratio * factor
                        is_base = False
                    elif uom_type == "smaller":
                        ratio = ref_ratio / factor if factor != 0 else ref_ratio
                        is_base = False
                    elif uom_type == "base":
                        ratio = 1.0
                        is_base = True
                    if not data.get("category_id"):
                        data["category_id"] = ref_uom.category_id

            cat_id = data.get("category_id") or None
            cat_name = data.get("category")
            if cat_id and not cat_name:
                cat_obj = await session.get(UomCategoryModel, cat_id)
                if cat_obj:
                    cat_name = cat_obj.name
            if not cat_name:
                cat_name = "Unité"

            uom = ProductUomModel(
                id=data.get("id") or str(uuid.uuid4()),
                name=data["name"],
                category=cat_name,
                category_id=cat_id,
                is_base_unit=is_base,
                ratio_to_base=ratio,
            )
            session.add(uom)
            await session.commit()
            return uom

    async def update_uom(self, uom_id: str, data: dict) -> Optional[ProductUomModel]:
        async with self.get_session() as session:
            uom = await session.get(ProductUomModel, uom_id)
            if not uom:
                return None

            ref_uom_id = data.get("reference_uom_id")
            if ref_uom_id:
                ref_uom = await session.get(ProductUomModel, ref_uom_id)
                if ref_uom:
                    uom_type = data.get("uom_type", "base")
                    factor = float(data.get("conversion_factor") or 1.0)
                    ref_ratio = float(ref_uom.ratio_to_base or 1.0)
                    if uom_type == "bigger":
                        data["ratio_to_base"] = ref_ratio * factor
                        data["is_base_unit"] = False
                    elif uom_type == "smaller":
                        data["ratio_to_base"] = ref_ratio / factor if factor != 0 else ref_ratio
                        data["is_base_unit"] = False
                    elif uom_type == "base":
                        data["ratio_to_base"] = 1.0
                        data["is_base_unit"] = True
                    if not data.get("category_id"):
                        data["category_id"] = ref_uom.category_id

            for key in ["name", "category", "category_id", "is_base_unit", "ratio_to_base"]:
                if key in data:
                    val = data[key]
                    if key == "ratio_to_base":
                        val = float(val or 1.0)
                    elif key == "is_base_unit":
                        val = bool(val)
                    setattr(uom, key, val)
            await session.commit()
            return uom

    async def delete_uom(self, uom_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            uom = await s.get(ProductUomModel, uom_id)
            if not uom:
                return False
            await s.delete(uom)
            return True

    # ── TEMPLATE TYPES (Synchronisés en BDD) ──────────────────────────────
    async def get_all_template_types(self) -> List[ProductTemplateTypeModel]:
        async with self.get_session() as session:
            stmt = select(ProductTemplateTypeModel).where(ProductTemplateTypeModel.is_active == True).order_by(ProductTemplateTypeModel.created_at)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_template_type_by_slug(self, slug: str) -> Optional[ProductTemplateTypeModel]:
        async with self.get_session() as session:
            stmt = select(ProductTemplateTypeModel).where(ProductTemplateTypeModel.slug == slug)
            res = await session.execute(stmt)
            return res.scalar_one_or_none()

    async def create_or_update_template_type(self, slug: str, name: str, description: str = None, module_name: str = "melodi_product") -> ProductTemplateTypeModel:
        async with self.get_session() as session:
            stmt = select(ProductTemplateTypeModel).where(ProductTemplateTypeModel.slug == slug)
            res = await session.execute(stmt)
            t_type = res.scalar_one_or_none()

            if t_type:
                t_type.name = name
                if description is not None:
                    t_type.description = description
                if module_name:
                    t_type.module_name = module_name
            else:
                t_type = ProductTemplateTypeModel(
                    id=str(uuid.uuid4()),
                    slug=slug,
                    name=name,
                    description=description,
                    module_name=module_name,
                    is_active=True,
                    created_at=datetime.utcnow()
                )
                session.add(t_type)

            await session.commit()
            return t_type

    # ── TEMPLATES ──────────────────────────────────────────────────────────
    async def get_all_templates(self, filters: dict = None) -> List[ProductTemplateModel]:
        async with self.get_session() as session:
            session.expire_on_commit = False
            stmt = select(ProductTemplateModel).order_by(ProductTemplateModel.name)
            if filters:
                if filters.get("category_id"):
                    stmt = stmt.where(ProductTemplateModel.category_id == filters["category_id"])
                if filters.get("brand_id"):
                    stmt = stmt.where(ProductTemplateModel.brand_id == filters["brand_id"])
                if filters.get("product_type"):
                    stmt = stmt.where(ProductTemplateModel.product_type == filters["product_type"])
                if filters.get("search"):
                    s = f"%{filters['search']}%"
                    stmt = stmt.where(ProductTemplateModel.name.ilike(s) | ProductTemplateModel.code.ilike(s))
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_template_by_id(self, template_id: str, session: Optional[AsyncSession] = None) -> Optional[ProductTemplateModel]:
        async with self._session_scope(session) as s:
            stmt = select(ProductTemplateModel).where(ProductTemplateModel.id == template_id)
            res = await s.execute(stmt)
            return res.scalar_one_or_none()

    async def create_template(self, data: dict, attribute_ids: list = None) -> ProductTemplateModel:
        async with self.get_session() as session:
            session.expire_on_commit = False
            tmpl_id = data.get("id") or str(uuid.uuid4())
            tmpl = ProductTemplateModel(
                id=tmpl_id,
                code=data.get("code") or None,
                name=data["name"],
                description=data.get("description"),
                product_type=data.get("product_type") or None,
                category_id=data.get("category_id") or None,
                brand_id=data.get("brand_id") or None,
                uom_id=data["uom_id"],
                translations=data.get("translations") or {},
                media=data.get("media") or [],
                is_active=data.get("is_active", True),
                created_at=datetime.utcnow(),
            )
            session.add(tmpl)
            await session.flush()

            if attribute_ids:
                for attr_id in attribute_ids:
                    session.add(ProductTemplateAttributeModel(template_id=tmpl_id, attribute_id=attr_id))

            await session.commit()
            return tmpl

    async def update_template(self, template_id: str, data: dict, attribute_ids: list = None) -> Optional[ProductTemplateModel]:
        async with self.get_session() as session:
            session.expire_on_commit = False
            tmpl = await session.get(ProductTemplateModel, template_id)
            if not tmpl:
                return None
            for key in ["code", "name", "description", "category_id", "brand_id", "uom_id", "translations", "media", "is_active"]:
                if key in data:
                    setattr(tmpl, key, data[key])

            # Immutabilité : product_type ne peut plus être modifié une fois attribué
            if not tmpl.product_type and "product_type" in data:
                tmpl.product_type = data["product_type"] or None

            if attribute_ids is not None:
                stmt_del = delete(ProductTemplateAttributeModel).where(ProductTemplateAttributeModel.template_id == template_id)
                await session.execute(stmt_del)
                for attr_id in attribute_ids:
                    session.add(ProductTemplateAttributeModel(template_id=template_id, attribute_id=attr_id))

            await session.commit()
            return tmpl

    async def delete_template(self, template_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            tmpl = await s.get(ProductTemplateModel, template_id)
            if not tmpl:
                return False
            await s.delete(tmpl)
            return True

    # ── ATTRIBUTES & VALUES ────────────────────────────────────────────────
    async def get_all_attributes(self) -> List[ProductAttributeModel]:
        async with self.get_session() as session:
            session.expire_on_commit = False
            stmt = select(ProductAttributeModel).options(selectinload(ProductAttributeModel.values)).order_by(ProductAttributeModel.name)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_attribute_by_id(self, attribute_id: str, session: Optional[AsyncSession] = None) -> Optional[ProductAttributeModel]:
        async with self._session_scope(session) as s:
            stmt = (
                select(ProductAttributeModel)
                .options(selectinload(ProductAttributeModel.values))
                .where(ProductAttributeModel.id == attribute_id)
            )
            return (await s.execute(stmt)).scalar_one_or_none()

    async def update_attribute(self, attribute_id: str, data: dict, session: Optional[AsyncSession] = None) -> Optional[ProductAttributeModel]:
        async with self._session_scope(session) as s:
            attr = await self.get_attribute_by_id(attribute_id, session=s)
            if not attr:
                return None
            if "name" in data:
                attr.name = data["name"]
            if "code" in data:
                attr.code = data["code"] or None
            return attr

    async def get_attribute_value_by_id(self, value_id: str, session: Optional[AsyncSession] = None) -> Optional[ProductAttributeValueModel]:
        async with self._session_scope(session) as s:
            return await s.get(ProductAttributeValueModel, value_id)

    async def delete_attribute_value(self, value_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            val = await s.get(ProductAttributeValueModel, value_id)
            if not val:
                return False
            await s.delete(val)
            return True

    async def create_attribute(self, name: str, code: str = None) -> ProductAttributeModel:
        async with self.get_session() as session:
            attr = ProductAttributeModel(
                id=str(uuid.uuid4()),
                code=code or None,
                name=name,
            )
            session.add(attr)
            await session.commit()
            return attr

    async def add_attribute_value(self, attribute_id: str, value: str) -> ProductAttributeValueModel:
        async with self.get_session() as session:
            val = ProductAttributeValueModel(
                id=str(uuid.uuid4()),
                attribute_id=attribute_id,
                value=value,
            )
            session.add(val)
            await session.commit()
            return val

    async def delete_attribute(self, attribute_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            attr = await s.get(ProductAttributeModel, attribute_id)
            if not attr:
                return False
            await s.delete(attr)
            return True

    # ── PRODUCTS / VARIANTS ────────────────────────────────────────────────
    async def get_all_products(self, filters: dict = None) -> List[ProductModel]:
        async with self.get_session() as session:
            session.expire_on_commit = False
            stmt = select(ProductModel).options(selectinload(ProductModel.template)).order_by(ProductModel.sku)
            if filters:
                if filters.get("template_id"):
                    stmt = stmt.where(ProductModel.template_id == filters["template_id"])
                if filters.get("search"):
                    s = f"%{filters['search']}%"
                    search_filter = ProductModel.sku.ilike(s) | ProductModel.template.has(ProductTemplateModel.name.ilike(s))
                    stmt = stmt.where(search_filter)
                if filters.get("active_only"):
                    stmt = stmt.where(ProductModel.is_active.is_(True))
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_products_paginated(
        self,
        filters: Optional[dict] = None,
        page: int = 1,
        per_page: int = 50,
    ) -> dict:
        """Retourne la liste paginée des produits avec le compte total et recherche sur SKU + Nom de modèle."""
        async with self.get_session() as session:
            session.expire_on_commit = False
            stmt = select(ProductModel).options(selectinload(ProductModel.template)).order_by(ProductModel.sku)
            count_stmt = select(func.count(ProductModel.id))

            if filters:
                if filters.get("template_id"):
                    stmt = stmt.where(ProductModel.template_id == filters["template_id"])
                    count_stmt = count_stmt.where(ProductModel.template_id == filters["template_id"])
                if filters.get("active_only"):
                    stmt = stmt.where(ProductModel.is_active.is_(True))
                    count_stmt = count_stmt.where(ProductModel.is_active.is_(True))
                if filters.get("search"):
                    s = f"%{filters['search']}%"
                    search_filter = ProductModel.sku.ilike(s) | ProductModel.template.has(ProductTemplateModel.name.ilike(s))
                    stmt = stmt.where(search_filter)
                    count_stmt = count_stmt.where(search_filter)

            total = (await session.execute(count_stmt)).scalar() or 0
            page = max(1, int(page or 1))
            per_page = min(100, max(1, int(per_page or 50)))
            offset = (page - 1) * per_page
            stmt = stmt.offset(offset).limit(per_page)
            items = list((await session.execute(stmt)).scalars().all())

            return {
                "items": [item.to_dict() for item in items],
                "total": total,
                "page": page,
                "per_page": per_page,
            }

    async def get_product_by_id(self, product_id: str, session: Optional[AsyncSession] = None) -> Optional[ProductModel]:
        async with self._session_scope(session) as s:
            stmt = (
                select(ProductModel)
                .options(
                    selectinload(ProductModel.template),
                    selectinload(ProductModel.variant_attribute_values),
                )
                .where(ProductModel.id == product_id)
            )
            res = await s.execute(stmt)
            return res.scalar_one_or_none()

    async def get_product_by_sku(self, sku: str) -> Optional[ProductModel]:
        async with self.get_session() as session:
            stmt = select(ProductModel).where(ProductModel.sku == sku)
            res = await session.execute(stmt)
            return res.scalar_one_or_none()

    async def ensure_default_uom(self) -> ProductUomModel:
        uoms = await self.get_all_uom()
        if uoms:
            return uoms[0]
        return await self.create_uom({
            "name": "Unité",
            "code": "UNIT",
            "symbol": "u",
            "is_base_unit": True,
            "ratio_to_base": 1.0,
            "is_active": True
        })

    async def create_or_update_product_by_sku(self, data: dict) -> ProductModel:
        sku = data.get("sku")
        if not sku:
            raise ValueError("Le paramètre 'sku' est obligatoire.")
        name = data.get("name") or sku
        base_price = float(data.get("base_price") if data.get("base_price") is not None else (data.get("price") or 0.0))
        product_type = data.get("product_type") or "hub_module"
        description = data.get("description")

        existing_prod = await self.get_product_by_sku(sku)
        if existing_prod:
            await self.update_product(existing_prod.id, {
                "base_price": base_price,
                "is_active": data.get("is_active", True)
            })
            if existing_prod.template_id:
                await self.update_template(existing_prod.template_id, {
                    "name": name,
                    "description": description
                })
            return await self.get_product_by_id(existing_prod.id)

        uom = await self.ensure_default_uom()
        tmpl_code = f"TMPL-{sku}"
        tmpl = await self.create_template({
            "code": tmpl_code,
            "name": name,
            "description": description,
            "product_type": product_type,
            "uom_id": uom.id,
            "is_active": True
        })

        prod = await self.create_product({
            "template_id": tmpl.id,
            "sku": sku,
            "base_price": base_price,
            "is_active": True
        })
        return prod

    async def create_product(self, data: dict, attribute_value_ids: list = None) -> ProductModel:
        async with self.get_session() as session:
            prod_id = data.get("id") or str(uuid.uuid4())
            product = ProductModel(
                id=prod_id,
                template_id=data["template_id"],
                sku=data["sku"],
                base_price=float(data.get("base_price") or 0.0),
                account_code=data.get("account_code") or None,
                attributes_json=data.get("attributes_json") or {},
                is_active=data.get("is_active", True),
                created_at=datetime.utcnow(),
            )
            session.add(product)
            await session.flush()

            if attribute_value_ids:
                for val_id in attribute_value_ids:
                    rel = ProductVariantAttributeValueModel(
                        product_id=prod_id,
                        attribute_value_id=val_id,
                    )
                    session.add(rel)

            await session.commit()
            return product

    async def update_product(self, product_id: str, data: dict) -> Optional[ProductModel]:
        async with self.get_session() as session:
            product = await session.get(ProductModel, product_id)
            if not product:
                return None
            for key in ["sku", "base_price", "account_code", "attributes_json", "is_active"]:
                if key in data:
                    val = data[key]
                    if key == "base_price":
                        val = float(val or 0.0)
                    setattr(product, key, val)
            await session.commit()
            return product

    async def delete_product(self, product_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            product = await s.get(ProductModel, product_id)
            if not product:
                return False
            await s.delete(product)
            return True

    async def _get_branch_geo_info(self, branch_id: str) -> dict:
        geo = {"city_id": None, "region_id": None, "country_id": None}
        if not branch_id or branch_id == "all":
            return geo
        try:
            async with self.get_session() as session:
                from modules.melodi_branches.models.branch_model import BranchModel
                from modules.melodi_geo.models.geo_model import CityModel
                stmt = (
                    select(BranchModel)
                    .options(selectinload(BranchModel.city_ref).selectinload(CityModel.region))
                    .where(BranchModel.branch_id == branch_id)
                )
                branch = (await session.execute(stmt)).scalar_one_or_none()
                if branch:
                    geo["city_id"] = branch.city_id
                    if branch.city_ref:
                        geo["region_id"] = branch.city_ref.region_id
                        if branch.city_ref.region:
                            geo["country_id"] = branch.city_ref.region.country_id
        except Exception:
            pass
        return geo

    # ── UNIFIED GEOGRAPHIC PRICES ──────────────────────────────────────────
    async def get_product_prices(
        self,
        product_id: str = None,
        branch_id: str = None,
        target_level: str = None,
        search: str = None,
        limit: int = None,
    ) -> List[ProductPriceModel]:
        async with self.get_session() as session:
            stmt = (
                select(ProductPriceModel)
                .options(
                    selectinload(ProductPriceModel.product).selectinload(ProductModel.template),
                    selectinload(ProductPriceModel.country),
                    selectinload(ProductPriceModel.region),
                    selectinload(ProductPriceModel.city),
                )
                .order_by(ProductPriceModel.updated_at.desc())
            )

            if product_id:
                stmt = stmt.where(ProductPriceModel.product_id == product_id)

            if branch_id and branch_id != "all":
                geo = await self._get_branch_geo_info(branch_id)
                branch_conds = [
                    ProductPriceModel.branch_id == branch_id,
                    (
                        ProductPriceModel.branch_id.is_(None)
                        & ProductPriceModel.city_id.is_(None)
                        & ProductPriceModel.region_id.is_(None)
                        & ProductPriceModel.country_id.is_(None)
                    ),
                ]
                if geo.get("city_id"):
                    branch_conds.append(ProductPriceModel.city_id == geo["city_id"])
                if geo.get("region_id"):
                    branch_conds.append(ProductPriceModel.region_id == geo["region_id"])
                if geo.get("country_id"):
                    branch_conds.append(ProductPriceModel.country_id == geo["country_id"])

                stmt = stmt.where(or_(*branch_conds))

            if target_level:
                if target_level == "global":
                    stmt = stmt.where(
                        ProductPriceModel.country_id.is_(None),
                        ProductPriceModel.region_id.is_(None),
                        ProductPriceModel.city_id.is_(None),
                        ProductPriceModel.branch_id.is_(None),
                    )
                elif target_level == "country":
                    stmt = stmt.where(
                        ProductPriceModel.country_id.isnot(None),
                        ProductPriceModel.region_id.is_(None),
                        ProductPriceModel.city_id.is_(None),
                        ProductPriceModel.branch_id.is_(None),
                    )
                elif target_level == "region":
                    stmt = stmt.where(
                        ProductPriceModel.region_id.isnot(None),
                        ProductPriceModel.city_id.is_(None),
                        ProductPriceModel.branch_id.is_(None),
                    )
                elif target_level == "city":
                    stmt = stmt.where(
                        ProductPriceModel.city_id.isnot(None),
                        ProductPriceModel.branch_id.is_(None),
                    )
                elif target_level == "branch":
                    stmt = stmt.where(ProductPriceModel.branch_id.isnot(None))

            if search:
                s = f"%{search}%"
                stmt = stmt.join(ProductPriceModel.product).outerjoin(ProductModel.template).where(
                    ProductModel.sku.ilike(s) | ProductTemplateModel.name.ilike(s) | ProductTemplateModel.code.ilike(s)
                )

            if limit:
                stmt = stmt.limit(limit)

            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_price_history(self, limit: int = 10) -> List[ProductPriceModel]:
        """Récupère l'historique récent des prix produits/agences."""
        return await self.get_product_prices(limit=limit)

    async def set_product_price(self, data: dict) -> ProductPriceModel:
        async with self.get_session() as session:
            product_id = data["product_id"]
            country_id = data.get("country_id") or None
            region_id = data.get("region_id") or None
            city_id = data.get("city_id") or None
            branch_id = data.get("branch_id") or None
            selling_price = float(data.get("selling_price") or 0.0)
            is_available = data.get("is_available") != "off" if isinstance(data.get("is_available"), str) else bool(data.get("is_available", True))
            price_id = data.get("id") or str(uuid.uuid4())

            # Recherche d'une règle existante pour le même ciblage géographique
            stmt = select(ProductPriceModel).where(
                ProductPriceModel.product_id == product_id,
                ProductPriceModel.country_id.is_(country_id) if country_id is None else ProductPriceModel.country_id == country_id,
                ProductPriceModel.region_id.is_(region_id) if region_id is None else ProductPriceModel.region_id == region_id,
                ProductPriceModel.city_id.is_(city_id) if city_id is None else ProductPriceModel.city_id == city_id,
                ProductPriceModel.branch_id.is_(branch_id) if branch_id is None else ProductPriceModel.branch_id == branch_id,
            )
            res = await session.execute(stmt)
            existing_target = res.scalar_one_or_none()

            existing_by_id = await session.get(ProductPriceModel, price_id) if data.get("id") else None

            if existing_by_id:
                # En cours de modification d'une fiche spécifique
                if existing_target and existing_target.id != existing_by_id.id:
                    # Un autre enregistrement a déjà ce ciblage -> mettre à jour celui-ci et supprimer le doublon ID
                    existing_target.selling_price = selling_price
                    existing_target.is_available = is_available
                    existing_target.updated_at = datetime.utcnow()
                    await session.delete(existing_by_id)
                    obj = existing_target
                else:
                    existing_by_id.product_id = product_id
                    existing_by_id.country_id = country_id
                    existing_by_id.region_id = region_id
                    existing_by_id.city_id = city_id
                    existing_by_id.branch_id = branch_id
                    existing_by_id.selling_price = selling_price
                    existing_by_id.is_available = is_available
                    existing_by_id.updated_at = datetime.utcnow()
                    obj = existing_by_id
            elif existing_target:
                # Aucun ID explicite transmis mais un prix existe déjà pour ce ciblage -> Mise à jour du ciblage existant
                existing_target.selling_price = selling_price
                existing_target.is_available = is_available
                existing_target.updated_at = datetime.utcnow()
                obj = existing_target
            else:
                # Création d'une nouvelle règle de prix unique pour ce ciblage
                obj = ProductPriceModel(
                    id=price_id,
                    product_id=product_id,
                    country_id=country_id,
                    region_id=region_id,
                    city_id=city_id,
                    branch_id=branch_id,
                    selling_price=selling_price,
                    is_available=is_available,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
                session.add(obj)

            await session.commit()
            return obj

    async def set_branch_price(
        self, branch_id: str, product_id: str, selling_price: float, is_available: bool = True, changed_by: str = None, reason: str = None
    ) -> ProductPriceModel:
        return await self.set_product_price({
            "product_id": product_id,
            "branch_id": branch_id,
            "selling_price": selling_price,
            "is_available": is_available,
        })

    async def delete_product_price(self, price_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            obj = await s.get(ProductPriceModel, price_id)
            if not obj:
                return False
            await s.delete(obj)
            return True

    async def get_product_price_by_id(self, price_id: str, session: Optional[AsyncSession] = None) -> Optional[ProductPriceModel]:
        async with self._session_scope(session) as s:
            stmt = (
                select(ProductPriceModel)
                .options(
                    selectinload(ProductPriceModel.product).selectinload(ProductModel.template),
                    selectinload(ProductPriceModel.country),
                    selectinload(ProductPriceModel.region),
                    selectinload(ProductPriceModel.city),
                )
                .where(ProductPriceModel.id == price_id)
            )
            return (await s.execute(stmt)).scalar_one_or_none()

    async def get_standard_branch_price_from_view(
        self, product_id: str, branch_id: str
    ) -> dict:
        """Résout instantanément le prix standard géographique d'un produit pour une agence via v_active_branch_prices."""
        async with self.get_session() as session:
            sql = text("""
                SELECT product_id, sku, branch_id, standard_price, is_available, price_source, base_price
                FROM v_active_branch_prices
                WHERE product_id = :product_id AND branch_id = :branch_id
            """)
            res = await session.execute(sql, {"product_id": product_id, "branch_id": branch_id})
            row = res.fetchone()
            if row:
                return {
                    "product_id": row.product_id,
                    "sku": row.sku,
                    "branch_id": row.branch_id,
                    "standard_price": float(row.standard_price or 0.0),
                    "is_available": bool(row.is_available),
                    "price_source": row.price_source,
                    "base_price": float(row.base_price or 0.0),
                }

            prod = await self.get_product_by_id(product_id)
            if prod:
                return {
                    "product_id": prod.id,
                    "sku": prod.sku,
                    "branch_id": branch_id,
                    "standard_price": float(prod.base_price or 0.0),
                    "is_available": prod.is_active,
                    "price_source": "base",
                    "base_price": float(prod.base_price or 0.0),
                }
            return None

    # ── VOLUME DEGRESSIVE PRICES ───────────────────────────────────────────
    async def get_volume_prices(
        self,
        product_id: str = None,
        branch_id: str = None,
        target_level: str = None,
        search: str = None,
    ) -> List[ProductVolumePriceModel]:
        async with self.get_session() as session:
            stmt = (
                select(ProductVolumePriceModel)
                .options(
                    selectinload(ProductVolumePriceModel.product).selectinload(ProductModel.template),
                    selectinload(ProductVolumePriceModel.country),
                    selectinload(ProductVolumePriceModel.region),
                    selectinload(ProductVolumePriceModel.city),
                )
                .order_by(ProductVolumePriceModel.min_quantity.asc())
            )

            if product_id:
                stmt = stmt.where(ProductVolumePriceModel.product_id == product_id)

            if branch_id and branch_id != "all":
                geo = await self._get_branch_geo_info(branch_id)
                branch_conds = [
                    ProductVolumePriceModel.branch_id == branch_id,
                    (
                        ProductVolumePriceModel.branch_id.is_(None)
                        & ProductVolumePriceModel.city_id.is_(None)
                        & ProductVolumePriceModel.region_id.is_(None)
                        & ProductVolumePriceModel.country_id.is_(None)
                    ),
                ]
                if geo.get("city_id"):
                    branch_conds.append(ProductVolumePriceModel.city_id == geo["city_id"])
                if geo.get("region_id"):
                    branch_conds.append(ProductVolumePriceModel.region_id == geo["region_id"])
                if geo.get("country_id"):
                    branch_conds.append(ProductVolumePriceModel.country_id == geo["country_id"])

                stmt = stmt.where(or_(*branch_conds))

            if target_level:
                if target_level == "global":
                    stmt = stmt.where(
                        ProductVolumePriceModel.country_id.is_(None),
                        ProductVolumePriceModel.region_id.is_(None),
                        ProductVolumePriceModel.city_id.is_(None),
                        ProductVolumePriceModel.branch_id.is_(None),
                    )
                elif target_level == "country":
                    stmt = stmt.where(
                        ProductVolumePriceModel.country_id.isnot(None),
                        ProductVolumePriceModel.region_id.is_(None),
                        ProductVolumePriceModel.city_id.is_(None),
                        ProductVolumePriceModel.branch_id.is_(None),
                    )
                elif target_level == "region":
                    stmt = stmt.where(
                        ProductVolumePriceModel.region_id.isnot(None),
                        ProductVolumePriceModel.city_id.is_(None),
                        ProductVolumePriceModel.branch_id.is_(None),
                    )
                elif target_level == "city":
                    stmt = stmt.where(
                        ProductVolumePriceModel.city_id.isnot(None),
                        ProductVolumePriceModel.branch_id.is_(None),
                    )
                elif target_level == "branch":
                    stmt = stmt.where(ProductVolumePriceModel.branch_id.isnot(None))

            if search:
                s = f"%{search}%"
                stmt = stmt.join(ProductVolumePriceModel.product).outerjoin(ProductModel.template).where(
                    ProductModel.sku.ilike(s) | ProductTemplateModel.name.ilike(s) | ProductTemplateModel.code.ilike(s)
                )

            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def set_volume_price(self, data: dict) -> ProductVolumePriceModel:
        async with self.get_session() as session:
            product_id = data["product_id"]
            min_quantity = float(data.get("min_quantity") or 0.0)
            discount_unit_price = float(data.get("discount_unit_price") or 0.0)
            country_id = data.get("country_id") or None
            region_id = data.get("region_id") or None
            city_id = data.get("city_id") or None
            branch_id = data.get("branch_id") or None
            is_active = data.get("is_active") != "off" if isinstance(data.get("is_active"), str) else bool(data.get("is_active", True))
            price_id = data.get("id") or str(uuid.uuid4())

            # Recherche d'une règle existante pour le même palier et ciblage
            stmt = select(ProductVolumePriceModel).where(
                ProductVolumePriceModel.product_id == product_id,
                ProductVolumePriceModel.min_quantity == min_quantity,
                ProductVolumePriceModel.country_id.is_(country_id) if country_id is None else ProductVolumePriceModel.country_id == country_id,
                ProductVolumePriceModel.region_id.is_(region_id) if region_id is None else ProductVolumePriceModel.region_id == region_id,
                ProductVolumePriceModel.city_id.is_(city_id) if city_id is None else ProductVolumePriceModel.city_id == city_id,
                ProductVolumePriceModel.branch_id.is_(branch_id) if branch_id is None else ProductVolumePriceModel.branch_id == branch_id,
            )
            res = await session.execute(stmt)
            existing_target = res.scalar_one_or_none()

            existing_by_id = await session.get(ProductVolumePriceModel, price_id) if data.get("id") else None

            if existing_by_id:
                if existing_target and existing_target.id != existing_by_id.id:
                    existing_target.discount_unit_price = discount_unit_price
                    existing_target.is_active = is_active
                    existing_target.updated_at = datetime.utcnow()
                    await session.delete(existing_by_id)
                    obj = existing_target
                else:
                    existing_by_id.product_id = product_id
                    existing_by_id.min_quantity = min_quantity
                    existing_by_id.discount_unit_price = discount_unit_price
                    existing_by_id.country_id = country_id
                    existing_by_id.region_id = region_id
                    existing_by_id.city_id = city_id
                    existing_by_id.branch_id = branch_id
                    existing_by_id.is_active = is_active
                    existing_by_id.updated_at = datetime.utcnow()
                    obj = existing_by_id
            elif existing_target:
                existing_target.discount_unit_price = discount_unit_price
                existing_target.is_active = is_active
                existing_target.updated_at = datetime.utcnow()
                obj = existing_target
            else:
                obj = ProductVolumePriceModel(
                    id=price_id,
                    product_id=product_id,
                    country_id=country_id,
                    region_id=region_id,
                    city_id=city_id,
                    branch_id=branch_id,
                    min_quantity=min_quantity,
                    discount_unit_price=discount_unit_price,
                    is_active=is_active,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
                session.add(obj)

            await session.commit()
            return obj

    async def delete_volume_price(self, price_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            obj = await s.get(ProductVolumePriceModel, price_id)
            if not obj:
                return False
            await s.delete(obj)
            return True

    async def get_volume_price_by_id(self, price_id: str, session: Optional[AsyncSession] = None) -> Optional[ProductVolumePriceModel]:
        async with self._session_scope(session) as s:
            stmt = (
                select(ProductVolumePriceModel)
                .options(
                    selectinload(ProductVolumePriceModel.product).selectinload(ProductModel.template),
                    selectinload(ProductVolumePriceModel.country),
                    selectinload(ProductVolumePriceModel.region),
                    selectinload(ProductVolumePriceModel.city),
                )
                .where(ProductVolumePriceModel.id == price_id)
            )
            return (await s.execute(stmt)).scalar_one_or_none()

    async def find_matching_volume_price(
        self, product_id: str, branch_id: str, atomic_qty: float, geo_info: dict = None
    ) -> Optional[ProductVolumePriceModel]:
        """Recherche la règle de prix au volume applicable pour une quantité atomique donnée."""
        async with self.get_session() as session:
            stmt = select(ProductVolumePriceModel).where(
                ProductVolumePriceModel.product_id == product_id,
                ProductVolumePriceModel.is_active.is_(True),
                ProductVolumePriceModel.min_quantity <= atomic_qty,
            ).order_by(ProductVolumePriceModel.min_quantity.desc())

            res = await session.execute(stmt)
            rules = list(res.scalars().all())
            if not rules:
                return None

            city_id = geo_info.get("city_id") if geo_info else None
            region_id = geo_info.get("region_id") if geo_info else None
            country_id = geo_info.get("country_id") if geo_info else None

            best_rule = None
            best_score = -1

            for rule in rules:
                score = -1
                if rule.branch_id and rule.branch_id == branch_id:
                    score = 4
                elif rule.city_id and city_id and rule.city_id == city_id:
                    score = 3
                elif rule.region_id and region_id and rule.region_id == region_id:
                    score = 2
                elif rule.country_id and country_id and rule.country_id == country_id:
                    score = 1
                elif not rule.branch_id and not rule.city_id and not rule.region_id and not rule.country_id:
                    score = 0

                if score > best_score:
                    best_score = score
                    best_rule = rule

            return best_rule

    # ── PROMOTIONS ─────────────────────────────────────────────────────────
    async def get_all_promotions(self, active_only: bool = False, session: Optional[AsyncSession] = None) -> List[PromotionModel]:
        async with self._session_scope(session) as s:
            stmt = (
                select(PromotionModel)
                .options(
                    selectinload(PromotionModel.products),
                    selectinload(PromotionModel.categories),
                )
                .order_by(PromotionModel.start_date.desc())
            )
            if active_only:
                now = datetime.utcnow()
                stmt = stmt.where(
                    PromotionModel.is_active.is_(True),
                    PromotionModel.start_date <= now,
                    PromotionModel.end_date >= now,
                )
            res = await s.execute(stmt)
            return list(res.scalars().all())

    async def get_promotion_by_id(self, promotion_id: str, session: Optional[AsyncSession] = None) -> Optional[PromotionModel]:
        async with self._session_scope(session) as s:
            stmt = (
                select(PromotionModel)
                .options(
                    selectinload(PromotionModel.products),
                    selectinload(PromotionModel.categories),
                )
                .where(PromotionModel.id == promotion_id)
            )
            res = await s.execute(stmt)
            return res.scalar_one_or_none()

    async def create_promotion(
        self, data: dict, product_ids: list = None, category_ids: list = None
    ) -> PromotionModel:
        async with self.get_session() as session:
            promo_id = data.get("id") or str(uuid.uuid4())
            max_limit = int(data["max_usage_limit"]) if data.get("max_usage_limit") is not None and str(data.get("max_usage_limit")).strip() != "" else None
            promo = PromotionModel(
                id=promo_id,
                name=data["name"],
                country_id=data.get("country_id") or None,
                region_id=data.get("region_id") or None,
                city_id=data.get("city_id") or None,
                branch_id=data.get("branch_id") or None,
                discount_type=data["discount_type"],
                discount_value=float(data["discount_value"]),
                start_date=data["start_date"],
                end_date=data["end_date"],
                max_usage_limit=max_limit,
                current_usage_count=0,
                is_active=data.get("is_active", True),
            )
            session.add(promo)
            await session.flush()

            if product_ids:
                for pid in product_ids:
                    session.add(PromotionProductModel(promotion_id=promo_id, product_id=pid))

            if category_ids:
                for cid in category_ids:
                    session.add(PromotionCategoryModel(promotion_id=promo_id, category_id=cid))

            await session.commit()
            return promo

    async def update_promotion(
        self, promotion_id: str, data: dict, product_ids: list = None, category_ids: list = None
    ) -> Optional[PromotionModel]:
        async with self.get_session() as session:
            promo = await session.get(PromotionModel, promotion_id)
            if not promo:
                return None
            for key in ["name", "country_id", "region_id", "city_id", "branch_id", "discount_type", "discount_value", "start_date", "end_date", "is_active", "max_usage_limit"]:
                if key in data:
                    val = data[key]
                    if key == "discount_value":
                        val = float(val)
                    elif key == "max_usage_limit":
                        val = int(val) if val is not None and str(val).strip() != "" else None
                    setattr(promo, key, val)

            if product_ids is not None:
                stmt_del = delete(PromotionProductModel).where(PromotionProductModel.promotion_id == promotion_id)
                await session.execute(stmt_del)
                for pid in product_ids:
                    session.add(PromotionProductModel(promotion_id=promotion_id, product_id=pid))

            if category_ids is not None:
                stmt_del_cat = delete(PromotionCategoryModel).where(PromotionCategoryModel.promotion_id == promotion_id)
                await session.execute(stmt_del_cat)
                for cid in category_ids:
                    session.add(PromotionCategoryModel(promotion_id=promotion_id, category_id=cid))

            await session.commit()
            return promo

    async def increment_promotion_usage(self, promotion_id: str, count: int = 1) -> bool:
        async with self.get_session() as session:
            promo = await session.get(PromotionModel, promotion_id)
            if not promo:
                return False
            promo.current_usage_count = (promo.current_usage_count or 0) + count
            await session.commit()
            return True

    async def delete_promotion(self, promotion_id: str, session: Optional[AsyncSession] = None) -> bool:
        async with self._session_scope(session) as s:
            promo = await s.get(PromotionModel, promotion_id)
            if not promo:
                return False
            await s.delete(promo)
            return True
