"""Smoke tests for Python/process_olist_data.py.

Stdlib ``unittest`` only — no pytest needed. Builds tiny fixture CSVs in a
temporary directory, so the real (multi-MB) cleaned CSVs are never required.

Run from the repository root:

    python -m unittest discover -s tests -v
"""

import csv
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "Python" / "process_olist_data.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("process_olist_data", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_csv(path: Path, header, rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


def make_fixtures(tmp: Path, *, orders_extra=None, items_extra=None,
                  duplicate_order=False, drop_orders_col=None):
    """Write a minimal valid set of the 8 cleaned CSVs into ``tmp``."""
    _write_csv(tmp / "cleaned_customers.csv",
               ["customer_id", "customer_unique_id", "customer_state"],
               [["c1", "u1", "SP"], ["c2", "u2", "RJ"]])
    order_header = ["order_id", "customer_id", "order_status",
                    "order_purchase_timestamp", "order_approved_at",
                    "order_delivered_carrier_date",
                    "order_delivered_customer_date",
                    "order_estimated_delivery_date"]
    if drop_orders_col:
        order_header = [c for c in order_header if c != drop_orders_col]
    order_rows = [
        # Delivered on time: bought 2024-01-01, delivered 2024-01-05,
        # estimated 2024-01-08 -> 4 actual days, 7 estimated, -3 delay.
        ["o1", "c1", "delivered", "2024-01-01 10:00:00", "2024-01-01 12:00:00",
         "2024-01-04 10:00:00", "2024-01-05 10:00:00", "2024-01-08 10:00:00"],
        # Delivered late: bought 2024-01-01, delivered 2024-01-12,
        # estimated 2024-01-08 -> 11 actual days, 7 estimated, +4 delay.
        ["o2", "c2", "delivered", "2024-01-01 10:00:00", "2024-01-01 12:00:00",
         "2024-01-10 10:00:00", "2024-01-12 10:00:00", "2024-01-08 10:00:00"],
        # Not yet delivered: no delivery date at all.
        ["o3", "c1", "shipped", "2024-01-02 10:00:00", "2024-01-02 12:00:00",
         "2024-01-03 10:00:00", "", "2024-01-09 10:00:00"],
    ]
    if orders_extra:
        order_rows.extend(orders_extra)
    if duplicate_order:
        order_rows.append(list(order_rows[0]))
    _write_csv(tmp / "cleaned_orders.csv", order_header, order_rows)
    item_header = ["order_id", "order_item_id", "product_id", "seller_id",
                   "price", "freight_value"]
    item_rows = [["o1", 1, "p1", "s1", 100.0, 10.0],
                 ["o2", 1, "p1", "s1", 50.0, 5.0],
                 ["o3", 1, "p2", "s1", 20.0, 2.0]]
    if items_extra:
        item_rows.extend(items_extra)
    _write_csv(tmp / "cleaned_order_items.csv", item_header, item_rows)
    _write_csv(tmp / "cleaned_payments.csv",
               ["order_id", "payment_sequential", "payment_type",
                "payment_installments", "payment_value"],
               [["o1", 1, "credit_card", 3, 110.0],
                ["o2", 1, "boleto", 1, 55.0],
                ["o3", 1, "credit_card", 1, 22.0]])
    _write_csv(tmp / "cleaned_products.csv",
               ["product_id", "product_category_name_english"],
               [["p1", "electronics"], ["p2", "books"]])
    _write_csv(tmp / "cleaned_reviews.csv",
               ["review_id", "order_id", "review_score",
                "review_comment_title", "review_comment_message"],
               [["r1", "o1", 5, "Great", "Loved it\nfast delivery"],
                ["r2", "o2", 1, "Late", "Arrived late"]])
    _write_csv(tmp / "cleaned_sellers.csv",
               ["seller_id", "seller_state"],
               [["s1", "SP"]])
    _write_csv(tmp / "cleaned_geolocation.csv",
               ["geolocation_zip_code_prefix", "geolocation_lat",
                "geolocation_lng"],
               [["01000", -23.55, -46.63]])


class TestProcessOlistData(unittest.TestCase):
    def setUp(self):
        self.module = _load_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, **kwargs):
        return self.module.process_olist_data(data_dir=self.data_dir, **kwargs)

    def test_delivery_metrics_and_on_time_flags(self):
        make_fixtures(self.data_dir)
        result = self._run()
        self.assertEqual(result["issues"], [])
        orders = result["frames"]["orders"].set_index("order_id")
        # o1: 4 actual / 7 estimated / -3 delay, on time.
        self.assertAlmostEqual(orders.loc["o1", "actual_delivery_days"], 4.0)
        self.assertAlmostEqual(orders.loc["o1", "estimated_delivery_days"], 7.0)
        self.assertAlmostEqual(orders.loc["o1", "delivery_delay_days"], -3.0)
        self.assertEqual(orders.loc["o1", "on_time_delivery"], "On-Time")
        # o2: 11 actual / 7 estimated / +4 delay, late.
        self.assertAlmostEqual(orders.loc["o2", "actual_delivery_days"], 11.0)
        self.assertAlmostEqual(orders.loc["o2", "delivery_delay_days"], 4.0)
        self.assertEqual(orders.loc["o2", "on_time_delivery"], "Delayed")
        # o3: not delivered -> no actual days, flag is 'Not Delivered'
        # (regression test: NaT used to compare False and flag 'Delayed').
        self.assertTrue(
            orders.loc["o3", "actual_delivery_days"] !=
            orders.loc["o3", "actual_delivery_days"])  # NaN
        self.assertEqual(orders.loc["o3", "on_time_delivery"], "Not Delivered")

    def test_total_item_value_derived(self):
        make_fixtures(self.data_dir)
        result = self._run()
        items = result["frames"]["order_items"].set_index("order_id")
        self.assertAlmostEqual(items.loc["o1", "total_item_value"], 110.0)

    def test_review_text_cleaned(self):
        make_fixtures(self.data_dir)
        result = self._run()
        reviews = result["frames"]["reviews"].set_index("review_id")
        self.assertEqual(reviews.loc["r1", "review_comment_message"],
                         "Loved it fast delivery")

    def test_duplicate_primary_key_detected(self):
        make_fixtures(self.data_dir, duplicate_order=True)
        result = self._run()
        self.assertTrue(any("duplicate" in i for i in result["issues"]))

    def test_missing_required_column_detected(self):
        make_fixtures(self.data_dir, drop_orders_col="order_status")
        result = self._run()
        self.assertTrue(any("missing required" in i for i in result["issues"]))

    def test_orphan_order_item_detected(self):
        make_fixtures(self.data_dir,
                      items_extra=[["o999", 1, "p1", "s1", 10.0, 1.0]])
        result = self._run()
        self.assertTrue(any("orphan" in i.lower() for i in result["issues"]))

    def test_missing_files_reported(self):
        # Empty dir: no CSVs at all.
        result = self._run()
        self.assertTrue(any("Missing files" in i for i in result["issues"]))
        self.assertEqual(result["frames"], {})

    def test_write_mode_writes_sorted_csvs(self):
        make_fixtures(self.data_dir)
        out_dir = self.data_dir / "validated"
        result = self._run(write=True, output_dir=out_dir)
        self.assertEqual(result["issues"], [])
        written = sorted(p.name for p in out_dir.iterdir())
        self.assertEqual(len(written), 8)
        self.assertIn("cleaned_orders.csv", written)
        # Written orders must carry the derived columns.
        with open(out_dir / "cleaned_orders.csv", encoding="utf-8") as fh:
            header = fh.readline()
        self.assertIn("on_time_delivery", header)
        self.assertIn("delivery_delay_days", header)

    def test_main_exit_codes(self):
        make_fixtures(self.data_dir)
        self.assertEqual(self.module.main(
            ["--data-dir", str(self.data_dir)]), 0)
        make_fixtures(self.data_dir, duplicate_order=True)
        self.assertEqual(self.module.main(
            ["--data-dir", str(self.data_dir)]), 2)


if __name__ == "__main__":
    unittest.main()
