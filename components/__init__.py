from core.page_builder import Component
from ..config import MODULE_NAME

product_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="filters.product_filter", context=context)
category_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="filters.category_filter", context=context)
product_template_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="filters.product_template_filter", context=context)
brand_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="filters.brand_filter", context=context)
uom_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="filters.uom_filter", context=context)
attribute_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="filters.attribute_filter", context=context)
promotion_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="filters.promotion_filter", context=context)


def render_product_filter(
    selected_product: str = None,
    selected_products: list = None,
    products: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "product_id",
    label: str = "Produits",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/melodi_product/products",
    fetch_url: str = "",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre de produit / variant SKU autonome API-First."""
    return product_filter_comp({
        "selected_product": selected_product,
        "selected_products": selected_products or [],
        "products": products or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "fetch_url": fetch_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_category_filter(
    selected_category: str = None,
    selected_categories: list = None,
    categories: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "category_id",
    label: str = "Catégories",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/melodi_product/categories",
    fetch_url: str = "",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre de catégorie d'articles autonome API-First."""
    return category_filter_comp({
        "selected_category": selected_category,
        "selected_categories": selected_categories or [],
        "categories": categories or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "fetch_url": fetch_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_product_template_filter(
    selected_template: str = None,
    selected_templates: list = None,
    templates: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "template_id",
    label: str = "Modèles Produit",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/melodi_product/templates",
    fetch_url: str = "",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre de modèle de produit (Template) autonome API-First."""
    return product_template_filter_comp({
        "selected_template": selected_template,
        "selected_templates": selected_templates or [],
        "templates": templates or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "fetch_url": fetch_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_brand_filter(
    selected_brand: str = None,
    selected_brands: list = None,
    brands: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "brand_id",
    label: str = "Marques",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/melodi_product/brands",
    fetch_url: str = "",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre de marque constructeur autonome API-First."""
    return brand_filter_comp({
        "selected_brand": selected_brand,
        "selected_brands": selected_brands or [],
        "brands": brands or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "fetch_url": fetch_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_uom_filter(
    selected_uom: str = None,
    selected_uoms: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "uom_id",
    label: str = "Unités de mesure (UOM)",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/melodi_product/uom",
    fetch_url: str = "",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre UOM autonome API-First."""
    return uom_filter_comp({
        "selected_uom": selected_uom,
        "selected_uoms": selected_uoms or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "fetch_url": fetch_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_attribute_filter(
    selected_attribute: str = None,
    selected_attributes: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "attribute_id",
    label: str = "Attributs de déclinaison",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/melodi_product/attributes",
    fetch_url: str = "",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre d'attribut autonome API-First."""
    return attribute_filter_comp({
        "selected_attribute": selected_attribute,
        "selected_attributes": selected_attributes or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "fetch_url": fetch_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_promotion_filter(
    selected_promotion: str = None,
    selected_promotions: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "promotion_id",
    label: str = "Promotions",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/melodi_product/promotions",
    fetch_url: str = "",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre de promotion autonome API-First."""
    return promotion_filter_comp({
        "selected_promotion": selected_promotion,
        "selected_promotions": selected_promotions or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "fetch_url": fetch_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })
