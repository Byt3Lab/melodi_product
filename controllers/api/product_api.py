from __future__ import annotations

from typing import Any

from core.routing import Request, Response
from core.routing.decorator import require_permission
from modules.melodi_product.config import ProductConfig
from modules.melodi_product.services import ProductError, ProductService


class ProductAPIController:
    """Contrôleur API REST JSON autonome pour `melodi_product`."""

    @staticmethod
    def _get_service(request: Request) -> ProductService:
        module = getattr(request, "module", None) or request.app.module_manager.modules.get("melodi_product")
        if module and getattr(module, "product_service", None):
            return module.product_service
        return ProductService(module)

    @staticmethod
    async def _read_json(request: Request) -> dict[str, Any]:
        if hasattr(request, "get_json"):
            data = request.get_json()
            if hasattr(data, "__await__"):
                data = await data
            return data if isinstance(data, dict) else {}
        data = getattr(request, "json", None)
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _query(request: Request) -> dict[str, Any]:
        return getattr(request, "args", None) or getattr(request, "query", None) or {}

    @staticmethod
    def _parse_pagination(q: dict[str, Any]) -> tuple[int, int]:
        try:
            limit = int(q.get("limit", ProductConfig.DEFAULT_LIMIT))
        except (TypeError, ValueError):
            limit = ProductConfig.DEFAULT_LIMIT
        try:
            offset = int(q.get("offset", 0))
        except (TypeError, ValueError):
            offset = 0
        return limit, offset

    @staticmethod
    def _error_response(response: Response, exc: Exception):
        if isinstance(exc, ProductError):
            return response.render_json(
                {"success": False, "error": {"code": exc.code, "message": exc.message, "details": exc.details}},
                status_code=exc.status_code,
            )
        return response.render_json(
            {"success": False, "error": {"code": "INTERNAL_ERROR", "message": str(exc)}},
            status_code=500,
        )

    @staticmethod
    @require_permission("melodi_product.product:read")
    async def stats(request: Request, response: Response):
        try:
            data = await ProductAPIController._get_service(request).get_stats()
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:read")
    async def list_products(request: Request, response: Response):
        try:
            q = ProductAPIController._query(request)
            limit, offset = ProductAPIController._parse_pagination(q)
            res = await ProductAPIController._get_service(request).list_products(
                search=q.get("search") or q.get("q") or None,
                product_type=q.get("product_type") or None,
                category_id=int(q["category_id"]) if q.get("category_id") else None,
                source_module=q.get("source_module") or None,
                branch_id=q.get("branch_id") or None,
                limit=limit,
                offset=offset,
            )
            return response.render_json(
                {"success": True, "data": res["items"], "meta": {"total": res["total"], "limit": limit, "offset": offset}}
            )
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:read")
    async def get_product(request: Request, response: Response):
        try:
            pid = request.params.get("product_id") or ProductAPIController._query(request).get("product_id")
            data = await ProductAPIController._get_service(request).get_product(str(pid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:write")
    async def save_product(request: Request, response: Response):
        try:
            body = await ProductAPIController._read_json(request)
            override = request.params.get("product_id")
            data = await ProductAPIController._get_service(request).save_product(body, product_id_override=override)
            return response.render_json({"success": True, "data": data}, status_code=200 if override else 201)
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:write")
    async def delete_product(request: Request, response: Response):
        try:
            q = ProductAPIController._query(request)
            pid = request.params.get("product_id") or q.get("product_id") or q.get("id")
            data = await ProductAPIController._get_service(request).delete_product(str(pid or ""))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:read")
    async def list_categories(request: Request, response: Response):
        try:
            res = await ProductAPIController._get_service(request).list_categories(limit=200)
            return response.render_json({"success": True, "data": res["items"], "meta": {"total": res["total"]}})
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:write")
    async def save_category(request: Request, response: Response):
        try:
            body = await ProductAPIController._read_json(request)
            raw_override = request.params.get("category_id")
            override = int(raw_override) if raw_override is not None else None
            data = await ProductAPIController._get_service(request).save_category(body, cat_id_override=override)
            return response.render_json({"success": True, "data": data}, status_code=200 if override else 201)
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:write")
    async def delete_category(request: Request, response: Response):
        try:
            raw_id = request.params.get("category_id") or ProductAPIController._query(request).get("category_id")
            data = await ProductAPIController._get_service(request).delete_category(int(raw_id))
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:read")
    async def list_uoms(request: Request, response: Response):
        try:
            items = await ProductAPIController._get_service(request).list_uoms()
            return response.render_json({"success": True, "data": items})
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:write")
    async def save_uom(request: Request, response: Response):
        try:
            body = await ProductAPIController._read_json(request)
            data = await ProductAPIController._get_service(request).save_uom(body)
            return response.render_json({"success": True, "data": data}, status_code=201)
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:read")
    async def resolve_price(request: Request, response: Response):
        try:
            body = await ProductAPIController._read_json(request)
            data = await ProductAPIController._get_service(request).resolve_price(
                str(body.get("product_id") or ""),
                quantity=body.get("quantity", 1),
                branch_id=body.get("branch_id"),
            )
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)

    @staticmethod
    @require_permission("melodi_product.product:write")
    async def seed_defaults(request: Request, response: Response):
        try:
            data = await ProductAPIController._get_service(request).seed_defaults()
            return response.render_json({"success": True, "data": data})
        except Exception as exc:
            return ProductAPIController._error_response(response, exc)
