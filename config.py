from __future__ import annotations

from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "melodi_product"
PREFIX_TABLE = get_prefix_table(MODULE_NAME)


class ProductTables(BaseModuleTables):
    """Tables SQL dynamiquement préfixées pour melodi_product."""

    CATEGORIES = f"{PREFIX_TABLE}categories"
    UOMS = f"{PREFIX_TABLE}uoms"
    PRODUCTS = f"{PREFIX_TABLE}products"
    PRICE_RULES = f"{PREFIX_TABLE}price_rules"


class ProductConfig:
    DEFAULT_LIMIT = 50
    MAX_LIMIT = 500
    DEFAULT_CURRENCY = "XAF"
    DEFAULT_SOURCE_MODULE = "melodi_product"
    VALID_TYPES = ("goods", "service", "membership", "subscription", "digital")
