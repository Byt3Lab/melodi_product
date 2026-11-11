import inspect
import json
import uuid
from datetime import datetime
from typing import Optional, Any

from core.routing import Request, Response
from core.routing.decorator import require_permission
from ..repositories.product_repository import ProductRepository
from ..services.pricing_service import PricingService


class CannotDeleteEntityError(Exception):
    """Exception levée lorsqu'un module dépendant oppose son veto à la suppression d'une entité."""
    pass


class ProductAPIController:
    """Contrôleurs REST API d'administration pour le module melodi_product couvrant les 10 domaines du catalogue."""

    # ── HELPERS COMMUNS ───────────────────────────────────────────────────
    @staticmethod
    async def _get_payload(request: Request) -> dict:
        """Extrait de manière sécurisée les données JSON ou Form de la requête."""
        data = getattr(request, "json", None)
        if not data and hasattr(request, "get_json") and callable(request.get_json):
            res = request.get_json()
            data = await res if inspect.isawaitable(res) else res
        if not data and hasattr(request, "form") and request.form:
            data = dict(request.form)
        return data or {}

    @staticmethod
    def _get_id(request: Request, payload: dict = None, param_name: str = "id") -> Optional[str]:
        """Extrait un identifiant depuis l'URL, les query params ou le corps JSON."""
        params = getattr(request, "params", {}) or {}
        query = getattr(request, "query", {}) or {}
        val = params.get(param_name) or query.get(param_name)
        if not val and payload and isinstance(payload, dict):
            val = payload.get(param_name) or payload.get("id")
        return str(val).strip() if val is not None and str(val).strip() != "" else None

    @staticmethod
    def _success(response: Response, data: Any = None, message: str = None, status: int = 200):
        """Enveloppe standardisée de succès pour l'ensemble des réponses REST."""
        body = {"status": "success", "success": True, "data": data}
        if message:
            body["message"] = message
        return response.send_json(body, status=status)

    @staticmethod
    def _error(response: Response, message: str, status: int = 400, data: Any = None):
        """Enveloppe standardisée d'erreur."""
        body = {"status": "error", "success": False, "message": message, "error": message}
        if data is not None:
            body["data"] = data
        return response.send_json(body, status=status)

    # ── 1. DASHBOARD STATS ─────────────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_dashboard_stats(request: Request, response: Response):
        """GET /api/melodi_product/dashboard/stats: Métriques agrégées et activité récente."""
        repo = ProductRepository(request.module)
        limit = int(request.query.get("limit") or 10)
        try:
            stats = await repo.get_dashboard_stats(limit=limit)
            return ProductAPIController._success(response, data=stats)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    # ── 2. PRODUCTS & VARIANTS ─────────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_products(request: Request, response: Response):
        """GET /api/melodi_product/products: Liste paginée des déclinaisons de produits."""
        repo = ProductRepository(request.module)
        page = max(1, int(request.query.get("page") or 1))
        per_page = min(100, max(1, int(request.query.get("per_page") or 20)))
        search = request.query.get("search")
        template_id = request.query.get("template_id")
        active_only = request.query.get("active_only") in ("true", "1", True)

        filters = {}
        if search:
            filters["search"] = search
        if template_id:
            filters["template_id"] = template_id
        if active_only:
            filters["active_only"] = True

        result = await repo.get_products_paginated(filters=filters, page=page, per_page=per_page)
        return ProductAPIController._success(response, data=result)

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_product_detail(request: Request, response: Response):
        """GET /api/melodi_product/products/<id>: Détail d'une déclinaison produit."""
        product_id = ProductAPIController._get_id(request)
        if not product_id:
            return ProductAPIController._error(response, "Identifiant du produit requis.", status=400)

        repo = ProductRepository(request.module)
        product = await repo.get_product_by_id(product_id)
        if not product:
            return ProductAPIController._error(response, "Produit introuvable.", status=404)

        return ProductAPIController._success(response, data=product.to_dict())

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_product(request: Request, response: Response):
        """POST /api/melodi_product/products/save: Création ou mise à jour d'un produit."""
        payload = await ProductAPIController._get_payload(request)
        product_id = ProductAPIController._get_id(request, payload)
        repo = ProductRepository(request.module)

        template_id = payload.get("template_id")
        sku = payload.get("sku")
        base_price_raw = payload.get("base_price")

        if not product_id and (not template_id or not sku):
            return ProductAPIController._error(response, "Les champs 'template_id' et 'sku' sont obligatoires.", status=400)

        if base_price_raw is not None:
            try:
                base_price = float(base_price_raw)
                if base_price < 0:
                    return ProductAPIController._error(response, "Le prix de base ne peut pas être négatif.", status=400)
                payload["base_price"] = base_price
            except (ValueError, TypeError):
                return ProductAPIController._error(response, "Valeur de base_price invalide.", status=400)

        try:
            if product_id:
                product = await repo.update_product(product_id, payload)
                if not product:
                    return ProductAPIController._error(response, "Produit introuvable.", status=404)
                status_code = 200
                message = "Produit mis à jour avec succès."
            else:
                existing_sku = await repo.get_product_by_sku(sku)
                if existing_sku:
                    return ProductAPIController._error(response, f"Un produit avec le SKU '{sku}' existe déjà.", status=400)
                product = await repo.create_product(payload, attribute_value_ids=payload.get("attribute_value_ids"))
                status_code = 201
                message = "Produit créé avec succès."

            # Événement asynchrone post-commit sur l'event_bus
            if hasattr(request.module.app, "event_bus") and request.module.app.event_bus:
                event_name = "product.updated" if product_id else "product.created"
                await request.module.app.event_bus.publish("melodi_product", event_name, {"product_id": product.id, "sku": product.sku})

            return ProductAPIController._success(response, data=product.to_dict(), message=message, status=status_code)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def delete_product(request: Request, response: Response):
        """
        POST /api/melodi_product/products/delete (ou DELETE /api/melodi_product/products/<id>).
        Exécute le filter hook transactionnel 'product.before_delete' per AGENTS.md §3.1
        avec rollback atomique en cas de veto d'un module dépendant.
        """
        payload = await ProductAPIController._get_payload(request)
        product_id = ProductAPIController._get_id(request, payload)
        if not product_id:
            return ProductAPIController._error(response, "Identifiant du produit requis.", status=400)

        repo = ProductRepository(request.module)

        try:
            async with repo.get_session() as session:
                async with session.begin():
                    product = await repo.get_product_by_id(product_id, session=session)
                    if not product:
                        return ProductAPIController._error(response, "Produit introuvable.", status=404)

                    filter_payload = {
                        "entity": product,
                        "entity_id": product_id,
                        "session": session,
                        "allowed": True,
                        "reason": None,
                    }

                    # Exécution séquentielle du Filter Hook (simulation FK virtuelle)
                    res_filter = await request.module.execute_filter("product.before_delete", filter_payload)

                    if not res_filter.get("allowed", True):
                        reason = res_filter.get("reason") or "La suppression a été refusée par une règle de dépendance."
                        raise CannotDeleteEntityError(reason)

                    # Suppression SQL dans la même transaction
                    await repo.delete_product(product_id, session=session)

            # Événement asynchrone post-commit
            if hasattr(request.module.app, "event_bus") and request.module.app.event_bus:
                await request.module.app.event_bus.publish("melodi_product", "product.deleted", {"product_id": product_id})

            return ProductAPIController._success(response, message=f"Produit {product_id} supprimé avec succès.")
        except CannotDeleteEntityError as cde:
            return ProductAPIController._error(response, str(cde), status=400)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    # ── 3. TEMPLATES & TYPES ───────────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_templates(request: Request, response: Response):
        """GET /api/melodi_product/templates: Liste filtrable des modèles de produits."""
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        category_id = request.query.get("category_id")
        brand_id = request.query.get("brand_id")
        product_type = request.query.get("product_type")

        templates = await repo.get_all_templates(filters={
            "search": search,
            "category_id": category_id,
            "brand_id": brand_id,
            "product_type": product_type,
        })
        items = [t.to_dict() for t in templates]
        return ProductAPIController._success(response, data={"items": items, "total": len(items)})

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_template_detail(request: Request, response: Response):
        """GET /api/melodi_product/templates/<id>: Fiche détaillée d'un modèle."""
        tmpl_id = ProductAPIController._get_id(request)
        if not tmpl_id:
            return ProductAPIController._error(response, "Identifiant du modèle requis.", status=400)

        repo = ProductRepository(request.module)
        tmpl = await repo.get_template_by_id(tmpl_id)
        if not tmpl:
            return ProductAPIController._error(response, "Modèle introuvable.", status=404)

        return ProductAPIController._success(response, data=tmpl.to_dict())

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_template_types(request: Request, response: Response):
        """GET /api/melodi_product/templates/types: Types de modèles enregistrés."""
        repo = ProductRepository(request.module)
        types = await repo.get_all_template_types()
        return ProductAPIController._success(response, data=[tt.to_dict() for tt in types])

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_template(request: Request, response: Response):
        """POST /api/melodi_product/templates/save: Création ou mise à jour d'un modèle."""
        payload = await ProductAPIController._get_payload(request)
        tmpl_id = ProductAPIController._get_id(request, payload)
        repo = ProductRepository(request.module)

        name = payload.get("name")
        uom_id = payload.get("uom_id")

        if not name or not str(name).strip():
            return ProductAPIController._error(response, "Le nom du modèle est obligatoire.", status=400)
        if not uom_id:
            return ProductAPIController._error(response, "L'unité de mesure (uom_id) est obligatoire.", status=400)

        # Parse JSON translations & media si transmis sous forme de string
        if isinstance(payload.get("translations"), str):
            try:
                payload["translations"] = json.loads(payload["translations"])
            except Exception:
                payload["translations"] = {}

        if isinstance(payload.get("media"), str):
            try:
                payload["media"] = json.loads(payload["media"])
            except Exception:
                payload["media"] = []

        try:
            attribute_ids = payload.get("attribute_ids")
            if tmpl_id:
                tmpl = await repo.update_template(tmpl_id, payload, attribute_ids=attribute_ids)
                if not tmpl:
                    return ProductAPIController._error(response, "Modèle introuvable.", status=404)
                return ProductAPIController._success(response, data=tmpl.to_dict(), message="Modèle mis à jour avec succès.", status=200)
            else:
                tmpl = await repo.create_template(payload, attribute_ids=attribute_ids)
                return ProductAPIController._success(response, data=tmpl.to_dict(), message="Modèle créé avec succès.", status=201)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def delete_template(request: Request, response: Response):
        """POST /api/melodi_product/templates/delete: Suppression d'un modèle."""
        payload = await ProductAPIController._get_payload(request)
        tmpl_id = ProductAPIController._get_id(request, payload)
        if not tmpl_id:
            return ProductAPIController._error(response, "Identifiant du modèle requis.", status=400)

        repo = ProductRepository(request.module)
        tmpl = await repo.get_template_by_id(tmpl_id)
        if not tmpl:
            return ProductAPIController._error(response, "Modèle introuvable.", status=404)

        if tmpl.variants and len(tmpl.variants) > 0:
            return ProductAPIController._error(response, "Impossible de supprimer un modèle contenant des déclinaisons existantes.", status=400)

        try:
            await repo.delete_template(tmpl_id)
            return ProductAPIController._success(response, message="Modèle supprimé avec succès.")
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=400)

    # ── 4. CATEGORIES ──────────────────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_categories(request: Request, response: Response):
        """GET /api/melodi_product/categories: Arborescence des catégories."""
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        active_only = request.query.get("active_only") in ("true", "1", True)

        categories = await repo.get_all_categories(active_only=active_only)
        if search:
            s = search.lower()
            categories = [c for c in categories if s in c.name.lower() or (c.code and s in c.code.lower())]

        return ProductAPIController._success(response, data=[c.to_dict() for c in categories])

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_category_detail(request: Request, response: Response):
        """GET /api/melodi_product/categories/<id>: Détail d'une catégorie."""
        cat_id = ProductAPIController._get_id(request)
        if not cat_id:
            return ProductAPIController._error(response, "Identifiant de la catégorie requis.", status=400)

        repo = ProductRepository(request.module)
        cat = await repo.get_category_by_id(cat_id)
        if not cat:
            return ProductAPIController._error(response, "Catégorie introuvable.", status=404)

        return ProductAPIController._success(response, data=cat.to_dict())

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_category(request: Request, response: Response):
        """POST /api/melodi_product/categories/save: Création ou mise à jour d'une catégorie."""
        payload = await ProductAPIController._get_payload(request)
        cat_id = ProductAPIController._get_id(request, payload)
        repo = ProductRepository(request.module)

        name = payload.get("name")
        code = payload.get("code")
        parent_id = payload.get("parent_id")

        if not name or not str(name).strip():
            return ProductAPIController._error(response, "Le nom de la catégorie est obligatoire.", status=400)
        if not code or not str(code).strip():
            return ProductAPIController._error(response, "Le code de la catégorie est obligatoire.", status=400)

        # Vérification anti-référence circulaire
        if cat_id and parent_id and str(parent_id) == str(cat_id):
            return ProductAPIController._error(response, "Une catégorie ne peut pas être son propre parent.", status=400)

        # Parse JSON translations & media
        if isinstance(payload.get("translations"), str):
            try:
                payload["translations"] = json.loads(payload["translations"])
            except Exception:
                payload["translations"] = {}

        if isinstance(payload.get("media"), str):
            try:
                payload["media"] = json.loads(payload["media"])
            except Exception:
                payload["media"] = []

        try:
            if cat_id:
                category = await repo.update_category(cat_id, payload)
                if not category:
                    return ProductAPIController._error(response, "Catégorie introuvable.", status=404)
                return ProductAPIController._success(response, data=category.to_dict(), message="Catégorie mise à jour avec succès.", status=200)
            else:
                category = await repo.create_category(payload)
                return ProductAPIController._success(response, data=category.to_dict(), message="Catégorie créée avec succès.", status=201)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def delete_category(request: Request, response: Response):
        """POST /api/melodi_product/categories/delete: Suppression d'une catégorie."""
        payload = await ProductAPIController._get_payload(request)
        cat_id = ProductAPIController._get_id(request, payload)
        if not cat_id:
            return ProductAPIController._error(response, "Identifiant de la catégorie requis.", status=400)

        repo = ProductRepository(request.module)
        cat = await repo.get_category_by_id(cat_id)
        if not cat:
            return ProductAPIController._error(response, "Catégorie introuvable.", status=404)

        try:
            await repo.delete_category(cat_id)
            return ProductAPIController._success(response, message="Catégorie supprimée avec succès.")
        except ValueError as ve:
            return ProductAPIController._error(response, str(ve), status=400)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    # ── 5. BRANDS ──────────────────────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_brands(request: Request, response: Response):
        """GET /api/melodi_product/brands: Référentiel des marques."""
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        active_only = request.query.get("active_only") in ("true", "1", True)

        brands = await repo.get_all_brands(active_only=active_only)
        if search:
            s = search.lower()
            brands = [b for b in brands if s in b.name.lower() or (b.code and s in b.code.lower())]

        return ProductAPIController._success(response, data=[b.to_dict() for b in brands])

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_brand_detail(request: Request, response: Response):
        """GET /api/melodi_product/brands/<id>: Détail d'une marque."""
        brand_id = ProductAPIController._get_id(request)
        if not brand_id:
            return ProductAPIController._error(response, "Identifiant de la marque requis.", status=400)

        repo = ProductRepository(request.module)
        brand = await repo.get_brand_by_id(brand_id)
        if not brand:
            return ProductAPIController._error(response, "Marque introuvable.", status=404)

        return ProductAPIController._success(response, data=brand.to_dict())

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_brand(request: Request, response: Response):
        """POST /api/melodi_product/brands/save: Création ou mise à jour d'une marque."""
        payload = await ProductAPIController._get_payload(request)
        brand_id = ProductAPIController._get_id(request, payload)
        repo = ProductRepository(request.module)

        name = payload.get("name")
        if not name or not str(name).strip():
            return ProductAPIController._error(response, "Le nom de la marque est obligatoire.", status=400)

        try:
            if brand_id:
                brand = await repo.update_brand(brand_id, payload)
                if not brand:
                    return ProductAPIController._error(response, "Marque introuvable.", status=404)
                return ProductAPIController._success(response, data=brand.to_dict(), message="Marque mise à jour avec succès.", status=200)
            else:
                brand = await repo.create_brand(payload)
                return ProductAPIController._success(response, data=brand.to_dict(), message="Marque créée avec succès.", status=201)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def delete_brand(request: Request, response: Response):
        """POST /api/melodi_product/brands/delete: Suppression d'une marque."""
        payload = await ProductAPIController._get_payload(request)
        brand_id = ProductAPIController._get_id(request, payload)
        if not brand_id:
            return ProductAPIController._error(response, "Identifiant de la marque requis.", status=400)

        repo = ProductRepository(request.module)
        brand = await repo.get_brand_by_id(brand_id)
        if not brand:
            return ProductAPIController._error(response, "Marque introuvable.", status=404)

        try:
            await repo.delete_brand(brand_id)
            return ProductAPIController._success(response, message="Marque supprimée avec succès.")
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    # ── 6. ATTRIBUTES & VALUES ─────────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_attributes(request: Request, response: Response):
        """GET /api/melodi_product/attributes: Liste des attributs et leurs valeurs."""
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        attributes = await repo.get_all_attributes()
        if search:
            s = search.lower()
            attributes = [a for a in attributes if s in a.name.lower()]

        return ProductAPIController._success(response, data=[a.to_dict() for a in attributes])

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_attribute_detail(request: Request, response: Response):
        """GET /api/melodi_product/attributes/<id>: Détail d'un attribut."""
        attr_id = ProductAPIController._get_id(request)
        if not attr_id:
            return ProductAPIController._error(response, "Identifiant de l'attribut requis.", status=400)

        repo = ProductRepository(request.module)
        attr = await repo.get_attribute_by_id(attr_id)
        if not attr:
            return ProductAPIController._error(response, "Attribut introuvable.", status=404)

        return ProductAPIController._success(response, data=attr.to_dict())

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_attribute(request: Request, response: Response):
        """POST /api/melodi_product/attributes/save: Création ou mise à jour d'un attribut."""
        payload = await ProductAPIController._get_payload(request)
        attr_id = ProductAPIController._get_id(request, payload)
        repo = ProductRepository(request.module)

        name = payload.get("name")
        if not name or not str(name).strip():
            return ProductAPIController._error(response, "Le nom de l'attribut est obligatoire.", status=400)

        code = payload.get("code") or None
        values = payload.get("values", [])
        if isinstance(values, str):
            values = [v.strip() for v in values.split(",") if v.strip()]

        try:
            if attr_id:
                attr = await repo.update_attribute(attr_id, payload)
                if not attr:
                    return ProductAPIController._error(response, "Attribut introuvable.", status=404)
                return ProductAPIController._success(response, data=attr.to_dict(), message="Attribut mis à jour avec succès.", status=200)
            else:
                attr = await repo.create_attribute(name, code=code)
                for val in values:
                    await repo.add_attribute_value(attr.id, str(val))
                attr = await repo.get_attribute_by_id(attr.id)
                return ProductAPIController._success(response, data=attr.to_dict(), message="Attribut créé avec succès.", status=201)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def add_attribute_value(request: Request, response: Response):
        """POST /api/melodi_product/attributes/<id>/values: Ajout d'une valeur d'attribut."""
        payload = await ProductAPIController._get_payload(request)
        attr_id = ProductAPIController._get_id(request, payload, param_name="id")
        value = payload.get("value")

        if not attr_id or not value or not str(value).strip():
            return ProductAPIController._error(response, "L'identifiant d'attribut et la valeur sont requis.", status=400)

        repo = ProductRepository(request.module)
        attr = await repo.get_attribute_by_id(attr_id)
        if not attr:
            return ProductAPIController._error(response, "Attribut introuvable.", status=404)

        try:
            val_obj = await repo.add_attribute_value(attr_id, str(value).strip())
            return ProductAPIController._success(response, data=val_obj.to_dict(), message="Valeur ajoutée avec succès.", status=201)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def delete_attribute(request: Request, response: Response):
        """POST /api/melodi_product/attributes/delete: Suppression d'un attribut."""
        payload = await ProductAPIController._get_payload(request)
        attr_id = ProductAPIController._get_id(request, payload)
        if not attr_id:
            return ProductAPIController._error(response, "Identifiant de l'attribut requis.", status=400)

        repo = ProductRepository(request.module)
        attr = await repo.get_attribute_by_id(attr_id)
        if not attr:
            return ProductAPIController._error(response, "Attribut introuvable.", status=404)

        try:
            await repo.delete_attribute(attr_id)
            return ProductAPIController._success(response, message="Attribut supprimé avec succès.")
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def delete_attribute_value(request: Request, response: Response):
        """POST /api/melodi_product/attributes/values/delete: Suppression d'une valeur d'attribut."""
        payload = await ProductAPIController._get_payload(request)
        value_id = ProductAPIController._get_id(request, payload, param_name="id") or payload.get("value_id")
        if not value_id:
            return ProductAPIController._error(response, "Identifiant de la valeur d'attribut requis.", status=400)

        repo = ProductRepository(request.module)
        deleted = await repo.delete_attribute_value(value_id)
        if not deleted:
            return ProductAPIController._error(response, "Valeur d'attribut introuvable.", status=404)

        return ProductAPIController._success(response, message="Valeur d'attribut supprimée avec succès.")

    # ── 7. UNITS OF MEASURE (UOM) ──────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_uoms(request: Request, response: Response):
        """GET /api/melodi_product/uom: Liste des unités de mesure."""
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        uoms = await repo.get_all_uoms()
        if search:
            s = search.lower()
            uoms = [u for u in uoms if s in u.name.lower()]

        return ProductAPIController._success(response, data=[u.to_dict() for u in uoms])

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_uom_detail(request: Request, response: Response):
        """GET /api/melodi_product/uom/<id>: Détail d'une unité de mesure."""
        uom_id = ProductAPIController._get_id(request)
        if not uom_id:
            return ProductAPIController._error(response, "Identifiant de l'unité de mesure requis.", status=400)

        repo = ProductRepository(request.module)
        uom = await repo.get_uom_by_id(uom_id)
        if not uom:
            return ProductAPIController._error(response, "Unité de mesure introuvable.", status=404)

        return ProductAPIController._success(response, data=uom.to_dict())

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_uom_categories(request: Request, response: Response):
        """GET /api/melodi_product/uom_categories: Catégories d'unités de mesure."""
        repo = ProductRepository(request.module)
        categories = await repo.get_all_uom_categories()
        return ProductAPIController._success(response, data=[c.to_dict() for c in categories])

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_uom(request: Request, response: Response):
        """POST /api/melodi_product/uom/save: Création ou mise à jour d'une unité de mesure."""
        payload = await ProductAPIController._get_payload(request)
        uom_id = ProductAPIController._get_id(request, payload)
        repo = ProductRepository(request.module)

        name = payload.get("name")
        if not name or not str(name).strip():
            return ProductAPIController._error(response, "Le nom de l'unité est obligatoire.", status=400)

        if "ratio_to_base" in payload:
            try:
                ratio = float(payload["ratio_to_base"])
                if ratio <= 0:
                    return ProductAPIController._error(response, "Le ratio par rapport à l'unité de base doit être supérieur à 0.", status=400)
                payload["ratio_to_base"] = ratio
            except (ValueError, TypeError):
                return ProductAPIController._error(response, "Ratio invalide.", status=400)

        try:
            if uom_id:
                uom = await repo.update_uom(uom_id, payload)
                if not uom:
                    return ProductAPIController._error(response, "Unité de mesure introuvable.", status=404)
                return ProductAPIController._success(response, data=uom.to_dict(), message="Unité mise à jour avec succès.", status=200)
            else:
                uom = await repo.create_uom(payload)
                return ProductAPIController._success(response, data=uom.to_dict(), message="Unité créée avec succès.", status=201)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_uom_category(request: Request, response: Response):
        """POST /api/melodi_product/uom_categories/save: Création ou mise à jour d'une catégorie d'UOM."""
        payload = await ProductAPIController._get_payload(request)
        cat_id = ProductAPIController._get_id(request, payload)
        repo = ProductRepository(request.module)

        name = payload.get("name")
        if not name or not str(name).strip():
            return ProductAPIController._error(response, "Le nom de la catégorie d'unité est obligatoire.", status=400)

        try:
            if cat_id:
                cat = await repo.update_uom_category(cat_id, name)
                if not cat:
                    return ProductAPIController._error(response, "Catégorie d'unité introuvable.", status=404)
                return ProductAPIController._success(response, data=cat.to_dict(), message="Catégorie d'unité mise à jour avec succès.", status=200)
            else:
                cat = await repo.create_uom_category(
                    name=name,
                    base_uom_id=payload.get("base_uom_id"),
                    uom_ids=payload.get("uom_ids"),
                )
                return ProductAPIController._success(response, data=cat.to_dict(), message="Catégorie d'unité créée avec succès.", status=201)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def delete_uom(request: Request, response: Response):
        """POST /api/melodi_product/uom/delete: Suppression d'une unité de mesure (avec contrôle d'usage)."""
        payload = await ProductAPIController._get_payload(request)
        uom_id = ProductAPIController._get_id(request, payload)
        if not uom_id:
            return ProductAPIController._error(response, "Identifiant de l'unité requis.", status=400)

        repo = ProductRepository(request.module)
        uom = await repo.get_uom_by_id(uom_id)
        if not uom:
            return ProductAPIController._error(response, "Unité de mesure introuvable.", status=404)

        try:
            await repo.delete_uom(uom_id)
            return ProductAPIController._success(response, message="Unité de mesure supprimée avec succès.")
        except ValueError as ve:
            return ProductAPIController._error(response, str(ve), status=400)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def delete_uom_category(request: Request, response: Response):
        """POST /api/melodi_product/uom_categories/delete: Suppression d'une catégorie d'unité."""
        payload = await ProductAPIController._get_payload(request)
        cat_id = ProductAPIController._get_id(request, payload)
        if not cat_id:
            return ProductAPIController._error(response, "Identifiant de la catégorie requis.", status=400)

        repo = ProductRepository(request.module)
        deleted = await repo.delete_uom_category(cat_id)
        if not deleted:
            return ProductAPIController._error(response, "Catégorie d'unité introuvable.", status=404)

        return ProductAPIController._success(response, message="Catégorie d'unité supprimée avec succès.")

    # ── 8. STANDARD & BRANCH PRICES ────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_prices(request: Request, response: Response):
        """GET /api/melodi_product/prices: Liste des règles tarifaires géographiques."""
        repo = ProductRepository(request.module)
        product_id = request.query.get("product_id")
        branch_id = request.query.get("branch_id")
        target_level = request.query.get("target_level")
        search = request.query.get("search")
        limit = int(request.query.get("limit") or 100)

        prices = await repo.get_product_prices(
            product_id=product_id,
            branch_id=branch_id,
            target_level=target_level,
            search=search,
            limit=limit,
        )
        items = [p.to_dict() for p in prices]
        return ProductAPIController._success(response, data={"items": items, "total": len(items)})

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def get_price_history(request: Request, response: Response):
        """GET /api/melodi_product/prices/history: Historique des modifications de prix."""
        repo = ProductRepository(request.module)
        limit = int(request.query.get("limit") or 10)
        history = await repo.get_price_history(limit=limit)
        return ProductAPIController._success(response, data=[h.to_dict() for h in history])

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def update_branch_price(request: Request, response: Response):
        """POST /api/melodi_product/branch_prices/update: Modification du prix spécifique d'une agence."""
        payload = await ProductAPIController._get_payload(request)
        branch_id = payload.get("branch_id")
        product_id = payload.get("product_id")
        selling_price_raw = payload.get("selling_price")
        reason = payload.get("reason")
        is_available = payload.get("is_available") not in ("false", False, "off")

        if not branch_id or not product_id or selling_price_raw is None:
            return ProductAPIController._error(response, "Les paramètres branch_id, product_id et selling_price sont requis.", status=400)

        try:
            selling_price = float(selling_price_raw)
            if selling_price < 0:
                return ProductAPIController._error(response, "Le prix de vente ne peut pas être négatif.", status=400)
        except (ValueError, TypeError):
            return ProductAPIController._error(response, "Valeur de selling_price invalide.", status=400)

        user_raw = request.get_session("user_payload")
        user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})
        changed_by = user.get("user_id") or user.get("username") or "system"

        repo = ProductRepository(request.module)
        try:
            price_obj = await repo.set_branch_price(
                branch_id=branch_id,
                product_id=product_id,
                selling_price=selling_price,
                changed_by=changed_by,
                is_available=is_available,
                reason=reason,
            )

            # Notifier via l'action inter-module et l'event_bus
            await request.module.notify_event_listener(
                "on_price_changed",
                {"branch_id": branch_id, "product_id": product_id, "new_price": selling_price},
            )
            if hasattr(request.module.app, "event_bus") and request.module.app.event_bus:
                await request.module.app.event_bus.publish(
                    "melodi_product",
                    "product.price_changed",
                    {"product_id": product_id, "branch_id": branch_id, "selling_price": selling_price},
                )

            return ProductAPIController._success(response, data=price_obj.to_dict(), message="Prix d'agence mis à jour avec succès.")
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def save_price(request: Request, response: Response):
        """POST /api/melodi_product/prices/save: Création ou mise à jour d'une règle de prix géographique."""
        payload = await ProductAPIController._get_payload(request)
        product_id = payload.get("product_id")
        selling_price_raw = payload.get("selling_price")

        if not product_id:
            return ProductAPIController._error(response, "Le paramètre 'product_id' est obligatoire.", status=400)
        if selling_price_raw is None:
            return ProductAPIController._error(response, "Le paramètre 'selling_price' est obligatoire.", status=400)

        try:
            selling_price = float(selling_price_raw)
            if selling_price < 0:
                return ProductAPIController._error(response, "Le prix ne peut pas être négatif.", status=400)
            payload["selling_price"] = selling_price
        except (ValueError, TypeError):
            return ProductAPIController._error(response, "Valeur de selling_price invalide.", status=400)

        repo = ProductRepository(request.module)
        try:
            is_new = not bool(payload.get("id"))
            price_obj = await repo.set_product_price(payload)
            status_code = 201 if is_new else 200
            return ProductAPIController._success(response, data=price_obj.to_dict(), message="Règle de prix enregistrée avec succès.", status=status_code)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def delete_price(request: Request, response: Response):
        """POST /api/melodi_product/prices/delete: Suppression d'une règle de prix."""
        payload = await ProductAPIController._get_payload(request)
        price_id = ProductAPIController._get_id(request, payload)
        if not price_id:
            return ProductAPIController._error(response, "Identifiant de la règle de prix requis.", status=400)

        repo = ProductRepository(request.module)
        price_obj = await repo.get_product_price_by_id(price_id)
        if not price_obj:
            return ProductAPIController._error(response, "Règle de prix introuvable.", status=404)

        try:
            await repo.delete_product_price(price_id)
            return ProductAPIController._success(response, message="Règle de prix supprimée avec succès.")
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:read")
    async def calculate_price(request: Request, response: Response):
        """GET /api/melodi_product/products/calculate_price: Calcul du prix effectif dynamique."""
        product_id = request.query.get("product_id")
        branch_id = request.query.get("branch_id")
        uom_id = request.query.get("uom_id")
        quantity_raw = request.query.get("quantity") or 1.0

        if not product_id or not branch_id:
            return ProductAPIController._error(response, "Les paramètres product_id et branch_id sont requis.", status=400)

        try:
            quantity = float(quantity_raw)
            if quantity <= 0:
                return ProductAPIController._error(response, "La quantité doit être strictement positive.", status=400)
        except (ValueError, TypeError):
            return ProductAPIController._error(response, "Quantité invalide.", status=400)

        pricing_service = PricingService(request.module)
        try:
            result = await pricing_service.calculate_product_effective_price(
                product_id=product_id,
                branch_id=branch_id,
                uom_id=uom_id,
                order_qty=quantity,
            )
            return ProductAPIController._success(response, data=result)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    # ── 9. VOLUME PRICES ───────────────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_volume_prices(request: Request, response: Response):
        """GET /api/melodi_product/volume_prices: Liste des règles de prix au volume."""
        repo = ProductRepository(request.module)
        product_id = request.query.get("product_id")
        branch_id = request.query.get("branch_id")
        target_level = request.query.get("target_level")
        search = request.query.get("search")

        volume_prices = await repo.get_volume_prices(
            product_id=product_id,
            branch_id=branch_id,
            target_level=target_level,
            search=search,
        )
        return ProductAPIController._success(response, data=[vp.to_dict() for vp in volume_prices])

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_volume_price_detail(request: Request, response: Response):
        """GET /api/melodi_product/volume_prices/<id>: Détail d'une règle de prix au volume."""
        vp_id = ProductAPIController._get_id(request)
        if not vp_id:
            return ProductAPIController._error(response, "Identifiant du prix au volume requis.", status=400)

        repo = ProductRepository(request.module)
        vp = await repo.get_volume_price_by_id(vp_id)
        if not vp:
            return ProductAPIController._error(response, "Règle de prix au volume introuvable.", status=404)

        return ProductAPIController._success(response, data=vp.to_dict())

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def save_volume_price(request: Request, response: Response):
        """POST /api/melodi_product/volume_prices/save: Création ou mise à jour d'un palier quantitatif."""
        payload = await ProductAPIController._get_payload(request)
        product_id = payload.get("product_id")
        min_qty_raw = payload.get("min_quantity")
        unit_price_raw = payload.get("discount_unit_price")

        if not product_id:
            return ProductAPIController._error(response, "Le champ 'product_id' est obligatoire.", status=400)
        if min_qty_raw is None or unit_price_raw is None:
            return ProductAPIController._error(response, "Les champs 'min_quantity' et 'discount_unit_price' sont obligatoires.", status=400)

        try:
            min_quantity = float(min_qty_raw)
            if min_quantity <= 0:
                return ProductAPIController._error(response, "La quantité minimale doit être supérieure à zéro.", status=400)
            payload["min_quantity"] = min_quantity

            discount_unit_price = float(unit_price_raw)
            if discount_unit_price < 0:
                return ProductAPIController._error(response, "Le prix unitaire remisé ne peut pas être négatif.", status=400)
            payload["discount_unit_price"] = discount_unit_price
        except (ValueError, TypeError):
            return ProductAPIController._error(response, "Quantité ou prix invalide.", status=400)

        repo = ProductRepository(request.module)
        try:
            is_new = not bool(payload.get("id"))
            vp = await repo.set_volume_price(payload)
            status_code = 201 if is_new else 200
            return ProductAPIController._success(response, data=vp.to_dict(), message="Palier de volume enregistré avec succès.", status=status_code)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def delete_volume_price(request: Request, response: Response):
        """POST /api/melodi_product/volume_prices/delete: Suppression d'une règle de prix au volume."""
        payload = await ProductAPIController._get_payload(request)
        vp_id = ProductAPIController._get_id(request, payload)
        if not vp_id:
            return ProductAPIController._error(response, "Identifiant du prix au volume requis.", status=400)

        repo = ProductRepository(request.module)
        vp = await repo.get_volume_price_by_id(vp_id)
        if not vp:
            return ProductAPIController._error(response, "Règle de prix au volume introuvable.", status=404)

        try:
            await repo.delete_volume_price(vp_id)
            return ProductAPIController._success(response, message="Règle de prix au volume supprimée avec succès.")
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    # ── 10. PROMOTIONS ─────────────────────────────────────────────────────
    @staticmethod
    @require_permission("melodi_product:read")
    async def get_promotions(request: Request, response: Response):
        """GET /api/melodi_product/promotions: Liste des campagnes promotionnelles."""
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        active_only = request.query.get("active_only") in ("true", "1", True)

        promotions = await repo.get_all_promotions(active_only=active_only)
        if search:
            s = search.lower()
            promotions = [p for p in promotions if s in p.name.lower()]

        return ProductAPIController._success(response, data=[p.to_dict() for p in promotions])

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_promotion_detail(request: Request, response: Response):
        """GET /api/melodi_product/promotions/<id>: Fiche détaillée d'une promotion."""
        promo_id = ProductAPIController._get_id(request)
        if not promo_id:
            return ProductAPIController._error(response, "Identifiant de la promotion requis.", status=400)

        repo = ProductRepository(request.module)
        promo = await repo.get_promotion_by_id(promo_id)
        if not promo:
            return ProductAPIController._error(response, "Promotion introuvable.", status=404)

        return ProductAPIController._success(response, data=promo.to_dict())

    @staticmethod
    @require_permission("melodi_product:promotions")
    async def save_promotion(request: Request, response: Response):
        """POST /api/melodi_product/promotions/save: Création ou mise à jour d'une promotion."""
        payload = await ProductAPIController._get_payload(request)
        promo_id = ProductAPIController._get_id(request, payload)
        repo = ProductRepository(request.module)

        name = payload.get("name")
        discount_type = payload.get("discount_type")
        discount_value_raw = payload.get("discount_value")
        start_date_raw = payload.get("start_date")
        end_date_raw = payload.get("end_date")

        if not name or not str(name).strip():
            return ProductAPIController._error(response, "Le nom de la promotion est obligatoire.", status=400)
        if discount_type not in ("percentage", "fixed_amount"):
            return ProductAPIController._error(response, "Type de remise invalide ('percentage' ou 'fixed_amount' requis).", status=400)
        if discount_value_raw is None:
            return ProductAPIController._error(response, "La valeur de remise est obligatoire.", status=400)

        try:
            discount_value = float(discount_value_raw)
            if discount_value <= 0:
                return ProductAPIController._error(response, "La valeur de remise doit être strictement positive.", status=400)
            if discount_type == "percentage" and discount_value > 100:
                return ProductAPIController._error(response, "Le pourcentage de remise ne peut pas dépasser 100%.", status=400)
            payload["discount_value"] = discount_value
        except (ValueError, TypeError):
            return ProductAPIController._error(response, "Valeur de remise invalide.", status=400)

        # Validation des dates de validité
        try:
            if isinstance(start_date_raw, str):
                start_date = datetime.fromisoformat(start_date_raw.replace("Z", "+00:00"))
            else:
                start_date = start_date_raw

            if isinstance(end_date_raw, str):
                end_date = datetime.fromisoformat(end_date_raw.replace("Z", "+00:00"))
            else:
                end_date = end_date_raw

            if not start_date or not end_date:
                return ProductAPIController._error(response, "Les dates de début et de fin sont obligatoires.", status=400)

            if end_date <= start_date:
                return ProductAPIController._error(response, "La date de fin doit être postérieure à la date de début.", status=400)

            payload["start_date"] = start_date
            payload["end_date"] = end_date
        except Exception:
            return ProductAPIController._error(response, "Format de date invalide (format ISO attendu).", status=400)

        product_ids = payload.get("product_ids")
        category_ids = payload.get("category_ids")

        try:
            if promo_id:
                promo = await repo.update_promotion(promo_id, payload, product_ids=product_ids, category_ids=category_ids)
                if not promo:
                    return ProductAPIController._error(response, "Promotion introuvable.", status=404)
                promo = await repo.get_promotion_by_id(promo.id)
                return ProductAPIController._success(response, data=promo.to_dict(), message="Promotion mise à jour avec succès.", status=200)
            else:
                promo = await repo.create_promotion(payload, product_ids=product_ids, category_ids=category_ids)
                promo = await repo.get_promotion_by_id(promo.id)
                return ProductAPIController._success(response, data=promo.to_dict(), message="Promotion créée avec succès.", status=201)
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)

    @staticmethod
    @require_permission("melodi_product:promotions")
    async def delete_promotion(request: Request, response: Response):
        """POST /api/melodi_product/promotions/delete: Suppression d'une campagne promotionnelle."""
        payload = await ProductAPIController._get_payload(request)
        promo_id = ProductAPIController._get_id(request, payload)
        if not promo_id:
            return ProductAPIController._error(response, "Identifiant de la promotion requis.", status=400)

        repo = ProductRepository(request.module)
        promo = await repo.get_promotion_by_id(promo_id)
        if not promo:
            return ProductAPIController._error(response, "Promotion introuvable.", status=404)

        try:
            await repo.delete_promotion(promo_id)
            return ProductAPIController._success(response, message="Promotion supprimée avec succès.")
        except Exception as e:
            return ProductAPIController._error(response, str(e), status=500)
