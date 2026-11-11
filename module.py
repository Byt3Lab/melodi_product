from core.module import ApplicationModule, Permission
from .controllers.web import ProductWebController
from .controllers.api import ProductAPIController
from .repositories.product_repository import ProductRepository
from .services.pricing_service import PricingService


class MelodiProductModule(ApplicationModule):
    """Point d'entrée principal du module Core Produit & Tarification Multi-Branches."""

    def _get_permissions(self):
        p_read = Permission(self, "read", "Consulter le catalogue et les prix")
        p_write = Permission(self, "write", "Gérer les produits, catégories, marques et attributs")
        p_pricing = Permission(self, "pricing", "Gérer les prix par agence et l'historique de tarification")
        p_promotions = Permission(self, "promotions", "Gérer les promotions multi-niveaux")

        p_read_colon = Permission(self, "read", "Consulter le catalogue et les prix")
        p_read_colon.id = "melodi_product:read"
        p_write_colon = Permission(self, "write", "Gérer les produits, catégories, marques et attributs")
        p_write_colon.id = "melodi_product:write"
        p_pricing_colon = Permission(self, "pricing", "Gérer les prix par agence et l'historique de tarification")
        p_pricing_colon.id = "melodi_product:pricing"
        p_promotions_colon = Permission(self, "promotions", "Gérer les promotions multi-niveaux")
        p_promotions_colon.id = "melodi_product:promotions"

        return [p_read, p_write, p_pricing, p_promotions, p_read_colon, p_write_colon, p_pricing_colon, p_promotions_colon]

    async def run_dev_migrations(self):
        """Création automatique des tables SQL et de la vue v_active_branch_prices."""
        from .models import (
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
        )
        models_list = [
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
        ]
        await self.app.db.create_all(models_list)
        await self.apply_schema_alterations()
        await self.create_active_branch_prices_view()

    async def apply_schema_alterations(self):
        """Exécution des ALTER TABLE pour l'ajout des nouvelles colonnes UOM et Templates."""
        from .config import ProductTables
        alter_statements = [
            f"ALTER TABLE {ProductTables.UOM} ADD COLUMN IF NOT EXISTS category_id VARCHAR(36) REFERENCES {ProductTables.UOM_CATEGORIES}(id) ON DELETE SET NULL;",
            f"ALTER TABLE {ProductTables.UOM} ADD COLUMN IF NOT EXISTS is_base_unit BOOLEAN DEFAULT FALSE;",
            f"ALTER TABLE {ProductTables.UOM} ADD COLUMN IF NOT EXISTS ratio_to_base NUMERIC(12, 4) DEFAULT 1.0000;",
            f"ALTER TABLE {ProductTables.TEMPLATES} ADD COLUMN IF NOT EXISTS uom_category_id VARCHAR(36) REFERENCES {ProductTables.UOM_CATEGORIES}(id) ON DELETE SET NULL;",
            f"ALTER TABLE {ProductTables.TEMPLATES} ADD COLUMN IF NOT EXISTS product_type VARCHAR(50) DEFAULT 'storable';",
        ]
        try:
            async with self.app.db.get_session() as session:
                from sqlalchemy import text
                for sql in alter_statements:
                    try:
                        await session.execute(text(sql))
                    except Exception as ex:
                        self.log(f"Remarque alter table: {ex}")
                await session.commit()
        except Exception as e:
            self.log(f"Erreur alterations schema: {e}")

    async def create_active_branch_prices_view(self):
        """Création de la Vue SQL dynamique v_active_branch_prices pour l'héritage tarifaire avec préfixes dynamiques."""
        from .config import ProductTables

        view_sql = f"""
        CREATE OR REPLACE VIEW {ProductTables.VIEW_ACTIVE_BRANCH_PRICES} AS
        WITH branch_geo AS (
            SELECT 
                b.branch_id,
                b.city_id,
                c.region_id,
                r.country_id
            FROM base_company_branches b
            LEFT JOIN base_geo_cities c ON b.city_id = c.id
            LEFT JOIN base_geo_regions r ON c.region_id = r.id
        ),
        ranked_prices AS (
            SELECT 
                p.id AS product_id,
                bg.branch_id AS branch_id,
                pp.selling_price,
                pp.is_available,
                CASE 
                    WHEN pp.branch_id IS NOT NULL AND pp.branch_id = bg.branch_id THEN 4
                    WHEN pp.city_id IS NOT NULL AND pp.city_id = bg.city_id THEN 3
                    WHEN pp.region_id IS NOT NULL AND pp.region_id = bg.region_id THEN 2
                    WHEN pp.country_id IS NOT NULL AND pp.country_id = bg.country_id THEN 1
                    ELSE 0
                END AS target_level,
                ROW_NUMBER() OVER (
                    PARTITION BY p.id, bg.branch_id 
                    ORDER BY 
                        CASE 
                            WHEN pp.branch_id IS NOT NULL AND pp.branch_id = bg.branch_id THEN 4
                            WHEN pp.city_id IS NOT NULL AND pp.city_id = bg.city_id THEN 3
                            WHEN pp.region_id IS NOT NULL AND pp.region_id = bg.region_id THEN 2
                            WHEN pp.country_id IS NOT NULL AND pp.country_id = bg.country_id THEN 1
                            ELSE 0
                        END DESC,
                        pp.updated_at DESC
                ) as rn
            FROM {ProductTables.PRODUCTS} p
            CROSS JOIN branch_geo bg
            INNER JOIN {ProductTables.PRODUCT_PRICES} pp ON pp.product_id = p.id
            WHERE (pp.branch_id = bg.branch_id)
               OR (pp.city_id IS NOT NULL AND pp.city_id = bg.city_id)
               OR (pp.region_id IS NOT NULL AND pp.region_id = bg.region_id)
               OR (pp.country_id IS NOT NULL AND pp.country_id = bg.country_id)
        )
        SELECT 
            p.id AS product_id,
            p.sku AS sku,
            b.branch_id AS branch_id,
            COALESCE(rp.selling_price, p.base_price) AS standard_price,
            COALESCE(rp.is_available, p.is_active) AS is_available,
            CASE 
                WHEN rp.target_level = 4 THEN 'branch'
                WHEN rp.target_level = 3 THEN 'city'
                WHEN rp.target_level = 2 THEN 'region'
                WHEN rp.target_level = 1 THEN 'country'
                ELSE 'base'
            END AS price_source,
            p.base_price AS base_price
        FROM {ProductTables.PRODUCTS} p
        CROSS JOIN base_company_branches b
        LEFT JOIN ranked_prices rp ON rp.product_id = p.id AND rp.branch_id = b.branch_id AND rp.rn = 1;
        """
        try:
            async with self.app.db.get_session() as session:
                from sqlalchemy import text
                await session.execute(text(view_sql))
                await session.commit()
        except Exception as e:
            self.log(f"Remarque création vue v_active_branch_prices: {e}")

    async def load(self):
        """Initialisation du module lors du démarrage de l'ERP."""
        # 1. Enregistrement des permissions
        self.permissions = self._get_permissions()

        # 2. Migrations de développement
        if getattr(self.app.server.app, "debug", True):
            await self.run_dev_migrations()

        # 3. Enregistrement des Actions exposées aux autres modules
        self._register_actions()

        # 4. Enregistrement des Routes d'Administration Web (admin_router)
        self.admin_router.add_route("", ProductWebController.dashboard, methods=["GET"])
        self.admin_router.add_route("/products", ProductWebController.admin_products, methods=["GET"])
        self.admin_router.add_route("/products/form", ProductWebController.admin_product_form, methods=["GET", "POST"])
        self.admin_router.add_route("/templates", ProductWebController.admin_templates, methods=["GET"])
        self.admin_router.add_route("/templates/form", ProductWebController.admin_template_form, methods=["GET", "POST"])
        self.admin_router.add_route("/categories", ProductWebController.admin_categories, methods=["GET", "POST"])
        self.admin_router.add_route("/brands", ProductWebController.admin_brands, methods=["GET", "POST"])
        self.admin_router.add_route("/uom", ProductWebController.admin_uom, methods=["GET", "POST"])
        self.admin_router.add_route("/uom_categories", ProductWebController.admin_uom_categories, methods=["GET", "POST"])
        self.admin_router.add_route("/attributes", ProductWebController.admin_attributes, methods=["GET", "POST"])
        self.admin_router.add_route("/branch_prices", ProductWebController.admin_branch_prices, methods=["GET", "POST"])
        self.admin_router.add_route("/prices", ProductWebController.admin_branch_prices, methods=["GET", "POST"])
        self.admin_router.add_route("/volume_prices", ProductWebController.admin_volume_prices, methods=["GET", "POST"])
        self.admin_router.add_route("/promotions", ProductWebController.admin_promotions, methods=["GET"])
        self.admin_router.add_route("/promotions/form", ProductWebController.admin_promotion_form, methods=["GET", "POST"])

        # 5. Enregistrement des Endpoints API d'Administration et Publics (api_admin_router & api_router)
        # Area 1: Dashboard Stats
        self.api_admin_router.add_route("/dashboard/stats", ProductAPIController.get_dashboard_stats, methods=["GET"])
        self.api_router.add_route("/dashboard/stats", ProductAPIController.get_dashboard_stats, methods=["GET"])

        # Area 2: Products & Variants
        self.api_admin_router.add_route("/products", ProductAPIController.get_products, methods=["GET"])
        self.api_admin_router.add_route("/products/<id>", ProductAPIController.get_product_detail, methods=["GET"])
        self.api_admin_router.add_route("/products/save", ProductAPIController.save_product, methods=["POST"])
        self.api_admin_router.add_route("/products/delete", ProductAPIController.delete_product, methods=["POST", "DELETE"])
        self.api_router.add_route("/products", ProductAPIController.get_products, methods=["GET"])
        self.api_router.add_route("/products/<id>", ProductAPIController.get_product_detail, methods=["GET"])
        self.api_router.add_route("/products/save", ProductAPIController.save_product, methods=["POST"])
        self.api_router.add_route("/products/delete", ProductAPIController.delete_product, methods=["POST", "DELETE"])

        # Area 3: Templates & Types
        self.api_admin_router.add_route("/templates", ProductAPIController.get_templates, methods=["GET"])
        self.api_admin_router.add_route("/templates/types", ProductAPIController.get_template_types, methods=["GET"])
        self.api_admin_router.add_route("/templates/<id>", ProductAPIController.get_template_detail, methods=["GET"])
        self.api_admin_router.add_route("/templates/save", ProductAPIController.save_template, methods=["POST"])
        self.api_admin_router.add_route("/templates/delete", ProductAPIController.delete_template, methods=["POST", "DELETE"])
        self.api_router.add_route("/templates", ProductAPIController.get_templates, methods=["GET"])
        self.api_router.add_route("/templates/types", ProductAPIController.get_template_types, methods=["GET"])
        self.api_router.add_route("/templates/<id>", ProductAPIController.get_template_detail, methods=["GET"])
        self.api_router.add_route("/templates/save", ProductAPIController.save_template, methods=["POST"])
        self.api_router.add_route("/templates/delete", ProductAPIController.delete_template, methods=["POST", "DELETE"])

        # Area 4: Categories
        self.api_admin_router.add_route("/categories", ProductAPIController.get_categories, methods=["GET"])
        self.api_admin_router.add_route("/categories/<id>", ProductAPIController.get_category_detail, methods=["GET"])
        self.api_admin_router.add_route("/categories/save", ProductAPIController.save_category, methods=["POST"])
        self.api_admin_router.add_route("/categories/delete", ProductAPIController.delete_category, methods=["POST", "DELETE"])
        self.api_router.add_route("/categories", ProductAPIController.get_categories, methods=["GET"])
        self.api_router.add_route("/categories/<id>", ProductAPIController.get_category_detail, methods=["GET"])
        self.api_router.add_route("/categories/save", ProductAPIController.save_category, methods=["POST"])
        self.api_router.add_route("/categories/delete", ProductAPIController.delete_category, methods=["POST", "DELETE"])

        # Area 5: Brands
        self.api_admin_router.add_route("/brands", ProductAPIController.get_brands, methods=["GET"])
        self.api_admin_router.add_route("/brands/<id>", ProductAPIController.get_brand_detail, methods=["GET"])
        self.api_admin_router.add_route("/brands/save", ProductAPIController.save_brand, methods=["POST"])
        self.api_admin_router.add_route("/brands/delete", ProductAPIController.delete_brand, methods=["POST", "DELETE"])
        self.api_router.add_route("/brands", ProductAPIController.get_brands, methods=["GET"])
        self.api_router.add_route("/brands/<id>", ProductAPIController.get_brand_detail, methods=["GET"])
        self.api_router.add_route("/brands/save", ProductAPIController.save_brand, methods=["POST"])
        self.api_router.add_route("/brands/delete", ProductAPIController.delete_brand, methods=["POST", "DELETE"])

        # Area 6: Attributes & Values
        self.api_admin_router.add_route("/attributes", ProductAPIController.get_attributes, methods=["GET"])
        self.api_admin_router.add_route("/attributes/<id>", ProductAPIController.get_attribute_detail, methods=["GET"])
        self.api_admin_router.add_route("/attributes/save", ProductAPIController.save_attribute, methods=["POST"])
        self.api_admin_router.add_route("/attributes/<id>/values", ProductAPIController.add_attribute_value, methods=["POST"])
        self.api_admin_router.add_route("/attributes/values/save", ProductAPIController.add_attribute_value, methods=["POST"])
        self.api_admin_router.add_route("/attributes/delete", ProductAPIController.delete_attribute, methods=["POST", "DELETE"])
        self.api_admin_router.add_route("/attributes/values/delete", ProductAPIController.delete_attribute_value, methods=["POST", "DELETE"])
        self.api_router.add_route("/attributes", ProductAPIController.get_attributes, methods=["GET"])
        self.api_router.add_route("/attributes/<id>", ProductAPIController.get_attribute_detail, methods=["GET"])
        self.api_router.add_route("/attributes/save", ProductAPIController.save_attribute, methods=["POST"])
        self.api_router.add_route("/attributes/<id>/values", ProductAPIController.add_attribute_value, methods=["POST"])
        self.api_router.add_route("/attributes/values/save", ProductAPIController.add_attribute_value, methods=["POST"])
        self.api_router.add_route("/attributes/delete", ProductAPIController.delete_attribute, methods=["POST", "DELETE"])
        self.api_router.add_route("/attributes/values/delete", ProductAPIController.delete_attribute_value, methods=["POST", "DELETE"])

        # Area 7: Units of Measure (UOM)
        self.api_admin_router.add_route("/uom", ProductAPIController.get_uoms, methods=["GET"])
        self.api_admin_router.add_route("/uom/<id>", ProductAPIController.get_uom_detail, methods=["GET"])
        self.api_admin_router.add_route("/uom_categories", ProductAPIController.get_uom_categories, methods=["GET"])
        self.api_admin_router.add_route("/uom/save", ProductAPIController.save_uom, methods=["POST"])
        self.api_admin_router.add_route("/uom_categories/save", ProductAPIController.save_uom_category, methods=["POST"])
        self.api_admin_router.add_route("/uom/delete", ProductAPIController.delete_uom, methods=["POST", "DELETE"])
        self.api_admin_router.add_route("/uom_categories/delete", ProductAPIController.delete_uom_category, methods=["POST", "DELETE"])
        self.api_router.add_route("/uom", ProductAPIController.get_uoms, methods=["GET"])
        self.api_router.add_route("/uom/<id>", ProductAPIController.get_uom_detail, methods=["GET"])
        self.api_router.add_route("/uom_categories", ProductAPIController.get_uom_categories, methods=["GET"])
        self.api_router.add_route("/uom/save", ProductAPIController.save_uom, methods=["POST"])
        self.api_router.add_route("/uom_categories/save", ProductAPIController.save_uom_category, methods=["POST"])
        self.api_router.add_route("/uom/delete", ProductAPIController.delete_uom, methods=["POST", "DELETE"])
        self.api_router.add_route("/uom_categories/delete", ProductAPIController.delete_uom_category, methods=["POST", "DELETE"])

        # Area 8: Standard & Branch Prices
        self.api_admin_router.add_route("/prices", ProductAPIController.get_prices, methods=["GET"])
        self.api_admin_router.add_route("/prices/history", ProductAPIController.get_price_history, methods=["GET"])
        self.api_admin_router.add_route("/branch_prices/update", ProductAPIController.update_branch_price, methods=["POST"])
        self.api_admin_router.add_route("/prices/save", ProductAPIController.save_price, methods=["POST"])
        self.api_admin_router.add_route("/prices/delete", ProductAPIController.delete_price, methods=["POST", "DELETE"])
        self.api_admin_router.add_route("/products/calculate_price", ProductAPIController.calculate_price, methods=["GET"])
        self.api_router.add_route("/prices", ProductAPIController.get_prices, methods=["GET"])
        self.api_router.add_route("/prices/history", ProductAPIController.get_price_history, methods=["GET"])
        self.api_router.add_route("/branch_prices/update", ProductAPIController.update_branch_price, methods=["POST"])
        self.api_router.add_route("/prices/save", ProductAPIController.save_price, methods=["POST"])
        self.api_router.add_route("/prices/delete", ProductAPIController.delete_price, methods=["POST", "DELETE"])
        self.api_router.add_route("/products/calculate_price", ProductAPIController.calculate_price, methods=["GET"])

        # Area 9: Volume Prices
        self.api_admin_router.add_route("/volume_prices", ProductAPIController.get_volume_prices, methods=["GET"])
        self.api_admin_router.add_route("/volume_prices/<id>", ProductAPIController.get_volume_price_detail, methods=["GET"])
        self.api_admin_router.add_route("/volume_prices/save", ProductAPIController.save_volume_price, methods=["POST"])
        self.api_admin_router.add_route("/volume_prices/delete", ProductAPIController.delete_volume_price, methods=["POST", "DELETE"])
        self.api_router.add_route("/volume_prices", ProductAPIController.get_volume_prices, methods=["GET"])
        self.api_router.add_route("/volume_prices/<id>", ProductAPIController.get_volume_price_detail, methods=["GET"])
        self.api_router.add_route("/volume_prices/save", ProductAPIController.save_volume_price, methods=["POST"])
        self.api_router.add_route("/volume_prices/delete", ProductAPIController.delete_volume_price, methods=["POST", "DELETE"])

        # Area 10: Promotions
        self.api_admin_router.add_route("/promotions", ProductAPIController.get_promotions, methods=["GET"])
        self.api_admin_router.add_route("/promotions/<id>", ProductAPIController.get_promotion_detail, methods=["GET"])
        self.api_admin_router.add_route("/promotions/save", ProductAPIController.save_promotion, methods=["POST"])
        self.api_admin_router.add_route("/promotions/delete", ProductAPIController.delete_promotion, methods=["POST", "DELETE"])
        self.api_router.add_route("/promotions", ProductAPIController.get_promotions, methods=["GET"])
        self.api_router.add_route("/promotions/<id>", ProductAPIController.get_promotion_detail, methods=["GET"])
        self.api_router.add_route("/promotions/save", ProductAPIController.save_promotion, methods=["POST"])
        self.api_router.add_route("/promotions/delete", ProductAPIController.delete_promotion, methods=["POST", "DELETE"])

        # 6. Enregistrement de la Navigation Latérale Admin (Sidebar)
        self.register_navigation(
            id="melodi_product_root",
            label="Catalogue Produits",
            icon="name=shopping_bag&fill=white",
            url="/admin/melodi_product",
            priority=30,
            children=[
                {"label": "Produits & Variations", "icon": "name=inventory_2&fill=white", "url": "/admin/melodi_product/products"},
                {"label": "Modèles (Templates)", "icon": "name=description&fill=white", "url": "/admin/melodi_product/templates"},
                {"label": "Catégories", "icon": "name=category&fill=white", "url": "/admin/melodi_product/categories"},
                {"label": "Prix Standards", "icon": "name=sell&fill=white", "url": "/admin/melodi_product/prices"},
                {"label": "Tarifs au Volume", "icon": "name=payments&fill=white", "url": "/admin/melodi_product/volume_prices"},
                {"label": "Promotions", "icon": "name=local_offer&fill=white", "url": "/admin/melodi_product/promotions"},
                {"label": "Marques", "icon": "name=branding_watermark&fill=white", "url": "/admin/melodi_product/brands"},
                {"label": "Attributs", "icon": "name=style&fill=white", "url": "/admin/melodi_product/attributes"},
                {"label": "Unités de Mesure (UOM)", "icon": "name=square_foot&fill=white", "url": "/admin/melodi_product/uom"},
            ]
        )

    async def get_product_types(self):
        """Récupère dynamiquement les types de modèles de produits enregistrés par les modules d'extension en BDD."""
        repo = ProductRepository(self)
        db_types = await repo.get_all_template_types()
        return [t.to_dict() for t in db_types]

    async def register_product_type(self, slug: str, name: str, description: str = "", module_name: str = ""):
        """Enregistre et synchronise en BDD un nouveau type de modèle de produit pour un module."""
        repo = ProductRepository(self)
        await repo.create_or_update_template_type(
            slug=slug,
            name=name,
            description=description,
            module_name=module_name or self.name
        )
        return await self.get_product_types()


    def _register_actions(self):
        """Expose les actions utilisables par les autres modules métiers (Ventes, POS, Hôtellerie...)."""
        self.add_action("get_product_price", self.action_get_product_price)
        self.add_action("get_products_catalog", self.action_get_products_catalog)
        self.add_action("get_product_by_id", self.action_get_product_by_id)
        self.add_action("get_product_by_sku", self.action_get_product_by_sku)
        self.add_action("create_or_update_product", self.action_create_or_update_product)
        self.add_action("get_categories", self.action_get_categories)
        self.add_action("register_product_type", self.action_register_product_type)
        self.add_action("get_product_types", self.action_get_product_types)

    # ── Implémentation des Hooks Actions ───────────────────────────────────
    async def action_register_product_type(self, payload: dict):
        """Action permettant aux autres modules d'enregistrer leur propre type de produit en BDD."""
        slug = payload.get("slug")
        name = payload.get("name")
        description = payload.get("description", "")
        module_name = payload.get("module_name") or payload.get("module", "")
        if not slug or not name:
            raise ValueError("slug et name sont obligatoires")
        return await self.register_product_type(slug, name, description=description, module_name=module_name)

    async def action_get_product_types(self, payload: dict = None):
        """Retourne la liste complète des types de produits synchronisés en BDD."""
        return await self.get_product_types()

    async def action_get_product_price(self, payload: dict):
        """Demande le calcul du prix effectif remisé d'un produit pour une agence."""
        product_id = payload.get("product_id")
        branch_id = payload.get("branch_id")
        if not product_id or not branch_id:
            raise ValueError("product_id et branch_id sont obligatoires")
        pricing_service = PricingService(self)
        return await pricing_service.calculate_product_effective_price(product_id, branch_id)

    async def action_get_products_catalog(self, payload: dict):
        """Retourne la liste des produits actifs du catalogue avec filtres facultatifs."""
        repo = ProductRepository(self)
        products = await repo.get_all_products(filters={"active_only": True, "search": payload.get("search")})
        return [p.to_dict() for p in products]

    async def action_get_product_by_id(self, payload: dict):
        """Retourne les détails complets d'un produit."""
        product_id = payload.get("product_id")
        repo = ProductRepository(self)
        prod = await repo.get_product_by_id(product_id)
        return prod.to_dict() if prod else None

    async def action_get_categories(self, payload: dict):
        """Retourne la liste des catégories de produits."""
        repo = ProductRepository(self)
        categories = await repo.get_all_categories(active_only=True)
        return [c.to_dict() for c in categories]

    async def action_create_or_update_product(self, payload: dict):
        """Action permettant aux autres modules d'enregistrer ou mettre à jour un produit et son tarif en BDD."""
        if not payload or not isinstance(payload, dict):
            raise ValueError("Payload invalide pour create_or_update_product")
        repo = ProductRepository(self)
        prod = await repo.create_or_update_product_by_sku(payload)
        return prod.to_dict() if prod else None

    async def action_get_product_by_sku(self, payload: dict):
        """Action permettant de rechercher un produit par son SKU."""
        sku = payload.get("sku") if isinstance(payload, dict) else None
        if not sku:
            return None
        repo = ProductRepository(self)
        prod = await repo.get_product_by_sku(sku)
        return prod.to_dict() if prod else None


module = MelodiProductModule(
    name="melodi_product",
    router_name="melodi_product"
)
