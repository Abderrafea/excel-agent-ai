import re
import unicodedata

import pandas as pd


ALIASES = {
    "Date": ("date", "date_vente", "sale_date", "order_date"),
    "Chiffre_Affaires": ("chiffre_affaires", "chiffre_d_affaires", "ca", "revenue", "sales", "montant", "amount"),
    "Client": ("client", "customer", "nom_client", "customer_name"),
    "Produit": ("produit", "product", "nom_produit", "product_name"),
    "Quantite": ("quantite", "quantity", "qty"),
}
KEYS = {
    "Client": ("id_client", "client_id", "customer_id"),
    "Produit": ("id_produit", "produit_id", "product_id", "sku"),
}
DIMENSIONS = {"Client": ("clients", "customers"), "Produit": ("produits", "products")}


def normalize(value):
    ascii_value = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", ascii_value.lower()).strip("_")


def find_column(columns, aliases):
    indexed = {normalize(column): column for column in columns}
    return next((indexed[alias] for alias in aliases if alias in indexed), None)


def suggest_mapping(sheets):
    def score(sheet):
        columns = sheet["columns"]
        return (
            bool(find_column(columns, ALIASES["Chiffre_Affaires"])),
            bool(find_column(columns, ALIASES["Date"])),
            normalize(sheet["name"]) in {"ventes", "sales", "transactions"},
        )

    sales = max(sheets, key=score)
    columns = {
        field: column for field, aliases in ALIASES.items()
        if (column := find_column(sales["columns"], aliases))
    }
    joins = {}
    for field, names in DIMENSIONS.items():
        key = find_column(sales["columns"], KEYS[field])
        if not key:
            continue
        columns.setdefault(field, key)
        for sheet in sheets:
            if sheet is sales or normalize(sheet["name"]) not in names:
                continue
            lookup = find_column(sheet["columns"], (*KEYS[field], "id"))
            label = find_column(sheet["columns"], (*ALIASES[field], "nom", "name"))
            if lookup and label:
                joins[field] = {
                    "sheet": sheet["name"], "sales_key": key,
                    "lookup_key": lookup, "label": label,
                }
                break
    return {"sheet": sales["name"], "columns": columns, "joins": joins}


def load_sales(source, mapping=None, *, use_suggested_joins=True):
    """Return one row per transaction with the original Excel row as its index."""
    if hasattr(source, "seek"):
        source.seek(0)
    if mapping is None:
        mapping = suggest_mapping(read_structure(source))
        if not use_suggested_joins:
            mapping["joins"] = {}
    with pd.ExcelFile(source) as workbook:
        sales = workbook.parse(mapping["sheet"])
        sales.columns = sales.columns.map(str)
        original = sales.copy()
        sales.index = original.index = pd.RangeIndex(2, 2 + len(sales), name="excel_row")
        for field, column in mapping["columns"].items():
            sales[field] = original[column]
        missing_links = {}
        for field, join in mapping["joins"].items():
            lookup = workbook.parse(join["sheet"])
            lookup.columns = lookup.columns.map(str)
            keys = normalize_keys(lookup[join["lookup_key"]])
            existing = keys.notna()
            if keys[existing].duplicated().any():
                raise ValueError(f"Clés en double dans la feuille {join['sheet']}.")
            labels = lookup.loc[existing, join["label"]]
            source_keys = normalize_keys(original[join["sales_key"]])
            translated = source_keys.map(dict(zip(keys[existing], labels)))
            missing_links[field] = source_keys.notna() & ~source_keys.isin(keys[existing])
            sales[field] = translated.where(translated.notna(), source_keys)
        sales.attrs["sheet"] = mapping["sheet"]
        sales.attrs["columns"] = mapping["columns"]
        sales.attrs["joins"] = mapping["joins"]
        sales.attrs["missing_links"] = {
            field: mask[mask].index.tolist() for field, mask in missing_links.items()
        }
        sales.attrs["duplicate_rows"] = original.index[original.duplicated(keep=False)].tolist()
        return sales


def normalize_keys(values):
    return values.astype("string").str.strip().str.replace(r"^(\d+)\.0$", r"\1", regex=True).replace("", pd.NA)


def read_structure(source):
    """Inspect headers without loading transaction rows."""
    with pd.ExcelFile(source) as workbook:
        return [
            {
                "name": name,
                "columns": [
                    str(column)
                    for column in workbook.parse(name, nrows=0).columns
                ],
            }
            for name in workbook.sheet_names
        ]
