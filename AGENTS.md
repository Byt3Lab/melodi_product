# MELODI Product — Directives du Module Catalogue Produits & Stocks (`modules/melodi_product/`)

Le module `melodi_product` est le référentiel central des articles, catégories de produits, variantes, unités de mesure (UOM), prix et stocks.

---

## 1. Modèles et Schéma de Données

- **`ProductModel`** (`ml_prd_products`) : Définition des articles (`product_id`, `name`, `sku`, `barcode`, `category_id`, `sale_price`, `cost_price`, `uom_id`, `image_media_id`, `is_active`).
- **`ProductCategoryModel`** (`ml_prd_categories`) : Catégories hiérarchiques de produits (`name`, `parent_id`).
- **`ProductVariantModel`** (`ml_prd_variants`) : Déclinaisons de produits (taille, couleur, etc.).
- **`UnitOfMeasureModel`** (`ml_prd_uoms`) : Unités de mesure (Kg, Litres, Pièces, Cartons).
- **`StockLevelModel`** (`ml_prd_stock_levels`) : Niveaux de stock par emplacement/agence.

---

## 2. Directives & Règles Métier

1. **Association d'Images et Optimisation Anti-N+1** :
   Les visuels des produits font référence à `image_media_id`. Les vues produisant des listes de produits doivent utiliser `MediaResolver.resolve()` pour charger les URLs des images en 1 requête SQL unique.
2. **Gestion des Identifiants Référence & Codes-Barres** :
   - `sku` et `barcode` doivent être uniques lorsqu'ils sont renseignés.
   - Les scanners de caisse (`melodi_retail`) interrogent les produits via une recherche exacte sur `barcode` ou `sku`.
3. **Services de Catalogue Centralisés** :
   Les autres modules métier (`melodi_retail`, `melodi_invoicing`, `suku`) consultent les informations sur les produits en interrogeant `ProductService` ou via les API publiques exposées sous `/api/melodi_product/v1/...`.
