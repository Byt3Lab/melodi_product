import json
from datetime import datetime
from core.routing import Request, Response
from core.routing.decorator import require_permission
from ..repositories.product_repository import ProductRepository
from ..services.pricing_service import PricingService


class ProductAPIController:
    """Contrôleurs API d'administration pour le module melodi_product."""

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_products(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        template_id = request.query.get("template_id")
        products = await repo.get_all_products(filters={"search": search, "template_id": template_id})
        return response.send_json({"status": "success", "data": [p.to_dict() for p in products]})

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_categories(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        categories = await repo.get_all_categories(active_only=True)
        if search:
            s = search.lower()
            categories = [c for c in categories if s in c.name.lower()]
        return response.send_json({"status": "success", "data": [c.to_dict() for c in categories]})

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_templates(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        category_id = request.query.get("category_id")
        brand_id = request.query.get("brand_id")
        templates = await repo.get_all_templates(filters={"search": search, "category_id": category_id, "brand_id": brand_id})
        return response.send_json({"status": "success", "data": [t.to_dict() for t in templates]})

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_brands(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        brands = await repo.get_all_brands(active_only=True)
        if search:
            s = search.lower()
            brands = [b for b in brands if s in b.name.lower()]
        return response.send_json({"status": "success", "data": [b.to_dict() for b in brands]})

    @staticmethod
    @require_permission("melodi_product:read")
    async def calculate_price(request: Request, response: Response):
        product_id = request.query.get("product_id")
        branch_id = request.query.get("branch_id")

        if not product_id or not branch_id:
            return response.json({"status": "error", "message": "Les paramètres product_id et branch_id sont requis"}, status_code=400)

        pricing_service = PricingService(request.module)
        try:
            result = await pricing_service.calculate_product_effective_price(product_id, branch_id)
            return response.json({"status": "success", "data": result})
        except Exception as e:
            return response.json({"status": "error", "message": str(e)}, status_code=500)

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def update_branch_price(request: Request, response: Response):
        form = request.form or (await request.get_json() if request.is_json else {})
        branch_id = form.get("branch_id")
        product_id = form.get("product_id")
        selling_price = form.get("selling_price")
        reason = form.get("reason")
        is_available = form.get("is_available") != "false" and form.get("is_available") != False

        if not branch_id or not product_id or selling_price is None:
            return response.json({"status": "error", "message": "Les paramètres branch_id, product_id et selling_price sont requis"}, status_code=400)

        user_raw = request.get_session("user_payload")
        user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})
        changed_by = user.get("user_id") or user.get("username") or "system"

        repo = ProductRepository(request.module)
        try:
            price_obj = await repo.set_branch_price(
                branch_id=branch_id,
                product_id=product_id,
                selling_price=float(selling_price),
                changed_by=changed_by,
                is_available=is_available,
                reason=reason,
            )
            # Notifier via l'événement inter-module
            await request.module.notify_event_listener(
                "on_price_changed",
                {"branch_id": branch_id, "product_id": product_id, "new_price": float(selling_price)},
            )
            return response.json({"status": "success", "data": price_obj.to_dict()})
        except Exception as e:
            return response.json({"status": "error", "message": str(e)}, status_code=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_category(request: Request, response: Response):
        data = request.form or (await request.get_json() if request.is_json else {})
        cat_id = data.get("id")
        repo = ProductRepository(request.module)

        # Parse JSON translations & media
        if isinstance(data.get("translations"), str):
            try:
                data["translations"] = json.loads(data["translations"])
            except Exception:
                data["translations"] = {}

        if isinstance(data.get("media"), str):
            try:
                data["media"] = json.loads(data["media"])
            except Exception:
                data["media"] = []

        try:
            if cat_id:
                category = await repo.update_category(cat_id, data)
            else:
                category = await repo.create_category(data)
            return response.json({"status": "success", "data": category.to_dict()})
        except Exception as e:
            return response.json({"status": "error", "message": str(e)}, status_code=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_brand(request: Request, response: Response):
        data = request.form or (await request.get_json() if request.is_json else {})
        brand_id = data.get("id")
        repo = ProductRepository(request.module)

        try:
            if brand_id:
                brand = await repo.update_brand(brand_id, data)
            else:
                brand = await repo.create_brand(data)
            return response.json({"status": "success", "data": brand.to_dict()})
        except Exception as e:
            return response.json({"status": "error", "message": str(e)}, status_code=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_uom(request: Request, response: Response):
        data = request.form or (await request.get_json() if request.is_json else {})
        uom_id = data.get("id")
        repo = ProductRepository(request.module)

        try:
            if uom_id:
                uom = await repo.update_uom(uom_id, data)
            else:
                uom = await repo.create_uom(data)
            return response.json({"status": "success", "data": uom.to_dict()})
        except Exception as e:
            return response.json({"status": "error", "message": str(e)}, status_code=500)

    @staticmethod
    @require_permission("melodi_product:write")
    async def save_attribute(request: Request, response: Response):
        data = request.form or (await request.get_json() if request.is_json else {})
        name = data.get("name")
        code = data.get("code") or None
        values = data.get("values", [])
        if isinstance(values, str):
            values = [v.strip() for v in values.split(",") if v.strip()]

        repo = ProductRepository(request.module)
        try:
            attr = await repo.create_attribute(name, code=code)
            for val in values:
                await repo.add_attribute_value(attr.id, val)
            return response.json({"status": "success", "data": attr.to_dict()})
        except Exception as e:
            return response.json({"status": "error", "message": str(e)}, status_code=500)

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_uoms(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        uoms = await repo.get_all_uoms()
        if search:
            s = search.lower()
            uoms = [u for u in uoms if s in u.name.lower()]
        return response.send_json({"status": "success", "data": [u.to_dict() for u in uoms]})

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_attributes(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        attributes = await repo.get_all_attributes()
        if search:
            s = search.lower()
            attributes = [a for a in attributes if s in a.name.lower()]
        return response.send_json({"status": "success", "data": [a.to_dict() for a in attributes]})

    @staticmethod
    @require_permission("melodi_product:read")
    async def get_promotions(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        promotions = await repo.get_all_promotions()
        if search:
            s = search.lower()
            promotions = [p for p in promotions if s in p.name.lower()]
        return response.send_json({"status": "success", "data": [p.to_dict() for p in promotions]})
