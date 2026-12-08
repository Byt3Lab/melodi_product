from __future__ import annotations

import json
import re
import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from modules.melodi_product.config import ProductConfig
from modules.melodi_product.repositories.product_repository import ProductRepository


DEFAULT_UOMS: list[dict[str, str]] = [
    {"code": "UNIT", "name": "Unité", "symbol": "u"},
    {"code": "HOUR", "name": "Heure", "symbol": "h"},
    {"code": "DAY", "name": "Jour", "symbol": "j"},
    {"code": "MONTH", "name": "Mois", "symbol": "mois"},
    {"code": "YEAR", "name": "Année", "symbol": "an"},
    {"code": "KG", "name": "Kilogramme", "symbol": "kg"},
]

DEFAULT_CATEGORIES: list[dict[str, str]] = [
    {"code": "SERVICES", "name": "Services & Prestations", "description": "Prestations intellectuelles, services, frais de dossier."},
    {"code": "MEMBERSHIPS", "name": "Cotisations & Adhésions", "description": "Cotisations annuelles, abonnements, cartes de membre."},
    {"code": "GOODS", "name": "Marchandises & Produits", "description": "Articles physiques, fournitures, produits dérivés."},
    {"code": "TRAINING", "name": "Formations & Événements", "description": "Ateliers, séminaires, conférences, frais pédagogiques."},
]


class ProductError(Exception):
    status_code = 400
    code = "PRODUCT_ERROR"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None, details: dict | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details or {}


class ProductValidationError(ProductError):
    status_code = 400
    code = "VALIDATION_FAILED"


class ProductNotFoundError(ProductError):
    status_code = 404
    code = "NOT_FOUND"


class ProductVetoError(ProductError):
    status_code = 409
    code = "DELETE_RESTRICTED"


class ProductService:
    def __init__(self, module: Any) -> None:
        self.module = module
        self.repo = ProductRepository(module)

    async def _emit_event(self, event_name: str, payload: dict[str, Any]) -> None:
        try:
            await self.module.notify_event_listener(event_name, payload)
        except Exception:
            pass
        event_bus = getattr(getattr(self.module, "app", None), "event_bus", None)
        if event_bus and hasattr(event_bus, "publish"):
            try:
                await event_bus.publish(self.module.dirname, event_name, payload)
            except Exception:
                pass

    async def _run_before_delete(self, hook_name: str, entity: Any, entity_id: Any, session: Any) -> None:
        payload = {
            "entity": entity,
            "entity_id": entity_id,
            "session": session,
            "allowed": True,
            "reason": None,
        }
        result = await self.module.execute_filter(hook_name, payload)
        if isinstance(result, dict) and result.get("allowed", True) is False:
            raise ProductVetoError(
                result.get("reason")
                or "Suppression refusée : ce produit est référencé par un autre module."
            )

    def _dec(self, value: Any, default: str = "0") -> Decimal:
        try:
            return Decimal(str(default if value in (None, "") else value))
        except (InvalidOperation, TypeError, ValueError):
            raise ProductValidationError(f"Valeur numérique invalide : {value}")

    async def get_stats(self) -> dict[str, int]:
        return await self.repo.get_stats()

    # ─── Categories & UoMs ─────────────────────────────────────────────────────

    async def list_categories(self, **kwargs: Any) -> dict[str, Any]:
        items, total = await self.repo.list_categories(**kwargs)
        return {"items": [c.to_dict() for c in items], "total": total}

    async def save_category(self, payload: dict[str, Any], *, cat_id_override: int | None = None) -> dict[str, Any]:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ProductValidationError("Le nom de la catégorie est requis.")
        code = str(payload.get("code") or re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")).strip().upper()
        data = {
            "code": code,
            "name": name,
            "description": str(payload.get("description") or "").strip() or None,
            "parent_id": int(payload["parent_id"]) if payload.get("parent_id") not in (None, "") else None,
            "is_active": bool(payload.get("is_active", True)),
            "source_module": str(payload.get("source_module") or ProductConfig.DEFAULT_SOURCE_MODULE).strip(),
            "source_reference": str(payload.get("source_reference") or "").strip() or None,
        }
        target_id = cat_id_override if cat_id_override is not None else payload.get("id")
        if target_id not in (None, ""):
            updated = await self.repo.update_category(int(target_id), data)
            if not updated:
                raise ProductNotFoundError(f"Catégorie introuvable : {target_id}")
            return updated.to_dict()
        return (await self.repo.create_category(data)).to_dict()

    async def delete_category(self, cat_id: int) -> dict[str, Any]:
        cid = int(cat_id)
        async with self.module.app.db.get_session() as session:
            async with session.begin():
                entity = await self.repo.get_category(cid, session=session)
                if not entity:
                    raise ProductNotFoundError(f"Catégorie introuvable : {cid}")
                await self._run_before_delete("product_category.before_delete", entity, cid, session)
                await self.repo.delete_category(cid, session=session)
        return {"id": cid, "deleted": True}

    async def list_uoms(self, *, active_only: bool = False) -> list[dict[str, Any]]:
        rows = await self.repo.list_uoms(active_only=active_only)
        return [u.to_dict() for u in rows]

    async def save_uom(self, payload: dict[str, Any]) -> dict[str, Any]:
        code = str(payload.get("code") or "").strip().upper()
        name = str(payload.get("name") or "").strip()
        symbol = str(payload.get("symbol") or code).strip()
        if not code or not name:
            raise ProductValidationError("code et name sont requis.")
        return (await self.repo.create_uom({"code": code, "name": name, "symbol": symbol, "is_active": True})).to_dict()

    # ─── Products CRUD ─────────────────────────────────────────────────────────

    async def list_products(self, **kwargs: Any) -> dict[str, Any]:
        items, total = await self.repo.list_products(**kwargs)
        return {"items": [p.to_dict() for p in items], "total": total}

    async def get_product(self, product_id: str) -> dict[str, Any]:
        pid = str(product_id or "").strip()
        if not pid:
            raise ProductValidationError("product_id requis.")
        obj = await self.repo.get_product(pid) or await self.repo.get_product_by_sku(pid)
        if not obj:
            raise ProductNotFoundError(f"Produit introuvable : {pid}")
        return obj.to_dict(include_rules=True)

    async def save_product(self, payload: dict[str, Any], *, product_id_override: str | None = None) -> dict[str, Any]:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ProductValidationError("Le nom du produit/service est requis.", details={"name": ["Champ requis"]})

        sku = str(payload.get("sku") or f"SKU-{uuid.uuid4().hex[:6]}").strip().upper()
        product_type = str(payload.get("product_type") or "service").strip().lower()
        if product_type not in ProductConfig.VALID_TYPES:
            raise ProductValidationError(f"product_type invalide ({ProductConfig.VALID_TYPES}).")

        unit_price = self._dec(payload.get("unit_price"), "0")
        cost_price = self._dec(payload.get("cost_price"), "0")
        tax_rate = self._dec(payload.get("tax_rate"), "0")
        if unit_price < 0 or cost_price < 0:
            raise ProductValidationError("unit_price et cost_price doivent être >= 0.")

        currency_code = str(payload.get("currency_code") or ProductConfig.DEFAULT_CURRENCY).strip().upper()
        metadata = payload.get("metadata")
        metadata_json = json.dumps(metadata, ensure_ascii=False) if isinstance(metadata, (dict, list)) else None

        data = {
            "sku": sku,
            "barcode": str(payload.get("barcode") or "").strip() or None,
            "name": name,
            "description": str(payload.get("description") or "").strip() or None,
            "product_type": product_type,
            "category_id": int(payload["category_id"]) if payload.get("category_id") not in (None, "") else None,
            "uom_id": int(payload["uom_id"]) if payload.get("uom_id") not in (None, "") else None,
            "unit_price": unit_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            "cost_price": cost_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            "currency_code": currency_code,
            "tax_code": str(payload.get("tax_code") or "").strip().upper() or None,
            "tax_rate": tax_rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
            "branch_id": str(payload.get("branch_id") or "").strip() or None,
            "image_media_id": str(payload.get("image_media_id") or "").strip() or None,
            "is_sellable": bool(payload.get("is_sellable", True)),
            "is_purchasable": bool(payload.get("is_purchasable", False)),
            "track_inventory": bool(payload.get("track_inventory", False)),
            "is_active": bool(payload.get("is_active", True)),
            "source_module": str(payload.get("source_module") or ProductConfig.DEFAULT_SOURCE_MODULE).strip(),
            "source_entity_type": str(payload.get("source_entity_type") or "").strip() or None,
            "source_entity_id": str(payload.get("source_entity_id") or "").strip() or None,
            "source_reference": str(payload.get("source_reference") or "").strip() or None,
            "source_url": str(payload.get("source_url") or "").strip() or None,
            "metadata_json": metadata_json,
        }

        target_id = str(product_id_override or payload.get("id") or "").strip()
        if target_id:
            existing = await self.repo.get_product(target_id)
            if existing:
                updated = await self.repo.update_product(target_id, data)
                result = updated.to_dict(include_rules=True)
                await self._emit_event("product.updated", result)
                return result

        new_id = target_id or f"prd_{uuid.uuid4().hex[:12]}"
        created = await self.repo.create_product({"id": new_id, **data})
        result = created.to_dict(include_rules=True)
        await self._emit_event("product.created", result)
        return result

    async def delete_product(self, product_id: str) -> dict[str, Any]:
        pid = str(product_id or "").strip()
        if not pid:
            raise ProductValidationError("product_id requis.")
        async with self.module.app.db.get_session() as session:
            async with session.begin():
                entity = await self.repo.get_product(pid, session=session)
                if not entity:
                    raise ProductNotFoundError(f"Produit introuvable : {pid}")
                await self._run_before_delete("product.before_delete", entity, pid, session)
                await self.repo.delete_product(pid, session=session)
        await self._emit_event("product.deleted", {"id": pid})
        return {"id": pid, "deleted": True}

    # ─── Pricing Resolver ──────────────────────────────────────────────────────

    async def resolve_price(self, product_id: str, *, quantity: float | str = 1, branch_id: str | None = None) -> dict[str, Any]:
        obj = await self.repo.get_product(product_id) or await self.repo.get_product_by_sku(product_id)
        if not obj:
            raise ProductNotFoundError(f"Produit introuvable : {product_id}")

        qty = self._dec(quantity, "1")
        if qty <= 0:
            raise ProductValidationError("quantity doit être > 0.")

        base_price = Decimal(str(obj.unit_price))
        best_price = base_price
        applied_rule = None

        for rule in obj.price_rules or []:
            if not rule.is_active:
                continue
            if rule.branch_id and branch_id and rule.branch_id != branch_id:
                continue
            if rule.branch_id and not branch_id:
                continue
            if qty < Decimal(str(rule.min_quantity)):
                continue

            if rule.price is not None:
                candidate = Decimal(str(rule.price))
            else:
                disc = Decimal(str(rule.discount_percent or 0))
                candidate = base_price * (Decimal("1") - disc / Decimal("100"))

            if candidate < best_price:
                best_price = candidate
                applied_rule = rule.name

        unit_eff = best_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line_total = (unit_eff * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "product_id": obj.id,
            "sku": obj.sku,
            "name": obj.name,
            "quantity": float(qty),
            "base_unit_price": float(base_price),
            "effective_unit_price": float(unit_eff),
            "line_total": float(line_total),
            "currency_code": obj.currency_code,
            "tax_code": obj.tax_code,
            "tax_rate": float(obj.tax_rate),
            "applied_rule": applied_rule,
        }

    async def resolve_batch(self, product_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not product_ids:
            return {}
        rows, _ = await self.repo.list_products(ids=product_ids, limit=len(product_ids) + 10)
        return {p.id: p.to_dict() for p in rows}

    async def seed_defaults(self) -> dict[str, int]:
        created = {"uoms": 0, "categories": 0}
        for item in DEFAULT_UOMS:
            if not await self.repo.get_uom_by_code(item["code"]):
                await self.repo.create_uom({**item, "is_active": True})
                created["uoms"] += 1
        for item in DEFAULT_CATEGORIES:
            if not await self.repo.get_category_by_code(item["code"]):
                await self.repo.create_category(
                    {
                        **item,
                        "is_active": True,
                        "source_module": ProductConfig.DEFAULT_SOURCE_MODULE,
                        "source_reference": "seed_defaults",
                    }
                )
                created["categories"] += 1
        return created
