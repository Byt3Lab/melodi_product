"""
modules/melodi_product/models/product_model.py
==============================================
Modèles autonomes du catalogue produits/services/cotisations/tarifs MELODI.
- Zéro FK SQL physique inter-modules (`currency_code`, `tax_code`, `branch_id`, `image_media_id` sont logiques).
- Traçabilité d'origine complète (`source_module`, `source_entity_type`, `source_entity_id`, `source_reference`, `source_url`, `metadata_json`).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, UniqueConstraint
from core.orm.model import (
    BaseModel,
    Boolean,
    DateTime,
    Integer,
    Mapped,
    String,
    Text,
    mapped_column,
    relationship,
)
from modules.melodi_product.config import ProductConfig, ProductTables


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _loads_json(raw: str | None, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


class ProductCategoryModel(BaseModel):
    """Catégorie hiérarchique de produits/services."""

    __tablename__ = ProductTables.CATEGORIES
    __table_args__ = (
        UniqueConstraint("code", name=f"uq_{ProductTables.CATEGORIES}_code"),
        Index(f"ix_{ProductTables.CATEGORIES}_active", "is_active"),
        Index(f"ix_{ProductTables.CATEGORIES}_source_module", "source_module"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parent_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey(
            f"{ProductTables.CATEGORIES}.id",
            name=f"fk_{ProductTables.CATEGORIES}_parent_id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_module: Mapped[str] = mapped_column(
        String(80), default=ProductConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )
    source_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "parent_id": self.parent_id,
            "is_active": bool(self.is_active),
            "source_module": self.source_module,
            "source_reference": self.source_reference,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UnitOfMeasureModel(BaseModel):
    """Unité de mesure (Unité, Heure, Jour, Mois, Année, Kg, Litre...)."""

    __tablename__ = ProductTables.UOMS
    __table_args__ = (UniqueConstraint("code", name=f"uq_{ProductTables.UOMS}_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(24), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "symbol": self.symbol,
            "is_active": bool(self.is_active),
        }


class ProductModel(BaseModel):
    """Produit, Service, Cotisation, Abonnement ou Article numérique."""

    __tablename__ = ProductTables.PRODUCTS
    __table_args__ = (
        UniqueConstraint("sku", name=f"uq_{ProductTables.PRODUCTS}_sku"),
        CheckConstraint("unit_price >= 0", name=f"ck_{ProductTables.PRODUCTS}_unit_price_non_neg"),
        CheckConstraint("cost_price >= 0", name=f"ck_{ProductTables.PRODUCTS}_cost_price_non_neg"),
        Index(f"ix_{ProductTables.PRODUCTS}_type_active", "product_type", "is_active"),
        Index(f"ix_{ProductTables.PRODUCTS}_source_module", "source_module"),
        Index(f"ix_{ProductTables.PRODUCTS}_source_entity", "source_module", "source_entity_type", "source_entity_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    barcode: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    product_type: Mapped[str] = mapped_column(String(24), default="service", nullable=False)

    category_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey(
            f"{ProductTables.CATEGORIES}.id",
            name=f"fk_{ProductTables.PRODUCTS}_category_id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    uom_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey(
            f"{ProductTables.UOMS}.id",
            name=f"fk_{ProductTables.PRODUCTS}_uom_id",
            ondelete="SET NULL",
        ),
        nullable=True,
    )

    # Tarification autonome (Decimal)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0.00"), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=Decimal("0.00"), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), default=ProductConfig.DEFAULT_CURRENCY, nullable=False)
    tax_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.0000"), nullable=False)

    # Identifiants logiques optionnels inter-modules (zéro FK SQL physique)
    branch_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    image_media_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    is_sellable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_purchasable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    track_inventory: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Traçabilité d'origine inter-modules
    source_module: Mapped[str] = mapped_column(
        String(80), default=ProductConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )
    source_entity_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    source_entity_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    source_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_utcnow, onupdate=_utcnow, nullable=False
    )

    category: Mapped[Optional["ProductCategoryModel"]] = relationship("ProductCategoryModel", lazy="selectin")
    uom: Mapped[Optional["UnitOfMeasureModel"]] = relationship("UnitOfMeasureModel", lazy="selectin")
    price_rules: Mapped[List["ProductPriceRuleModel"]] = relationship(
        "ProductPriceRuleModel", back_populates="product", cascade="all, delete-orphan", lazy="selectin"
    )

    def to_dict(self, include_rules: bool = False) -> dict[str, Any]:
        data = {
            "id": self.id,
            "sku": self.sku,
            "barcode": self.barcode,
            "name": self.name,
            "description": self.description,
            "product_type": self.product_type,
            "category_id": self.category_id,
            "category_name": self.category.name if getattr(self, "category", None) else None,
            "uom_id": self.uom_id,
            "uom_symbol": self.uom.symbol if getattr(self, "uom", None) else None,
            "unit_price": float(self.unit_price),
            "cost_price": float(self.cost_price),
            "currency_code": self.currency_code,
            "tax_code": self.tax_code,
            "tax_rate": float(self.tax_rate),
            "branch_id": self.branch_id,
            "image_media_id": self.image_media_id,
            "is_sellable": bool(self.is_sellable),
            "is_purchasable": bool(self.is_purchasable),
            "track_inventory": bool(self.track_inventory),
            "is_active": bool(self.is_active),
            "source_module": self.source_module,
            "source_entity_type": self.source_entity_type,
            "source_entity_id": self.source_entity_id,
            "source_reference": self.source_reference,
            "source_url": self.source_url,
            "metadata": _loads_json(self.metadata_json, {}),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_rules:
            data["price_rules"] = [r.to_dict() for r in (self.price_rules or [])]
        return data


class ProductPriceRuleModel(BaseModel):
    """Règle tarifaire par volume, agence ou période promotionnelle."""

    __tablename__ = ProductTables.PRICE_RULES
    __table_args__ = (
        CheckConstraint("min_quantity >= 0", name=f"ck_{ProductTables.PRICE_RULES}_min_qty"),
        Index(f"ix_{ProductTables.PRICE_RULES}_product_id", "product_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            f"{ProductTables.PRODUCTS}.id",
            name=f"fk_{ProductTables.PRICE_RULES}_product_id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    min_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=Decimal("1"), nullable=False)
    price: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0.00"), nullable=False)
    branch_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_module: Mapped[str] = mapped_column(
        String(80), default=ProductConfig.DEFAULT_SOURCE_MODULE, nullable=False
    )

    product: Mapped["ProductModel"] = relationship("ProductModel", back_populates="price_rules")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "product_id": self.product_id,
            "name": self.name,
            "min_quantity": float(self.min_quantity),
            "price": float(self.price) if self.price is not None else None,
            "discount_percent": float(self.discount_percent),
            "branch_id": self.branch_id,
            "is_active": bool(self.is_active),
            "source_module": self.source_module,
        }
