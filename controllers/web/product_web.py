from __future__ import annotations

from core.page_builder import Component, Page
from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.components import admin_layout


class ProductWebController:
    """Contrôleur Web SPA pour MELODI Catalogue (/admin/melodi_product/). Zéro requête DB."""

    @staticmethod
    @require_permission("melodi_product.product:read")
    async def index(request: Request, response: Response):
        content = Component(module_name="melodi_product", name="product_shell")
        content.add_template("spa/product_shell.html")
        page = Page("MELODI Catalogue", admin_layout(content))
        return await response.render_page(page)
