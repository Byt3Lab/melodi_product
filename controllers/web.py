import json
import uuid
from datetime import datetime
from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout
from ..repositories.product_repository import ProductRepository


class ProductWebController:
    """Contrôleurs Web (HTML) pour la gestion d'administration du catalogue produit."""

    @staticmethod
    @require_permission("melodi_product:read")
    async def dashboard(request: Request, response: Response):
        repo = ProductRepository(request.module)
        products = await repo.get_all_products()
        templates = await repo.get_all_templates()
        categories = await repo.get_all_categories()
        brands = await repo.get_all_brands()
        promotions = await repo.get_all_promotions(active_only=True)
        recent_history = await repo.get_price_history(limit=10)

        context = {
            "products_count": len(products),
            "templates_count": len(templates),
            "categories_count": len(categories),
            "brands_count": len(brands),
            "active_promotions_count": len(promotions),
            "recent_history": [h.to_dict() for h in recent_history],
            "recent_products": [p.to_dict() for p in products[:5]],
        }

        content = Component(module_name="melodi_product", name="admin_dashboard", context=context)
        page = Page("Tableau de bord - Catalogue Produit", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:read")
    async def admin_products(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        template_id = request.query.get("template_id")
        products = await repo.get_all_products(filters={"search": search, "template_id": template_id})
        templates = await repo.get_all_templates()

        from modules.melodi_product.components import render_product_template_filter

        content = Component(module_name="melodi_product", name="admin_products", context={
            "products": [p.to_dict() for p in products],
            "templates": [t.to_dict() for t in templates],
            "active_search": search,
            "active_template_id": template_id,
        })
        content.add(
            render_product_template_filter(
                selected_template=template_id,
                param_name="template_id",
                style_type="modal",
                mode="submit",
                filter_id="products_template_filter",
            ),
            "template_filter"
        )
        page = Page("Produits & Variations", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:write")
    async def admin_product_form(request: Request, response: Response):
        repo = ProductRepository(request.module)
        product_id = request.query.get("id")

        if request.method == "POST":
            form = request.form
            attributes_raw = form.get("attributes_json") or "{}"
            try:
                attributes_json = json.loads(attributes_raw) if isinstance(attributes_raw, str) else attributes_raw
            except Exception:
                attributes_json = {}

            data = {
                "template_id": form.get("template_id"),
                "sku": form.get("sku"),
                "base_price": float(form.get("base_price") or 0.0),
                "account_code": form.get("account_code") or None,
                "attributes_json": attributes_json,
                "is_active": form.get("is_active") != "off",
            }

            if product_id:
                await repo.update_product(product_id, data)
                await request.module.notify_event_listener("on_product_updated", {"product_id": product_id})
            else:
                new_prod = await repo.create_product(data)
                product_id = new_prod.id
                await request.module.notify_event_listener("on_product_created", {"product_id": product_id, "sku": new_prod.sku})

            return response.redirect("/admin/melodi_product/products")

        product = await repo.get_product_by_id(product_id) if product_id else None
        templates = await repo.get_all_templates()
        attributes = await repo.get_all_attributes()

        content = Component(module_name="melodi_product", name="admin_product_form", context={
            "product": product.to_dict() if product else None,
            "templates": [t.to_dict() for t in templates],
            "attributes": [a.to_dict() for a in attributes],
        })
        page = Page("Édition de Produit / Variation", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:read")
    async def admin_templates(request: Request, response: Response):
        repo = ProductRepository(request.module)
        search = request.query.get("search")
        category_id = request.query.get("category_id")
        brand_id = request.query.get("brand_id")

        templates = await repo.get_all_templates(filters={"search": search, "category_id": category_id, "brand_id": brand_id})
        categories = await repo.get_all_categories()
        brands = await repo.get_all_brands()

        from modules.melodi_product.components import render_category_filter, render_brand_filter

        content = Component(module_name="melodi_product", name="admin_templates", context={
            "templates": [t.to_dict() for t in templates],
            "categories": [c.to_dict() for c in categories],
            "brands": [b.to_dict() for b in brands],
            "active_search": search,
            "active_category_id": category_id,
            "active_brand_id": brand_id,
        })
        content.add(
            render_category_filter(
                selected_category=category_id,
                param_name="category_id",
                style_type="modal",
                mode="submit",
                filter_id="tmpl_category_filter",
            ),
            "category_filter"
        )
        content.add(
            render_brand_filter(
                selected_brand=brand_id,
                param_name="brand_id",
                style_type="modal",
                mode="submit",
                filter_id="tmpl_brand_filter",
            ),
            "brand_filter"
        )
        page = Page("Modèles de Produits (Templates)", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:write")
    async def admin_template_form(request: Request, response: Response):
        repo = ProductRepository(request.module)
        template_id = request.query.get("id")

        if request.method == "POST":
            form = request.form
            translations_raw = form.get("translations") or "{}"
            media_raw = form.get("media") or "[]"
            attribute_ids = form.get_list("attribute_ids") if hasattr(form, "get_list") else []
            if not attribute_ids and form.get("attribute_ids"):
                attribute_ids = [aid.strip() for aid in form.get("attribute_ids").split(",") if aid.strip()]

            try:
                translations = json.loads(translations_raw) if isinstance(translations_raw, str) else translations_raw
            except Exception:
                translations = {}

            try:
                media = json.loads(media_raw) if isinstance(media_raw, str) else media_raw
            except Exception:
                if isinstance(media_raw, str) and media_raw.strip():
                    media = [m.strip() for m in media_raw.split(",") if m.strip()]
                else:
                    media = []

            data = {
                "code": form.get("code") or None,
                "name": form.get("name"),
                "description": form.get("description") or None,
                "product_type": form.get("product_type") or None,
                "category_id": form.get("category_id") or None,
                "brand_id": form.get("brand_id") or None,
                "uom_id": form.get("uom_id"),
                "translations": translations,
                "media": media,
                "is_active": form.get("is_active") != "off",
            }

            if template_id:
                await repo.update_template(template_id, data, attribute_ids)
            else:
                await repo.create_template(data, attribute_ids)

            return response.redirect("/admin/melodi_product/templates")

        tmpl = await repo.get_template_by_id(template_id) if template_id else None
        categories = await repo.get_all_categories()
        brands = await repo.get_all_brands()
        uoms = await repo.get_all_uom()
        attributes = await repo.get_all_attributes()
        product_types = await request.module.get_product_types()

        from base.components import render_branch_filter, render_geo_filter, render_media_picker
        from modules.melodi_product.components import render_category_filter, render_brand_filter

        content = Component(module_name="melodi_product", name="admin_template_form", context={
            "template": tmpl.to_dict() if tmpl else None,
            "categories": [c.to_dict() for c in categories],
            "brands": [b.to_dict() for b in brands],
            "uoms": [u.to_dict() for u in uoms],
            "attributes": [a.to_dict() for a in attributes],
            "product_types": product_types,
        })
        content.add(
            render_category_filter(
                selected_category=tmpl.category_id if tmpl else None,
                param_name="category_id",
                style_type="modal",
                mode="event",
                allow_all=False,
                label="Catégorie",
                filter_id="form_tpl_category_filter",
            ),
            "category_filter"
        )
        content.add(
            render_brand_filter(
                selected_brand=tmpl.brand_id if tmpl else None,
                param_name="brand_id",
                style_type="modal",
                mode="event",
                allow_all=False,
                label="Marque",
                filter_id="form_tpl_brand_filter",
            ),
            "brand_filter"
        )

        initial_media_ids = []
        if tmpl and tmpl.media:
            if isinstance(tmpl.media, list):
                initial_media_ids = [m.get("media_id") if isinstance(m, dict) else str(m) for m in tmpl.media if m]
            elif isinstance(tmpl.media, str):
                initial_media_ids = [tmpl.media]

        content.add(
            render_media_picker(
                selected_media_ids=initial_media_ids,
                selected_media_id=initial_media_ids[0] if initial_media_ids else None,
                param_name="media",
                label="Galerie Média & Bannières du Modèle",
                is_multi=True,
                filter_id="form_tpl_media_picker",
            ),
            "media_picker"
        )

        page = Page("Édition de Modèle de Produit", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:write")
    async def admin_categories(request: Request, response: Response):
        repo = ProductRepository(request.module)
        if request.method == "POST":
            form = request.form
            cat_id = form.get("id")
            translations_raw = form.get("translations") or "{}"
            media_raw = form.get("media") or "[]"

            try:
                translations = json.loads(translations_raw) if isinstance(translations_raw, str) else translations_raw
            except Exception:
                translations = {}

            try:
                media = json.loads(media_raw) if isinstance(media_raw, str) else media_raw
            except Exception:
                media = []

            data = {
                "code": form.get("code"),
                "name": form.get("name"),
                "description": form.get("description") or None,
                "parent_id": form.get("parent_id") or None,
                "position": int(form.get("position") or 0),
                "translations": translations,
                "media": media,
                "is_active": form.get("is_active") != "off",
            }

            if cat_id:
                await repo.update_category(cat_id, data)
            else:
                await repo.create_category(data)

            return response.redirect("/admin/melodi_product/categories")

        categories = await repo.get_all_categories()
        content = Component(module_name="melodi_product", name="admin_categories", context={
            "categories": [c.to_dict() for c in categories]
        })
        page = Page("Catégories de Produits", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:write")
    async def admin_brands(request: Request, response: Response):
        repo = ProductRepository(request.module)
        if request.method == "POST":
            form = request.form
            brand_id = form.get("id")
            data = {
                "code": form.get("code") or None,
                "name": form.get("name"),
                "description": form.get("description") or None,
                "logo_url": form.get("logo_url") or None,
                "is_active": form.get("is_active") != "off",
            }
            if brand_id:
                await repo.update_brand(brand_id, data)
            else:
                await repo.create_brand(data)
            return response.redirect("/admin/melodi_product/brands")

        brands = await repo.get_all_brands()
        content = Component(module_name="melodi_product", name="admin_brands", context={
            "brands": [b.to_dict() for b in brands]
        })
        page = Page("Gestion des Marques", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:write")
    async def admin_uom(request: Request, response: Response):
        repo = ProductRepository(request.module)
        if request.method == "POST":
            try:
                form = request.form
                action_type = form.get("action_type")

                if action_type == "add_category":
                    name = form.get("name")
                    base_uom_id = form.get("base_uom_id") or None
                    uom_ids = form.get_list("uom_ids") if hasattr(form, "get_list") else []
                    if not uom_ids and form.get("uom_ids"):
                        uom_ids = [uid.strip() for uid in form.get("uom_ids").split(",") if uid.strip()]
                    if name:
                        await repo.create_uom_category(name, base_uom_id=base_uom_id, uom_ids=uom_ids)

                elif action_type == "create_category_from_uom":
                    category_name = form.get("name")
                    base_uom_id = form.get("uom_id")
                    if category_name and base_uom_id:
                        await repo.create_uom_category(category_name, base_uom_id=base_uom_id)

                elif action_type == "delete_uom":
                    uom_id = form.get("id")
                    if uom_id:
                        await repo.delete_uom(uom_id)

                else:
                    uom_id = form.get("id")
                    name = form.get("name")
                    if name:
                        data = {
                            "name": name,
                            "category_id": form.get("category_id") or None,
                            "reference_uom_id": form.get("reference_uom_id") or None,
                            "uom_type": form.get("uom_type") or "base",
                            "conversion_factor": float(form.get("conversion_factor") or 1.0),
                            "is_base_unit": form.get("is_base_unit") == "on" or form.get("uom_type") == "base",
                            "ratio_to_base": float(form.get("ratio_to_base") or 1.0),
                        }
                        if uom_id:
                            await repo.update_uom(uom_id, data)
                        else:
                            await repo.create_uom(data)
            except Exception as e:
                pass
            return response.redirect("/admin/melodi_product/uom")

        uoms = await repo.get_all_uom()
        uom_categories = await repo.get_all_uom_categories()
        content = Component(module_name="melodi_product", name="admin_uom", context={
            "uoms": [u.to_dict() for u in uoms],
            "uom_categories": [c.to_dict() for c in uom_categories],
        })
        page = Page("Systèmes & Unités de Mesure (UOM)", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:write")
    async def admin_uom_categories(request: Request, response: Response):
        return await ProductWebController.admin_uom(request, response)

    @staticmethod
    @require_permission("melodi_product:write")
    async def admin_attributes(request: Request, response: Response):
        repo = ProductRepository(request.module)
        if request.method == "POST":
            form = request.form
            action_type = form.get("action_type")
            if action_type == "add_attribute":
                name = form.get("name")
                code = form.get("code") or None
                if name:
                    await repo.create_attribute(name, code=code)
            elif action_type == "add_value":
                attribute_id = form.get("attribute_id")
                value = form.get("value")
                if attribute_id and value:
                    await repo.add_attribute_value(attribute_id, value)
            return response.redirect("/admin/melodi_product/attributes")

        attributes = await repo.get_all_attributes()
        content = Component(module_name="melodi_product", name="admin_attributes", context={
            "attributes": [a.to_dict() for a in attributes]
        })
        page = Page("Attributs & Valeurs (EAV)", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def admin_branch_prices(request: Request, response: Response):
        repo = ProductRepository(request.module)

        # Extraction de l'agence active de la session utilisateur si non spécifiée dans la requête
        user_raw = request.get_session("user_payload")
        user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})
        session_branch = user.get("active_branch")

        product_id = request.query.get("product_id") or None
        target_level = request.query.get("target_level") or None
        search = request.query.get("search") or None

        branch_id_param = request.query.get("branch_id")
        if branch_id_param is not None:
            branch_id = None if branch_id_param in ["all", ""] else branch_id_param
        elif session_branch and session_branch != "all":
            branch_id = session_branch
            branch_id_param = session_branch
        else:
            branch_id = None
            branch_id_param = "all"

        if request.method == "POST":
            form = request.form
            action_type = form.get("action_type")
            if action_type == "delete_price":
                price_id = form.get("id")
                if price_id:
                    await repo.delete_product_price(price_id)
            else:
                data = {
                    "id": form.get("id") or None,
                    "product_id": form.get("product_id"),
                    "selling_price": float(form.get("selling_price") or 0.0),
                    "country_id": form.get("country_id") or None,
                    "region_id": form.get("region_id") or None,
                    "city_id": form.get("city_id") or None,
                    "branch_id": form.get("branch_id") or None,
                    "is_available": form.get("is_available") != "off",
                }
                await repo.set_product_price(data)

            # Conserver les filtres actifs lors de la redirection
            redirect_url = "/admin/melodi_product/prices"
            queryParams = []
            if product_id: queryParams.append(f"product_id={product_id}")
            if branch_id_param: queryParams.append(f"branch_id={branch_id_param}")
            if target_level: queryParams.append(f"target_level={target_level}")
            if search: queryParams.append(f"search={search}")
            if queryParams: redirect_url += "?" + "&".join(queryParams)

            return response.redirect(redirect_url)

        country_id = request.query.get("country_id") or None
        region_id = request.query.get("region_id") or None
        city_id = request.query.get("city_id") or None

        # Exclusivité stricte des filtres : un seul critère actif à la fois
        if city_id:
            branch_id = None
            branch_id_param = "all"
            country_id = None
            region_id = None
        elif region_id:
            branch_id = None
            branch_id_param = "all"
            country_id = None
            city_id = None
        elif country_id:
            branch_id = None
            branch_id_param = "all"
            region_id = None
            city_id = None
        elif branch_id:
            country_id = None
            region_id = None
            city_id = None

        raw_prices = await repo.get_product_prices(
            product_id=product_id,
            branch_id=branch_id,
            target_level=target_level,
            search=search
        )

        # Filtrage explicite pour les scopes géographiques
        if city_id:
            raw_prices = [p for p in raw_prices if p.city_id == city_id]
        elif region_id:
            raw_prices = [p for p in raw_prices if p.region_id == region_id]
        elif country_id:
            raw_prices = [p for p in raw_prices if p.country_id == country_id]
        products = await repo.get_all_products()

        # Calcul de la pagination universelle
        page_num = int(request.query.get("page") or 1)
        per_page = int(request.query.get("per_page") or 15)
        total_items = len(raw_prices)
        total_pages = max(1, (total_items + per_page - 1) // per_page)
        page_num = max(1, min(page_num, total_pages))

        paginated_prices = raw_prices[(page_num - 1) * per_page : page_num * per_page]

        selected_product = None
        if product_id:
            selected_product = next((p.to_dict() for p in products if p.id == product_id), None)

        country_id = request.query.get("country_id") or None
        region_id = request.query.get("region_id") or None
        city_id = request.query.get("city_id") or None

        active_country_name = None
        active_region_name = None
        active_city_name = None

        from sqlalchemy import select
        async with request.module.app.db.get_session() as session:
            if city_id:
                from modules.melodi_geo.models.geo_model import CityModel
                c_obj = (await session.execute(select(CityModel).where(CityModel.id == city_id))).scalar_one_or_none()
                if c_obj:
                    active_city_name = c_obj.name
            elif region_id:
                from modules.melodi_geo.models.geo_model import RegionModel
                r_obj = (await session.execute(select(RegionModel).where(RegionModel.id == region_id))).scalar_one_or_none()
                if r_obj:
                    active_region_name = r_obj.name
            elif country_id:
                from modules.melodi_geo.models.geo_model import CountryModel
                co_obj = (await session.execute(select(CountryModel).where(CountryModel.code_iso == country_id))).scalar_one_or_none()
                if co_obj:
                    active_country_name = co_obj.name

        query_params = {k: v for k, v in request.query.items()}

        from base.components import render_branch_filter, render_geo_filter, render_pagination
        from modules.melodi_product.components import render_product_filter

        content = Component(module_name="melodi_product", name="admin_branch_prices", context={
            "prices": [p.to_dict() for p in paginated_prices],
            "all_prices_count": total_items,
            "products": [p.to_dict() for p in products],
            "active_product_id": product_id,
            "selected_product": selected_product,
            "active_branch_id": branch_id_param,
            "active_country_id": country_id,
            "active_country_name": active_country_name,
            "active_region_id": region_id,
            "active_region_name": active_region_name,
            "active_city_id": city_id,
            "active_city_name": active_city_name,
            "active_search": search,
            "session_branch": session_branch,
            "current_page": page_num,
            "total_pages": total_pages,
            "total_items": total_items,
            "per_page": per_page,
            "query_params": query_params,
        })

        # Assemblage des sous-composants via le moteur de composants MELODI (core.page_builder.Component)
        content.add(
            render_product_filter(
                selected_product=product_id,
                allow_all=True,
                param_name="product_id",
                label="Produit",
                style_type="modal",
                mode="event",
                filter_id="product_filter_main",
            ),
            "product_filter"
        )
        content.add(
            render_branch_filter(
                selected_branch=branch_id_param,
                allow_all=True,
                param_name="branch_id",
                style_type="modal",
                mode="event",
            ),
            "branch_filter"
        )
        # 1. Filtre par Pays
        content.add(
            render_geo_filter(
                filter_id="geo_country_filter",
                selected_country=country_id,
                scope="country",
                style_type="modal",
                mode="event",
                title="Filtrer par Pays",
            ),
            "geo_filter_country"
        )
        # 2. Filtre par Région
        content.add(
            render_geo_filter(
                filter_id="geo_region_filter",
                selected_country=country_id,
                selected_region=region_id,
                scope="region",
                style_type="modal",
                mode="event",
                title="Filtrer par Région",
            ),
            "geo_filter_region"
        )
        # 3. Filtre par Ville
        content.add(
            render_geo_filter(
                filter_id="geo_city_filter",
                selected_country=country_id,
                selected_region=region_id,
                selected_city=city_id,
                scope="city",
                style_type="modal",
                mode="event",
                title="Filtrer par Ville",
            ),
            "geo_filter_city"
        )
        content.add(
            render_pagination(
                current_page=page_num,
                total_pages=total_pages,
                total_items=total_items,
                per_page=per_page,
                query_params=query_params,
            ),
            "pagination"
        )

        page = Page("Grille des Prix Standards", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:pricing")
    async def admin_volume_prices(request: Request, response: Response):
        repo = ProductRepository(request.module)

        user_raw = request.get_session("user_payload")
        user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})
        session_branch = user.get("active_branch")

        product_id = request.query.get("product_id") or None
        target_level = request.query.get("target_level") or None
        search = request.query.get("search") or None

        branch_id_param = request.query.get("branch_id")
        if branch_id_param is not None:
            branch_id = None if branch_id_param in ["all", ""] else branch_id_param
        elif session_branch and session_branch != "all":
            branch_id = session_branch
            branch_id_param = session_branch
        else:
            branch_id = None
            branch_id_param = "all"

        if request.method == "POST":
            form = request.form
            action_type = form.get("action_type")
            if action_type == "delete_volume_price":
                price_id = form.get("id")
                if price_id:
                    await repo.delete_volume_price(price_id)
            else:
                data = {
                    "id": form.get("id") or None,
                    "product_id": form.get("product_id"),
                    "min_quantity": float(form.get("min_quantity") or 0.0),
                    "discount_unit_price": float(form.get("discount_unit_price") or 0.0),
                    "country_id": form.get("country_id") or None,
                    "region_id": form.get("region_id") or None,
                    "city_id": form.get("city_id") or None,
                    "branch_id": form.get("branch_id") or None,
                    "is_active": form.get("is_active") != "off",
                }
                await repo.set_volume_price(data)

            redirect_url = "/admin/melodi_product/volume_prices"
            queryParams = []
            if product_id: queryParams.append(f"product_id={product_id}")
            if branch_id_param: queryParams.append(f"branch_id={branch_id_param}")
            if target_level: queryParams.append(f"target_level={target_level}")
            if search: queryParams.append(f"search={search}")
            if queryParams: redirect_url += "?" + "&".join(queryParams)

            return response.redirect(redirect_url)

        volume_prices = await repo.get_volume_prices(
            product_id=product_id,
            branch_id=branch_id,
            target_level=target_level,
            search=search
        )
        products = await repo.get_all_products()

        selected_product = None
        if product_id:
            selected_product = next((p.to_dict() for p in products if p.id == product_id), None)

        countries, regions, cities, branches = [], [], [], []
        try:
            from modules.melodi_geo.repositories.geo_repository import GeoRepository
            from modules.melodi_branches.repositories.branch_repository import BranchRepository
            geo_repo = GeoRepository(request.module)
            branch_repo = BranchRepository(request.module)
            countries = [c.to_dict() for c in await geo_repo.get_all_countries()]
            regions = [r.to_dict() for r in await geo_repo.get_all_regions()]
            cities = [ci.to_dict() for ci in await geo_repo.get_all_cities()]
            branches = [{"branch_id": b.branch_id, "name": b.name, "code": b.code} for b in await branch_repo.get_all_branches()]
        except Exception:
            pass

        content = Component(module_name="melodi_product", name="admin_volume_prices", context={
            "volume_prices": [vp.to_dict() for vp in volume_prices],
            "products": [p.to_dict() for p in products],
            "countries": countries,
            "regions": regions,
            "cities": cities,
            "branches": branches,
            "active_product_id": product_id,
            "selected_product": selected_product,
            "active_branch_id": branch_id_param,
            "active_search": search,
            "session_branch": session_branch,
        })
        from base.components import render_branch_filter, render_geo_filter
        from modules.melodi_product.components import render_product_filter

        content.add(
            render_product_filter(
                selected_product=product_id,
                param_name="product_id",
                style_type="modal",
                mode="event",
                filter_id="vp_product_filter",
            ),
            "product_filter"
        )
        content.add(
            render_branch_filter(
                selected_branch=branch_id_param,
                param_name="branch_id",
                style_type="modal",
                mode="event",
                filter_id="vp_branch_filter",
            ),
            "branch_filter"
        )
        content.add(
            render_geo_filter(
                filter_id="vp_country_filter",
                scope="country",
                style_type="modal",
                mode="event",
                title="Filtrer par Pays",
            ),
            "geo_filter_country"
        )
        content.add(
            render_geo_filter(
                filter_id="vp_region_filter",
                scope="region",
                style_type="modal",
                mode="event",
                title="Filtrer par Région",
            ),
            "geo_filter_region"
        )
        content.add(
            render_geo_filter(
                filter_id="vp_city_filter",
                scope="city",
                style_type="modal",
                mode="event",
                title="Filtrer par Ville",
            ),
            "geo_filter_city"
        )
        page = Page("Grille des Tarifs Dégressifs au Volume", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:promotions")
    async def admin_promotions(request: Request, response: Response):
        repo = ProductRepository(request.module)
        promotions = await repo.get_all_promotions()

        content = Component(module_name="melodi_product", name="admin_promotions", context={
            "promotions": [p.to_dict() for p in promotions]
        })
        page = Page("Promotions Multi-Niveaux", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("melodi_product:promotions")
    async def admin_promotion_form(request: Request, response: Response):
        repo = ProductRepository(request.module)
        promo_id = request.query.get("id")

        if request.method == "POST":
            form = request.form
            product_ids = form.get_list("product_ids") if hasattr(form, "get_list") else []
            if not product_ids and form.get("product_ids"):
                product_ids = [pid.strip() for pid in form.get("product_ids").split(",") if pid.strip()]

            category_ids = form.get_list("category_ids") if hasattr(form, "get_list") else []
            if not category_ids and form.get("category_ids"):
                category_ids = [cid.strip() for cid in form.get("category_ids").split(",") if cid.strip()]

            target_scope = form.get("target_scope") or "all"
            if target_scope == "all":
                product_ids = []
                category_ids = []
            elif target_scope == "categories":
                product_ids = []
            elif target_scope == "products":
                category_ids = []

            start_dt = datetime.fromisoformat(form.get("start_date"))
            end_dt = datetime.fromisoformat(form.get("end_date"))
            max_limit_raw = form.get("max_usage_limit")
            max_limit = int(max_limit_raw) if max_limit_raw and max_limit_raw.strip() else None

            data = {
                "name": form.get("name"),
                "country_id": form.get("country_id") or None,
                "region_id": form.get("region_id") or None,
                "city_id": form.get("city_id") or None,
                "branch_id": form.get("branch_id") or None,
                "discount_type": form.get("discount_type"),
                "discount_value": float(form.get("discount_value") or 0.0),
                "start_date": start_dt,
                "end_date": end_dt,
                "max_usage_limit": max_limit,
                "is_active": form.get("is_active") != "off",
            }

            if promo_id:
                await repo.update_promotion(promo_id, data, product_ids, category_ids)
            else:
                await repo.create_promotion(data, product_ids, category_ids)

            return response.redirect("/admin/melodi_product/promotions")

        promo = await repo.get_promotion_by_id(promo_id) if promo_id else None
        products = await repo.get_all_products()
        categories = await repo.get_all_categories()

        # Charger la hiérarchie géographique et les agences depuis le module base
        countries, regions, cities, branches = [], [], [], []
        try:
            from modules.melodi_geo.repositories.geo_repository import GeoRepository
            from modules.melodi_branches.repositories.branch_repository import BranchRepository
            geo_repo = GeoRepository(request.module)
            branch_repo = BranchRepository(request.module)
            countries = [c.to_dict() for c in await geo_repo.get_all_countries()]
            regions = [r.to_dict() for r in await geo_repo.get_all_regions()]
            cities = [ci.to_dict() for ci in await geo_repo.get_all_cities()]
            branches = [{"branch_id": b.branch_id, "name": b.name, "code": b.code} for b in await branch_repo.get_all_branches()]
        except Exception:
            pass

        content = Component(module_name="melodi_product", name="admin_promotion_form", context={
            "promotion": promo.to_dict() if promo else None,
            "products": [p.to_dict() for p in products],
            "categories": [c.to_dict() for c in categories],
            "countries": countries,
            "regions": regions,
            "cities": cities,
            "branches": branches,
        })
        page = Page("Édition de Promotion", admin_layout(content))
        return await response.render_page(page)
