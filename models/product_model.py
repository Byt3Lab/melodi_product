from datetime import datetime
from typing import Optional, List
from sqlalchemy import CheckConstraint, UniqueConstraint, JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm.attributes import NO_VALUE
from core.orm.model import (
    BaseModel,
    Mapped,
    mapped_column,
    relationship,
    String,
    Boolean,
    DateTime,
    Text,
    ForeignKey,
    Integer,
    Numeric,
)
from base.config import BaseTables
from modules.melodi_geo.models.geo_model import CountryModel, RegionModel, CityModel
from ..config import ProductTables

# Dynamic JSON type fallback for PostgreSQL / SQLite
JsonType = JSON().with_variant(JSONB, "postgresql")


def _get_loaded_rel(obj, rel_name: str):
    """Safely retrieves a loaded relationship without triggering lazy loading on detached instances."""
    if not obj:
        return None
    val = obj.__dict__.get(rel_name)
    if val is None or val is NO_VALUE:
        return None
    return val


class BrandModel(BaseModel):
    """Référentiel des marques."""
    __tablename__ = ProductTables.BRANDS

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    code: Mapped[Optional[str]] = mapped_column(String(50), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    logo_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "logo_url": self.logo_url,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ProductCategoryModel(BaseModel):
    """Catégories hiérarchiques de produits (Arborescence)."""
    __tablename__ = ProductTables.CATEGORIES
    __table_args__ = (
        CheckConstraint("id <> parent_id", name="check_no_self_parent"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parent_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.CATEGORIES}.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    translations: Mapped[dict] = mapped_column(JsonType, default=dict)
    media: Mapped[list] = mapped_column(JsonType, default=list)
    position: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    parent: Mapped[Optional["ProductCategoryModel"]] = relationship(
        "ProductCategoryModel",
        remote_side=[id],
        back_populates="children",
        lazy="selectin",
    )
    children: Mapped[List["ProductCategoryModel"]] = relationship(
        "ProductCategoryModel",
        back_populates="parent",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        parent = _get_loaded_rel(self, "parent")
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "parent_id": self.parent_id,
            "parent_name": parent.name if parent else None,
            "translations": self.translations or {},
            "media": self.media or [],
            "position": self.position,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UomCategoryModel(BaseModel):
    """Catégories / Systèmes de Mesure (Ex: Mesures Textile, Masse, Volume)."""
    __tablename__ = ProductTables.UOM_CATEGORIES

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    uoms: Mapped[List["ProductUomModel"]] = relationship(
        "ProductUomModel",
        back_populates="category_ref",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        uoms = _get_loaded_rel(self, "uoms")
        return {
            "id": self.id,
            "name": self.name,
            "uoms": [u.to_dict() for u in (uoms or [])],
        }


class ProductUomModel(BaseModel):
    """Unités de Mesure (UOM) atomiques et dérivées."""
    __tablename__ = ProductTables.UOM

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    category_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.UOM_CATEGORIES}.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_base_unit: Mapped[bool] = mapped_column(Boolean, default=False)
    ratio_to_base: Mapped[float] = mapped_column(Numeric(12, 4), default=1.0000, nullable=False)

    category_ref: Mapped[Optional["UomCategoryModel"]] = relationship(
        "UomCategoryModel",
        back_populates="uoms",
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        cat_ref = _get_loaded_rel(self, "category_ref")
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category or (cat_ref.name if cat_ref else None),
            "category_id": self.category_id,
            "category_name": cat_ref.name if cat_ref else None,
            "is_base_unit": self.is_base_unit,
            "ratio_to_base": float(self.ratio_to_base or 1.0),
        }


class ProductTemplateTypeModel(BaseModel):
    """Types de Modèles de Produits enregistrés en base de données."""
    __tablename__ = ProductTables.TEMPLATE_TYPES

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    module_name: Mapped[str] = mapped_column(String(100), default="melodi_product", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "description": self.description,
            "module_name": self.module_name,
            "module": self.module_name,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ProductTemplateModel(BaseModel):
    """Modèles de Produits (Templates)."""
    __tablename__ = ProductTables.TEMPLATES

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    code: Mapped[Optional[str]] = mapped_column(String(50), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.CATEGORIES}.id", ondelete="SET NULL"),
        nullable=True,
    )
    brand_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.BRANDS}.id", ondelete="SET NULL"),
        nullable=True,
    )
    uom_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.UOM}.id"),
        nullable=False,
    )
    product_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, default=None)
    translations: Mapped[dict] = mapped_column(JsonType, default=dict)
    media: Mapped[list] = mapped_column(JsonType, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    category: Mapped[Optional["ProductCategoryModel"]] = relationship(
        "ProductCategoryModel",
        lazy="selectin",
    )
    brand: Mapped[Optional["BrandModel"]] = relationship(
        "BrandModel",
        lazy="selectin",
    )
    uom: Mapped["ProductUomModel"] = relationship(
        "ProductUomModel",
        lazy="selectin",
    )
    variants: Mapped[List["ProductModel"]] = relationship(
        "ProductModel",
        back_populates="template",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    attributes: Mapped[List["ProductAttributeModel"]] = relationship(
        "ProductAttributeModel",
        secondary=ProductTables.TEMPLATE_ATTRIBUTES,
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        cat = _get_loaded_rel(self, "category")
        brand = _get_loaded_rel(self, "brand")
        uom = _get_loaded_rel(self, "uom")
        variants = _get_loaded_rel(self, "variants")
        attrs = _get_loaded_rel(self, "attributes")
        attrs_list = [a.to_dict() for a in attrs] if attrs else []
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "product_type": self.product_type,
            "category_id": self.category_id,
            "category_name": cat.name if cat else None,
            "brand_id": self.brand_id,
            "brand_name": brand.name if brand else None,
            "uom_id": self.uom_id,
            "uom_name": uom.name if uom else None,
            "translations": self.translations or {},
            "media": self.media or [],
            "is_active": self.is_active,
            "attributes": attrs_list,
            "attribute_ids": [a["id"] for a in attrs_list],
            "variants_count": len(variants) if variants else 0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ProductTemplateAttributeModel(BaseModel):
    """Table de jointure M2M entre Modèle de Produit (Template) et Attributs autorisés."""
    __tablename__ = ProductTables.TEMPLATE_ATTRIBUTES

    template_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.TEMPLATES}.id", ondelete="CASCADE"),
        primary_key=True,
    )
    attribute_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.ATTRIBUTES}.id", ondelete="CASCADE"),
        primary_key=True,
    )


class ProductAttributeModel(BaseModel):
    """Attributs pour déclinaisons (Ex: Couleur, Taille)."""
    __tablename__ = ProductTables.ATTRIBUTES

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    values: Mapped[List["ProductAttributeValueModel"]] = relationship(
        "ProductAttributeValueModel",
        back_populates="attribute",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        vals = _get_loaded_rel(self, "values")
        return {
            "id": self.id,
            "name": self.name,
            "values": [val.to_dict() for val in (vals or [])],
        }


class ProductAttributeValueModel(BaseModel):
    """Valeurs d'Attributs (Ex: Rouge, Bleu, XL)."""
    __tablename__ = ProductTables.ATTRIBUTE_VALUES
    __table_args__ = (
        UniqueConstraint("attribute_id", "value", name=f"uq_{ProductTables.ATTRIBUTE_VALUES}_value"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    attribute_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.ATTRIBUTES}.id", ondelete="CASCADE"),
        nullable=False,
    )
    value: Mapped[str] = mapped_column(String(100), nullable=False)

    attribute: Mapped["ProductAttributeModel"] = relationship(
        "ProductAttributeModel",
        back_populates="values",
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        attr = _get_loaded_rel(self, "attribute")
        return {
            "id": self.id,
            "attribute_id": self.attribute_id,
            "attribute_name": attr.name if attr else None,
            "value": self.value,
        }


class ProductModel(BaseModel):
    """Produits / Variants réellement vendus."""
    __tablename__ = ProductTables.PRODUCTS

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    template_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.TEMPLATES}.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sku: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    base_price: Mapped[float] = mapped_column(Numeric(12, 2), default=0.00, nullable=False)
    account_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    attributes_json: Mapped[dict] = mapped_column(JsonType, default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    template: Mapped["ProductTemplateModel"] = relationship(
        "ProductTemplateModel",
        back_populates="variants",
        lazy="selectin",
    )
    variant_values: Mapped[List["ProductAttributeValueModel"]] = relationship(
        "ProductAttributeValueModel",
        secondary=ProductTables.VARIANT_ATTRIBUTE_VALUES,
        lazy="selectin",
    )
    prices: Mapped[List["ProductPriceModel"]] = relationship(
        "ProductPriceModel",
        back_populates="product",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    volume_prices: Mapped[List["ProductVolumePriceModel"]] = relationship(
        "ProductVolumePriceModel",
        back_populates="product",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        tmpl = _get_loaded_rel(self, "template")
        cat = _get_loaded_rel(tmpl, "category") if tmpl else None
        brand = _get_loaded_rel(tmpl, "brand") if tmpl else None
        uom = _get_loaded_rel(tmpl, "uom") if tmpl else None
        return {
            "id": self.id,
            "template_id": self.template_id,
            "template_name": tmpl.name if tmpl else None,
            "category_name": cat.name if cat else None,
            "brand_name": brand.name if brand else None,
            "uom_name": uom.name if uom else None,
            "sku": self.sku,
            "base_price": float(self.base_price or 0.0),
            "account_code": self.account_code,
            "attributes_json": self.attributes_json or {},
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ProductVariantAttributeValueModel(BaseModel):
    """Table de jointure M2M entre Produit et Valeurs d'attributs."""
    __tablename__ = ProductTables.VARIANT_ATTRIBUTE_VALUES

    product_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.PRODUCTS}.id", ondelete="CASCADE"),
        primary_key=True,
    )
    attribute_value_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.ATTRIBUTE_VALUES}.id", ondelete="CASCADE"),
        primary_key=True,
    )


class ProductPriceModel(BaseModel):
    """Tarification unifiée avec héritage géographique (Pays, Région, Ville, Branche)."""
    __tablename__ = ProductTables.PRODUCT_PRICES

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    product_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.PRODUCTS}.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    country_id: Mapped[Optional[str]] = mapped_column(
        String(3),
        ForeignKey(f"{BaseTables.GEO_COUNTRIES}.code_iso", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    region_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.GEO_REGIONS}.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    city_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.GEO_CITIES}.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    branch_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.COMPANY_BRANCHES}.branch_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    selling_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product: Mapped["ProductModel"] = relationship("ProductModel", lazy="selectin")
    country: Mapped[Optional["CountryModel"]] = relationship("CountryModel", lazy="selectin")
    region: Mapped[Optional["RegionModel"]] = relationship("RegionModel", lazy="selectin")
    city: Mapped[Optional["CityModel"]] = relationship("CityModel", lazy="selectin")

    def to_dict(self) -> dict:
        prod = _get_loaded_rel(self, "product")
        c = _get_loaded_rel(self, "country")
        r = _get_loaded_rel(self, "region")
        ci = _get_loaded_rel(self, "city")
        target_level = "branch" if self.branch_id else ("city" if self.city_id else ("region" if self.region_id else ("country" if self.country_id else "global")))
        return {
            "id": self.id,
            "product_id": self.product_id,
            "product_sku": prod.sku if prod else None,
            "country_id": self.country_id,
            "country_name": c.name if c else None,
            "region_id": self.region_id,
            "region_name": r.name if r else None,
            "city_id": self.city_id,
            "city_name": ci.name if ci else None,
            "branch_id": self.branch_id,
            "target_level": target_level,
            "selling_price": float(self.selling_price or 0.0),
            "is_available": self.is_available,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ProductVolumePriceModel(BaseModel):
    """Tarifs dégressifs au volume basés sur la quantité atomique."""
    __tablename__ = ProductTables.PRODUCT_VOLUME_PRICES

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    product_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.PRODUCTS}.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    country_id: Mapped[Optional[str]] = mapped_column(
        String(3),
        ForeignKey(f"{BaseTables.GEO_COUNTRIES}.code_iso", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    region_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.GEO_REGIONS}.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    city_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.GEO_CITIES}.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    branch_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.COMPANY_BRANCHES}.branch_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    min_quantity: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False)
    discount_unit_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product: Mapped["ProductModel"] = relationship("ProductModel", lazy="selectin")
    country: Mapped[Optional["CountryModel"]] = relationship("CountryModel", lazy="selectin")
    region: Mapped[Optional["RegionModel"]] = relationship("RegionModel", lazy="selectin")
    city: Mapped[Optional["CityModel"]] = relationship("CityModel", lazy="selectin")

    def to_dict(self) -> dict:
        prod = _get_loaded_rel(self, "product")
        c = _get_loaded_rel(self, "country")
        r = _get_loaded_rel(self, "region")
        ci = _get_loaded_rel(self, "city")
        target_level = "branch" if self.branch_id else ("city" if self.city_id else ("region" if self.region_id else ("country" if self.country_id else "global")))
        return {
            "id": self.id,
            "product_id": self.product_id,
            "product_sku": prod.sku if prod else None,
            "country_id": self.country_id,
            "country_name": c.name if c else None,
            "region_id": self.region_id,
            "region_name": r.name if r else None,
            "city_id": self.city_id,
            "city_name": ci.name if ci else None,
            "branch_id": self.branch_id,
            "target_level": target_level,
            "min_quantity": float(self.min_quantity or 0.0),
            "discount_unit_price": float(self.discount_unit_price or 0.0),
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class PromotionModel(BaseModel):
    """Promotions multi-niveaux (Global, Pays, Région, Ville, Branche)."""
    __tablename__ = ProductTables.PROMOTIONS
    __table_args__ = (
        CheckConstraint("end_date > start_date", name="check_promo_dates"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    country_id: Mapped[Optional[str]] = mapped_column(
        String(3),
        ForeignKey(f"{BaseTables.GEO_COUNTRIES}.code_iso", ondelete="CASCADE"),
        nullable=True,
    )
    region_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.GEO_REGIONS}.id", ondelete="CASCADE"),
        nullable=True,
    )
    city_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.GEO_CITIES}.id", ondelete="CASCADE"),
        nullable=True,
    )
    branch_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        ForeignKey(f"{BaseTables.COMPANY_BRANCHES}.branch_id", ondelete="CASCADE"),
        nullable=True,
    )
    discount_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'percentage' | 'fixed_amount'
    discount_value: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    start_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    max_usage_limit: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    current_usage_count: Mapped[int] = mapped_column(Integer, default=0)

    products: Mapped[List["ProductModel"]] = relationship(
        "ProductModel",
        secondary=ProductTables.PROMOTION_PRODUCTS,
        lazy="selectin",
    )
    categories: Mapped[List["ProductCategoryModel"]] = relationship(
        "ProductCategoryModel",
        secondary=ProductTables.PROMOTION_CATEGORIES,
        lazy="selectin",
    )

    def to_dict(self) -> dict:
        prods = _get_loaded_rel(self, "products")
        cats = _get_loaded_rel(self, "categories")
        return {
            "id": self.id,
            "name": self.name,
            "country_id": self.country_id,
            "region_id": self.region_id,
            "city_id": self.city_id,
            "branch_id": self.branch_id,
            "discount_type": self.discount_type,
            "discount_value": float(self.discount_value or 0.0),
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "max_usage_limit": self.max_usage_limit,
            "current_usage_count": self.current_usage_count or 0,
            "is_active": self.is_active,
            "products_count": len(prods) if prods else 0,
            "categories_count": len(cats) if cats else 0,
            "product_ids": [p.id for p in (prods or [])],
            "category_ids": [c.id for c in (cats or [])],
        }


class PromotionProductModel(BaseModel):
    """Association M2M entre Promotion et Produit."""
    __tablename__ = ProductTables.PROMOTION_PRODUCTS

    promotion_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.PROMOTIONS}.id", ondelete="CASCADE"),
        primary_key=True,
    )
    product_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.PRODUCTS}.id", ondelete="CASCADE"),
        primary_key=True,
    )


class PromotionCategoryModel(BaseModel):
    """Association M2M entre Promotion et Catégorie de Produit."""
    __tablename__ = ProductTables.PROMOTION_CATEGORIES

    promotion_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.PROMOTIONS}.id", ondelete="CASCADE"),
        primary_key=True,
    )
    category_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey(f"{ProductTables.CATEGORIES}.id", ondelete="CASCADE"),
        primary_key=True,
    )


# Backward compatibility aliases for deprecated models
BranchProductPriceModel = ProductPriceModel
BranchProductPriceHistoryModel = ProductPriceModel
