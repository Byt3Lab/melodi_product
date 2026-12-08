from __future__ import annotations

from typing import Any

from core.module import ApplicationModule, Permission
from modules.melodi_product.config import ProductTables
from modules.melodi_product.controllers.api import ProductAPIController
from modules.melodi_product.controllers.web import ProductWebController
from modules.melodi_product.services import ProductService


class ProductModule(ApplicationModule):
    """Module de base autonome de catalogue produits, services, cotisations & tarifs."""

    def __init__(self) -> None:
        super().__init__(name="melodi_product", router_name="melodi_product")
        self.product_service: ProductService | None = None

    def _get_permissions(self) -> list[Permission]:
        return [
            Permission(self, "product:read", description="Consulter le catalogue produits, services et tarifs"),
            Permission(self, "product:write", description="Créer, modifier et supprimer les produits, catégories et tarifs"),
        ]

    async def run_dev_migrations(self) -> None:
        from modules.melodi_product.models import (
            ProductCategoryModel,
            ProductModel,
            ProductPriceRuleModel,
            UnitOfMeasureModel,
        )

        await self.app.db.create_all(
            [ProductCategoryModel, UnitOfMeasureModel, ProductModel, ProductPriceRuleModel]
        )

    def _register_actions(self) -> None:
        self.add_action("products.list", self.action_list_products)
        self.add_action("products.get", self.action_get_product)
        self.add_action("products.save", self.action_save_product)
        self.add_action("products.delete", self.action_delete_product)
        self.add_action("products.resolve", self.action_resolve)
        self.add_action("products.price.resolve", self.action_resolve_price)
        self.add_action("products.categories.list", self.action_list_categories)
        self.add_action("products.uoms.list", self.action_list_uoms)
        self.add_action("products.seed", self.action_seed)

    def _register_routes(self) -> None:
        for router in (self.api_router, self.api_admin_router):
            router.add_route("/stats", ProductAPIController.stats, methods=["GET"])

            router.add_route("/products", ProductAPIController.list_products, methods=["GET"])
            router.add_route("/products", ProductAPIController.save_product, methods=["POST"])
            router.add_route("/products/<product_id>", ProductAPIController.get_product, methods=["GET"])
            router.add_route("/products/<product_id>", ProductAPIController.save_product, methods=["PUT"])
            router.add_route("/products/<product_id>", ProductAPIController.delete_product, methods=["DELETE"])

            router.add_route("/categories", ProductAPIController.list_categories, methods=["GET"])
            router.add_route("/categories", ProductAPIController.save_category, methods=["POST"])
            router.add_route("/categories/<category_id>", ProductAPIController.save_category, methods=["PUT"])
            router.add_route("/categories/<category_id>", ProductAPIController.delete_category, methods=["DELETE"])

            router.add_route("/uoms", ProductAPIController.list_uoms, methods=["GET"])
            router.add_route("/uoms", ProductAPIController.save_uom, methods=["POST"])

            router.add_route("/price/resolve", ProductAPIController.resolve_price, methods=["POST"])
            router.add_route("/seed", ProductAPIController.seed_defaults, methods=["POST"])

        self.admin_router.add_route("", ProductWebController.index, methods=["GET"])
        self.admin_router.add_route("/", ProductWebController.index, methods=["GET"])

    def _register_navigation(self) -> None:
        perm_read = "melodi_product.product:read"
        self.register_navigation(
            id="melodi_product_root",
            label="Catalogue",
            icon="name=inventory_2&fill=white",
            url="/admin/melodi_product/#/products",
            priority=40,
            required_permission=perm_read,
            children=[
                {
                    "id": "melodi_product_list",
                    "label": "Produits & Services",
                    "icon": "name=sell&fill=white",
                    "url": "/admin/melodi_product/#/products",
                    "required_permission": perm_read,
                },
                {
                    "id": "melodi_product_categories",
                    "label": "Catégories",
                    "icon": "name=category&fill=white",
                    "url": "/admin/melodi_product/#/categories",
                    "required_permission": perm_read,
                },
                {
                    "id": "melodi_product_uoms",
                    "label": "Unités de mesure",
                    "icon": "name=straighten&fill=white",
                    "url": "/admin/melodi_product/#/uoms",
                    "required_permission": perm_read,
                },
            ],
        )

    async def _integrate_with_branches(self) -> None:
        await self.register_virtual_fk(
            target_module="melodi_branches",
            hook_name="branch.before_delete",
            source_table=ProductTables.PRODUCTS,
            source_column="branch_id",
            target_table="ml_melodi_branches_branches",
            target_column="id",
            on_delete="SET_NULL",
            description="Détache branch_id d'un produit si l'agence est supprimée.",
        )

    async def _integrate_with_media(self) -> None:
        await self.register_virtual_fk(
            target_module="melodi_media",
            hook_name="media.before_delete",
            source_table=ProductTables.PRODUCTS,
            source_column="image_media_id",
            target_table="ml_melodi_media_files",
            target_column="id",
            on_delete="SET_NULL",
            description="Détache l'image d'un produit si le média est supprimé.",
        )

    async def load(self) -> None:
        self.permissions = self._get_permissions()
        self.product_service = ProductService(self)

        if getattr(getattr(self.app, "server", None), "app", None) and self.app.server.app.debug:
            await self.run_dev_migrations()

        self._register_actions()
        self._register_routes()
        self._register_navigation()

        # Intégrations 100 % optionnelles
        await self.integration_with_module("melodi_branches", self._integrate_with_branches)
        await self.integration_with_module("melodi_media", self._integrate_with_media)

    # ─── Handlers d'Actions Inter-Modules ──────────────────────────────────────

    async def action_list_products(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        p = payload or {}
        assert self.product_service is not None
        return await self.product_service.list_products(
            search=p.get("search"),
            product_type=p.get("product_type"),
            category_id=p.get("category_id"),
            source_module=p.get("source_module"),
            branch_id=p.get("branch_id"),
            active_only=bool(p.get("active_only", False)),
            ids=p.get("ids"),
            limit=p.get("limit"),
            offset=p.get("offset"),
        )

    async def action_get_product(self, payload: dict[str, Any] | None = None) -> dict[str, Any] | None:
        p = payload or {}
        assert self.product_service is not None
        pid = p.get("product_id") or p.get("id") or p.get("sku")
        if not pid:
            return None
        try:
            return await self.product_service.get_product(str(pid))
        except Exception:
            return None

    async def action_save_product(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert self.product_service is not None
        return await self.product_service.save_product(payload or {})

    async def action_delete_product(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.product_service is not None
        return await self.product_service.delete_product(str(p.get("product_id") or p.get("id") or ""))

    async def action_resolve(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        p = payload or {}
        assert self.product_service is not None
        return await self.product_service.resolve_batch(p.get("product_ids") or [])

    async def action_resolve_price(self, payload: dict[str, Any]) -> dict[str, Any]:
        p = payload or {}
        assert self.product_service is not None
        return await self.product_service.resolve_price(
            str(p.get("product_id") or ""),
            quantity=p.get("quantity", 1),
            branch_id=p.get("branch_id"),
        )

    async def action_list_categories(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        assert self.product_service is not None
        return await self.product_service.list_categories(limit=200)

    async def action_list_uoms(self, payload: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        assert self.product_service is not None
        return await self.product_service.list_uoms()

    async def action_seed(self, payload: dict[str, Any] | None = None) -> dict[str, int]:
        assert self.product_service is not None
        return await self.product_service.seed_defaults()


module = ProductModule()
