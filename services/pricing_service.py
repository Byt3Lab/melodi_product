from datetime import datetime
from typing import Optional, Dict, Any
from ..repositories.product_repository import ProductRepository


class PricingService:
    """Service de calcul de tarification dynamique et de résolution des promotions."""

    def __init__(self, module):
        self.module = module
        self.repo = ProductRepository(module)

    async def calculate_product_effective_price(
        self,
        product_id: str,
        branch_id: str,
        uom_id: Optional[str] = None,
        order_qty: float = 1.0,
        target_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        if target_date is None:
            target_date = datetime.utcnow()

        product = await self.repo.get_product_by_id(product_id)
        if not product:
            raise ValueError(f"Produit introuvable (id={product_id})")

        base_price = float(product.base_price or 0.0)

        # 1. Traitement de l'UOM et calcul de la quantité atomique
        uom_obj = None
        if uom_id:
            uom_obj = await self.repo.get_uom_by_id(uom_id)
        elif product.template and product.template.uom_id:
            uom_obj = await self.repo.get_uom_by_id(product.template.uom_id)

        ratio_to_base = float(uom_obj.ratio_to_base or 1.0) if uom_obj else 1.0
        atomic_qty = float(order_qty or 1.0) * ratio_to_base

        # 2. Contexte géographique de l'agence
        geo_info = await self._get_branch_geo_context(branch_id)

        # 3. Résolution du prix unitaire (Volume > Vue SQL v_active_branch_prices > Base)
        volume_rule = await self.repo.find_matching_volume_price(product_id, branch_id, atomic_qty, geo_info)

        if volume_rule:
            unit_price = float(volume_rule.discount_unit_price)
            price_source = "volume"
        else:
            view_data = await self.repo.get_standard_branch_price_from_view(product_id, branch_id)
            if view_data and view_data.get("standard_price") is not None:
                unit_price = float(view_data["standard_price"])
                price_source = view_data.get("price_source", "standard")
            else:
                unit_price = base_price
                price_source = "base"

        subtotal_before_discount = round(atomic_qty * unit_price, 2)

        # 4. Application des promotions actives
        all_active_promos = await self.repo.get_all_promotions(active_only=True)
        matching_promos = []

        for promo in all_active_promos:
            if promo.start_date <= target_date <= promo.end_date:
                if promo.max_usage_limit is not None and (promo.current_usage_count or 0) >= promo.max_usage_limit:
                    continue

                has_products = len(promo.products) > 0
                has_categories = len(promo.categories) > 0

                if has_products or has_categories:
                    product_matched = any(p.id == product_id for p in promo.products)
                    category_matched = False
                    if has_categories and product.template and product.template.category_id:
                        prod_cat_id = product.template.category_id
                        category_matched = any(c.id == prod_cat_id for c in promo.categories)

                    if not (product_matched or category_matched):
                        continue

                score = self._evaluate_promo_geo_score(promo, branch_id, geo_info)
                if score >= 0:
                    matching_promos.append((score, promo))

        matching_promos.sort(key=lambda x: x[0], reverse=True)

        applied_promo = None
        discount_amount = 0.0
        working_price = unit_price

        if matching_promos:
            best_score, promo_obj = matching_promos[0]
            if promo_obj.discount_type == "percentage":
                discount_amount = round(working_price * (float(promo_obj.discount_value) / 100.0), 2)
            elif promo_obj.discount_type == "fixed_amount":
                discount_amount = min(working_price, float(promo_obj.discount_value))

            applied_promo = promo_obj.to_dict()

        effective_unit_price = max(0.0, round(working_price - discount_amount, 2))
        total_line_amount = round(atomic_qty * effective_unit_price, 2)

        return {
            "product_id": product.id,
            "sku": product.sku,
            "template_name": product.template.name if product.template else None,
            "branch_id": branch_id,
            "uom_id": uom_obj.id if uom_obj else None,
            "uom_name": uom_obj.name if uom_obj else None,
            "ratio_to_base": ratio_to_base,
            "order_qty": order_qty,
            "atomic_qty": atomic_qty,
            "price_source": price_source,
            "base_price": base_price,
            "unit_price": unit_price,
            "effective_unit_price": effective_unit_price,
            "discount_per_unit": discount_amount,
            "subtotal_before_discount": subtotal_before_discount,
            "total_line_amount": total_line_amount,
            "applied_promotion": applied_promo,
            "calculated_at": target_date.isoformat(),
        }

    async def _get_branch_geo_context(self, branch_id: str) -> Dict[str, Optional[str]]:
        """Récupère les identifiants de pays, région et ville d'une agence (via le module base)."""
        geo_info = {"city_id": None, "region_id": None, "country_id": None}
        try:
            async with self.module.app.db.get_session() as session:
                from sqlalchemy import select
                from sqlalchemy.orm import selectinload
                from modules.melodi_branches.models.branch_model import BranchModel
                from modules.melodi_geo.models.geo_model import CityModel, RegionModel
                stmt = (
                    select(BranchModel)
                    .options(selectinload(BranchModel.city_ref).selectinload(CityModel.region))
                    .where(BranchModel.branch_id == branch_id)
                )
                branch = (await session.execute(stmt)).scalar_one_or_none()
                if branch:
                    geo_info["city_id"] = branch.city_id
                    if branch.city_ref:
                        geo_info["region_id"] = branch.city_ref.region_id
                        if branch.city_ref.region:
                            geo_info["country_id"] = branch.city_ref.region.country_id
        except Exception as e:
            self.module.log(f"Erreur lors de la récupération de la géographie de l'agence {branch_id}: {e}")
        return geo_info

    def _evaluate_promo_geo_score(
        self, promo, branch_id: str, geo_info: Dict[str, Optional[str]]
    ) -> int:
        """
        Calcule un score de pertinence géographique (-1 si invalide) :
        4: Branche exacte
        3: Ville exacte
        2: Région exacte
        1: Pays exact
        0: Promotion globale (aucun critère géographique spécifié)
        """
        if promo.branch_id:
            return 4 if promo.branch_id == branch_id else -1

        if promo.city_id:
            return 3 if geo_info.get("city_id") and promo.city_id == geo_info["city_id"] else -1

        if promo.region_id:
            return 2 if geo_info.get("region_id") and promo.region_id == geo_info["region_id"] else -1

        if promo.country_id:
            return 1 if geo_info.get("country_id") and promo.country_id == geo_info["country_id"] else -1

        return 0  # Globale
