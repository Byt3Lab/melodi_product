import json
import os
import unittest
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.module.module_manager import ModuleManager
from modules.melodi_product.config import MODULE_NAME, PREFIX_TABLE, ProductTables
from modules.melodi_product.models import (
    ProductCategoryModel,
    ProductModel,
    ProductPriceRuleModel,
    UnitOfMeasureModel,
)
from modules.melodi_product.module import ProductModule
from modules.melodi_product.services import ProductService, ProductValidationError, ProductVetoError


class _InMemoryDB:
    def __init__(self) -> None:
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
        self.session_factory = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

    async def create_tables(self) -> None:
        tables = [
            ProductCategoryModel.__table__,
            UnitOfMeasureModel.__table__,
            ProductModel.__table__,
            ProductPriceRuleModel.__table__,
        ]
        async with self.engine.begin() as conn:
            await conn.run_sync(lambda sc: ProductModel.metadata.create_all(sc, tables=tables))

    @asynccontextmanager
    async def get_session(self):
        async with self.session_factory() as session:
            yield session

    async def close(self) -> None:
        await self.engine.dispose()


class TestMelodiProductModule(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = _InMemoryDB()
        await self.db.create_tables()
        self.filters: dict[str, list] = {}
        self.events: list[tuple[str, dict]] = []

        self.app = MagicMock()
        self.app.db = self.db
        self.app.server = MagicMock()
        self.app.server.app = MagicMock()
        self.app.server.app.debug = False
        self.app.event_bus = None

        self.mod = ProductModule()
        self.mod.app = self.app
        self.mod.dirname = MODULE_NAME
        self.mod.t = lambda key, default=None, context=None: default or key

        async def _exec_filter(hook_name, payload=None):
            current = payload
            for fn in self.filters.get(hook_name, []):
                current = await fn(current)
            return current

        async def _notify_event(event_name, data=None):
            self.events.append((event_name, data))

        self.mod.execute_filter = _exec_filter
        self.mod.notify_event_listener = _notify_event
        self.service = ProductService(self.mod)
        self.mod.product_service = self.service

    async def asyncTearDown(self):
        await self.db.close()

    def test_01_standalone_manifest_prefix_and_no_inter_module_fks(self):
        mm = ModuleManager.__new__(ModuleManager)
        self.assertTrue(mm.is_valid_module_name("melodi_product"))
        self.assertIn("product", PREFIX_TABLE)
        self.assertTrue(ProductTables.PRODUCTS.startswith(PREFIX_TABLE))

        with open("modules/melodi_product/infos.json", encoding="utf-8") as fh:
            info = json.load(fh)
        self.assertEqual(info["depends"], ["base"])

        own_tables = {
            ProductTables.CATEGORIES,
            ProductTables.UOMS,
            ProductTables.PRODUCTS,
            ProductTables.PRICE_RULES,
        }
        for model in (ProductCategoryModel, UnitOfMeasureModel, ProductModel, ProductPriceRuleModel):
            for fk in model.__table__.foreign_keys:
                self.assertIn(fk.column.table.name, own_tables)

    async def test_02_module_load_rbac_nav_and_optional_integrations(self):
        mod = ProductModule()
        mod.app = self.app
        mod.api_router = MagicMock()
        mod.api_admin_router = MagicMock()
        mod.admin_router = MagicMock()
        mod.add_action = MagicMock()
        mod.register_navigation = MagicMock()
        mod.integration_with_module = AsyncMock()

        await mod.load()

        self.assertEqual(mod.integration_with_module.await_count, 2)
        nav_kwargs = mod.register_navigation.call_args.kwargs
        self.assertEqual(nav_kwargs["required_permission"], "melodi_product.product:read")
        for child in nav_kwargs["children"]:
            self.assertEqual(child["required_permission"], "melodi_product.product:read")

        for lang in ("fr", "en"):
            self.assertTrue(os.path.exists(f"modules/melodi_product/langs/{lang}/messages.json"))

    async def test_03_crud_pricing_rules_and_source_traceability(self):
        await self.service.seed_defaults()

        # Cotisation créée depuis byt3lab_asso
        cotis = await self.service.save_product(
            {
                "sku": "ASSO-COTIS-2026",
                "name": "Cotisation Annuelle 2026",
                "product_type": "membership",
                "unit_price": "25000",
                "currency_code": "XAF",
                "source_module": "byt3lab_asso",
                "source_entity_type": "membership_plan",
                "source_entity_id": "plan_std",
                "source_reference": "COTIS-2026",
            }
        )
        self.assertEqual(cotis["source_module"], "byt3lab_asso")
        by_asso = await self.service.list_products(source_module="byt3lab_asso")
        self.assertEqual(by_asso["total"], 1)

        # Règle tarifaire volume (-20% à partir de 5 unités)
        await self.service.repo.add_price_rule(
            {
                "product_id": cotis["id"],
                "name": "Tarif Famille / Groupe",
                "min_quantity": 5,
                "discount_percent": 20,
                "is_active": True,
                "source_module": "byt3lab_asso",
            }
        )
        p1 = await self.service.resolve_price(cotis["id"], quantity=2)
        self.assertEqual(p1["effective_unit_price"], 25000.0)
        self.assertEqual(p1["line_total"], 50000.0)

        p5 = await self.service.resolve_price(cotis["id"], quantity=5)
        self.assertEqual(p5["effective_unit_price"], 20000.0)
        self.assertEqual(p5["line_total"], 100000.0)
        self.assertEqual(p5["applied_rule"], "Tarif Famille / Groupe")

        with self.assertRaises(ProductValidationError):
            await self.service.save_product({"name": "Bad", "unit_price": -10})

    async def test_04_before_delete_virtual_fk_veto(self):
        p = await self.service.save_product({"sku": "TEST-1", "name": "Produit Test", "unit_price": 1000})

        async def veto_prd(payload):
            if payload["entity_id"] == p["id"]:
                payload["allowed"] = False
                payload["reason"] = "Produit utilisé sur une facture melodi_invoicing"
            return payload

        self.filters["product.before_delete"] = [veto_prd]
        with self.assertRaises(ProductVetoError):
            await self.service.delete_product(p["id"])

        self.filters.clear()
        deleted = await self.service.delete_product(p["id"])
        self.assertTrue(deleted["deleted"])


if __name__ == "__main__":
    unittest.main()
