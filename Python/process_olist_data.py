"""
Olist Brazilian E-Commerce - Relational ETL & Data Validation Pipeline.

Cleans, standardizes, and validates the 8 relational tables for Star Schema
modeling in Power BI: Customers, Orders, Order Items, Products, Payments,
Reviews, Sellers, Geolocation.

Preserves normalized relational architecture without forced denormalization.

Behaviour
---------
* Validation only by default: reads the cleaned CSVs, validates schemas,
  primary keys and referential integrity, derives delivery metrics in
  memory and prints a report. Nothing is overwritten.
* With ``--write`` (or ``write=True``), the validated/enriched frames are
  written to ``--output-dir`` (default ``validated/`` under the repo root)
  as deterministic, primary-key-sorted CSVs.

Data directory resolution (first match wins):
``--data-dir`` CLI option -> ``OLIST_DATA_DIR`` env var -> repository root.

Exit codes (CLI): 0 = validation passed, 1 = missing input files,
2 = schema / key / referential-integrity validation failed.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger("olist_etl")

# ---------------------------------------------------------------------------
# Table catalogue: filename, required columns, primary-key columns.
# Column names match the cleaned CSVs shipped in this repository (which
# follow the original Kaggle Olist dataset, including its historical
# misspellings, e.g. ``product_name_lenght``).
# ---------------------------------------------------------------------------

TABLE_FILES = {
    "customers": "cleaned_customers.csv",
    "orders": "cleaned_orders.csv",
    "order_items": "cleaned_order_items.csv",
    "payments": "cleaned_payments.csv",
    "products": "cleaned_products.csv",
    "reviews": "cleaned_reviews.csv",
    "sellers": "cleaned_sellers.csv",
    "geolocation": "cleaned_geolocation.csv",
}

REQUIRED_COLUMNS = {
    "customers": ["customer_id", "customer_unique_id", "customer_state"],
    "orders": ["order_id", "customer_id", "order_status",
               "order_purchase_timestamp", "order_estimated_delivery_date"],
    "order_items": ["order_id", "order_item_id", "product_id", "seller_id",
                    "price", "freight_value"],
    "payments": ["order_id", "payment_sequential", "payment_type",
                 "payment_value"],
    "products": ["product_id"],
    "reviews": ["review_id", "order_id", "review_score"],
    "sellers": ["seller_id", "seller_state"],
    "geolocation": ["geolocation_zip_code_prefix"],
}

PRIMARY_KEYS = {
    "customers": ["customer_id"],
    "orders": ["order_id"],
    "order_items": ["order_id", "order_item_id"],
    "payments": ["order_id", "payment_sequential"],
    "products": ["product_id"],
    "reviews": ["review_id", "order_id"],
    "sellers": ["seller_id"],
    "geolocation": ["geolocation_zip_code_prefix", "geolocation_lat",
                    "geolocation_lng"],
}

ORDER_DATE_COLUMNS = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]

SECONDS_PER_DAY = 24 * 3600


class SchemaValidationError(ValueError):
    """Raised when a table fails schema, key or integrity validation."""


def resolve_data_dir(cli_dir: str | None = None) -> Path:
    """Resolve the directory holding the cleaned CSVs.

    Precedence: ``--data-dir`` argument, ``OLIST_DATA_DIR`` env var,
    repository root (parent of this file's ``Python/`` directory).
    """
    if cli_dir:
        return Path(cli_dir).expanduser()
    env_dir = os.environ.get("OLIST_DATA_DIR")
    if env_dir:
        return Path(env_dir).expanduser()
    return Path(__file__).resolve().parent.parent


def _days_between(start: pd.Series, end: pd.Series) -> pd.Series:
    """Whole/fractional days from ``start`` to ``end``; NaT-safe (NaN)."""
    return (end - start).dt.total_seconds() / SECONDS_PER_DAY


def _validate_table(name: str, df: pd.DataFrame, issues: list[str]) -> None:
    """Check required columns, null primary keys and duplicate keys."""
    required = REQUIRED_COLUMNS[name]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise SchemaValidationError(
            f"Table '{name}' is missing required column(s): {missing}"
        )
    pk = [c for c in PRIMARY_KEYS[name] if c in df.columns]
    if pk:
        null_keys = int(df[pk].isna().any(axis=1).sum())
        if null_keys:
            issues.append(
                f"Table '{name}': {null_keys} row(s) with null primary-key value(s) {pk}"
            )
        dup_keys = int(df.duplicated(subset=pk).sum())
        if dup_keys:
            issues.append(
                f"Table '{name}': {dup_keys} duplicate primary-key row(s) on {pk}"
            )


def _enrich_orders(df_orders: pd.DataFrame) -> pd.DataFrame:
    """Parse order timestamps and (re)derive delivery metrics.

    Derived columns are always recomputed from the source timestamps so
    they cannot drift from the data they describe:

    * ``actual_delivery_days`` -- purchase -> customer delivery.
    * ``estimated_delivery_days`` -- purchase -> estimated delivery.
    * ``delivery_delay_days`` -- actual minus estimated (> 0 means late).
    * ``on_time_delivery`` -- ``'On-Time'`` / ``'Delayed'`` for delivered
      orders, ``'Not Delivered'`` when no delivery date exists yet.
      (Previously, undelivered orders compared NaT <= estimated date,
      which is False, and were wrongly flagged ``'Delayed'``.)
    """
    for col in ORDER_DATE_COLUMNS:
        if col in df_orders.columns:
            df_orders[col] = pd.to_datetime(df_orders[col], errors="coerce")

    purchase = df_orders.get("order_purchase_timestamp")
    delivered = df_orders.get("order_delivered_customer_date")
    estimated = df_orders.get("order_estimated_delivery_date")
    if purchase is not None and delivered is not None:
        df_orders["actual_delivery_days"] = _days_between(purchase, delivered)
    if purchase is not None and estimated is not None:
        df_orders["estimated_delivery_days"] = _days_between(purchase, estimated)
    if ("actual_delivery_days" in df_orders.columns
            and "estimated_delivery_days" in df_orders.columns):
        df_orders["delivery_delay_days"] = (
            df_orders["actual_delivery_days"]
            - df_orders["estimated_delivery_days"]
        )
    if delivered is not None and estimated is not None:
        df_orders["on_time_delivery"] = np.where(
            delivered.isna(),
            "Not Delivered",
            np.where(delivered <= estimated, "On-Time", "Delayed"),
        )
    return df_orders


def _enrich_order_items(df_items: pd.DataFrame) -> pd.DataFrame:
    if "price" in df_items.columns and "freight_value" in df_items.columns:
        df_items["total_item_value"] = df_items["price"] + df_items["freight_value"]
    return df_items


def _clean_reviews(df_reviews: pd.DataFrame) -> pd.DataFrame:
    for t_col in ["review_comment_title", "review_comment_message"]:
        if t_col in df_reviews.columns:
            df_reviews[t_col] = (
                df_reviews[t_col]
                .fillna("")
                .astype(str)
                .str.replace("\n", " ", regex=False)
                .str.replace("\r", " ", regex=False)
                .str.strip()
            )
    return df_reviews


def process_olist_data(
    output_dir: str | os.PathLike | None = None,
    data_dir: str | os.PathLike | None = None,
    write: bool = False,
) -> dict:
    """Validate (and optionally write) the 8 Olist tables.

    Parameters
    ----------
    output_dir:
        Directory to write validated CSVs into when ``write=True``.
        Defaults to ``<repo-root>/validated``.
    data_dir:
        Directory holding the ``cleaned_*.csv`` inputs. Defaults to
        :func:`resolve_data_dir` (``OLIST_DATA_DIR`` or the repo root).
    write:
        When False (default) this is validation-only: no files are
        created or overwritten.

    Returns
    -------
    dict with keys ``frames`` (validated DataFrames), ``report``
    (per-table row counts and checks) and ``issues`` (validation
    problems found; empty means the data passed).
    """
    base_dir = resolve_data_dir(data_dir)
    if output_dir is None:
        output_dir = base_dir / "validated"
    output_dir = Path(output_dir)

    print("=" * 70)
    print("OLIST BRAZILIAN E-COMMERCE RELATIONAL ETL PIPELINE")
    print("=" * 70)
    print(f"Data Directory: {base_dir}")

    # Verify input availability (fail fast, listing everything missing).
    missing = [f for f in TABLE_FILES.values() if not (base_dir / f).exists()]
    if missing:
        print(f"[ERROR] Missing table files: {missing}")
        print("Download raw dataset from: "
              "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce")
        return {"frames": {}, "report": {}, "issues": [f"Missing files: {missing}"]}

    frames: dict[str, pd.DataFrame] = {}
    report: dict[str, dict] = {}
    issues: list[str] = []

    for name, filename in TABLE_FILES.items():
        df = pd.read_csv(base_dir / filename)
        try:
            _validate_table(name, df, issues)
        except SchemaValidationError as exc:
            issues.append(str(exc))
            print(f"  [FAIL] {name}: {exc}")
            continue
        if name == "orders":
            df = _enrich_orders(df)
        elif name == "order_items":
            df = _enrich_order_items(df)
        elif name == "reviews":
            df = _clean_reviews(df)
        frames[name] = df
        report[name] = {"rows": int(df.shape[0]), "columns": int(df.shape[1])}
        print(f"  Loaded {name}: {df.shape[0]} rows, {df.shape[1]} columns")

    if "orders" in frames:
        df_orders = frames["orders"]
        if "order_status" in df_orders.columns:
            print("  Orders status breakdown:")
            print(df_orders["order_status"].value_counts(dropna=False)
                  .head(5).to_string())
        if "on_time_delivery" in df_orders.columns:
            print("  Delivery flag breakdown:")
            print(df_orders["on_time_delivery"].value_counts(dropna=False)
                  .to_string())
    if "payments" in frames and "payment_type" in frames["payments"].columns:
        print(f"  Payment types: "
              f"{frames['payments']['payment_type'].dropna().unique().tolist()}")
    if "reviews" in frames and "review_score" in frames["reviews"].columns:
        avg_score = frames["reviews"]["review_score"].mean()
        print(f"  Average review score: {avg_score:.2f} / 5")
    if "customers" in frames and "sellers" in frames:
        print(f"  Customers: {frames['customers'].shape[0]} | "
              f"Sellers: {frames['sellers'].shape[0]}")
        if "customer_state" in frames["customers"].columns:
            print(f"  Top Customer States: "
                  f"{frames['customers']['customer_state'].value_counts().head(3).to_dict()}")

    # --- Referential integrity: every order item must belong to an order.
    if "orders" in frames and "order_items" in frames:
        valid_orders = set(frames["orders"]["order_id"].dropna())
        orphan_items = int(
            frames["order_items"]["order_id"].dropna().isin(valid_orders)
            .pipe(lambda s: (~s).sum())
        )
        report["referential_integrity"] = {"orphan_order_items": orphan_items}
        print(f"  Orphan item order IDs: {orphan_items} (Expected: 0)")
        if orphan_items:
            issues.append(f"{orphan_items} orphan order-item row(s) reference "
                          f"unknown order_id(s)")
    if "orders" in frames and "customers" in frames:
        valid_customers = set(frames["customers"]["customer_id"].dropna())
        orphan_orders = int(
            frames["orders"]["customer_id"].dropna().isin(valid_customers)
            .pipe(lambda s: (~s).sum())
        )
        report["referential_integrity"]["orphan_orders"] = orphan_orders
        print(f"  Orphan order customer IDs: {orphan_orders} (Expected: 0)")
        if orphan_orders:
            issues.append(f"{orphan_orders} orphan order row(s) reference "
                          f"unknown customer_id(s)")

    if issues:
        print("\n[VALIDATION FAILED] Issues found:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("\n[SUCCESS] Olist relational schema validation completed successfully!")

    if write and not issues:
        output_dir.mkdir(parents=True, exist_ok=True)
        for name, df in frames.items():
            pk = [c for c in PRIMARY_KEYS[name] if c in df.columns]
            out = df.sort_values(by=pk) if pk else df
            out.to_csv(output_dir / TABLE_FILES[name], index=False)
            print(f"  Wrote {output_dir / TABLE_FILES[name]}")
    elif write and issues:
        print("[SKIP] Not writing output files: validation failed.")

    return {"frames": frames, "report": report, "issues": issues}


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. See module docstring for exit codes."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(
        description="Validate the Olist cleaned CSVs and derive delivery metrics."
    )
    parser.add_argument("--data-dir", default=None,
                        help="Directory with the cleaned_*.csv files "
                             "(default: $OLIST_DATA_DIR or repo root).")
    parser.add_argument("--write", action="store_true",
                        help="Write validated, PK-sorted CSVs to --output-dir.")
    parser.add_argument("--output-dir", default=None,
                        help="Output directory for --write "
                             "(default: <repo-root>/validated).")
    args = parser.parse_args(argv)

    result = process_olist_data(
        output_dir=args.output_dir, data_dir=args.data_dir, write=args.write
    )
    if result["issues"] and any("Missing files" in i for i in result["issues"]):
        return 1
    if result["issues"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
