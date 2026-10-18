from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "melodi_product"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)

class ProductTables(BaseModuleTables):
    """Centralisation des noms de tables SQL pour le module de produit et tarification."""
    BRANDS = f"{PREFIX_TABLE}brands"
    CATEGORIES = f"{PREFIX_TABLE}categories"
    UOM = f"{PREFIX_TABLE}uom"
    TEMPLATES = f"{PREFIX_TABLE}templates"
    ATTRIBUTES = f"{PREFIX_TABLE}attributes"
    ATTRIBUTE_VALUES = f"{PREFIX_TABLE}attribute_values"
    PRODUCTS = f"{PREFIX_TABLE}products"
    VARIANT_ATTRIBUTE_VALUES = f"{PREFIX_TABLE}variant_attribute_values"
    BRANCH_PRICES = f"{PREFIX_TABLE}branch_prices"
    BRANCH_PRICE_HISTORY = f"{PREFIX_TABLE}branch_price_history"
    PROMOTIONS = f"{PREFIX_TABLE}promotions"
    PROMOTION_PRODUCTS = f"{PREFIX_TABLE}promotion_products"
    PROMOTION_CATEGORIES = f"{PREFIX_TABLE}promotion_categories"
    TEMPLATE_ATTRIBUTES = f"{PREFIX_TABLE}template_attributes"
    TEMPLATE_TYPES = f"{PREFIX_TABLE}template_types"
    UOM_CATEGORIES = f"{PREFIX_TABLE}uom_categories"
    PRODUCT_PRICES = f"{PREFIX_TABLE}prices"
    PRODUCT_VOLUME_PRICES = f"{PREFIX_TABLE}volume_prices"
    VIEW_ACTIVE_BRANCH_PRICES = "v_active_branch_prices"
