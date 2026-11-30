# 🇧🇷 Olist E-Commerce Marketplace Analytics Dashboard

> **Project Status:** Completed (July 12, 2024) | **Maintainer:** R Vikram

## 1. Project Title & Overview
**Olist E-Commerce Marketplace Analytics** is an enterprise-grade commercial intelligence project built for Brazil's largest online department store marketplace. The project processes 8 interconnected relational tables into a unified Star Schema data model in Power BI, analyzing R$ 15.44M in revenue across 98,666 orders from 2016 to 2018.

---

## 2. Business Problem
Operating a nationwide marketplace in Brazil presents severe logistics, seller governance, and regional demand challenges. Olist executive leadership needed analytical clarity on:
1. What is the true impact of cross-state delivery transit delays on customer review scores and refund rates?
2. How concentrated is marketplace sales volume across Brazilian states, and where are logistics bottlenecks most severe?
3. Which product categories drive commercial GMV versus high customer freight friction?
4. What payment preferences (Credit Card installment plans vs Boleto vouchers) dominate consumer purchasing?

---

## 3. Project Objectives
* Ingest and validate 8 relational operational tables preserving normalized relational integrity.
* Build a Python validation/ETL pipeline (`Python/process_olist_data.py`) that parses timestamps, derives delivery metrics and SLA flags, and checks schemas, primary keys and referential integrity.
* Author advanced SQL queries (`SQL/olist_analytics_queries.sql`) covering financial KPIs, delivery lead times, and referential integrity.
* Deliver an executive 4-page Power BI dashboard and verified high-resolution executive report.
* Document actionable supply chain and seller management strategies.

---

## 4. Dataset Description
* **Source:** [Kaggle - Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
* **Architecture:** 8 Normalized Relational Tables (`Orders`, `OrderItems`, `Customers`, `Products`, `Payments`, `Reviews`, `Sellers`, `Geolocation`).
* **Volume:** 500,000+ total rows across all relational operational entities.
* **Coverage:** 98,666 orders placed between 2016 and 2018 across all 27 Brazilian federal units.

---

## 5. Tools & Technologies
* **Power BI Desktop:** Multi-page executive dashboard, Star Schema relationship architecture, DAX measures.
* **DAX:** 9 core measures (`DIVIDE`, `CALCULATE`, `DISTINCTCOUNT`, `AVERAGE`) — see `Documentation/DAX_Measures.md`.
* **Python (Pandas, NumPy):** Validation/ETL pipeline and data-quality checks (see `requirements.txt`).
* **SQL (ANSI SQL / PostgreSQL / MySQL):** Relational schema DDL, SLA performance queries, and referential integrity checks.

---

## 6. Data Architecture (Star Schema)
```
                    ┌─────────────────────────┐
                    │    cleaned_customers    │
                    └────────────┬────────────┘
                                 │ 1
                                 │
                                 │ N
┌──────────────────┐ 1       N ┌─┴────────────────────────┐ 1       N ┌──────────────────┐
│ cleaned_products ├───────────┤   cleaned_order_items    ├───────────┤ cleaned_sellers  │
└──────────────────┘           └───────────┬──────────────┘           └──────────────────┘
                                           │ N
                                           │
                                           │ 1
┌──────────────────┐ N       1 ┌───────────┴──────────────┐ 1       N ┌──────────────────┐
│ cleaned_payments ├───────────┤      cleaned_orders      ├───────────┤ cleaned_reviews  │
└──────────────────┘           └──────────────────────────┘           └──────────────────┘
```

---

## 7. Data Cleaning Methodology
Data processing is automated via [Python/process_olist_data.py](Python/process_olist_data.py):
1. **Datetime Parsing:** Converted ISO timestamp strings across order lifecycle milestones (purchase, approval, carrier handoff, customer delivery, estimated SLA) into datetime objects.
2. **Transit Lead-Time Computation:** Calculated `actual_delivery_days`, `estimated_delivery_days` and `delivery_delay_days` (actual minus estimated) to evaluate logistics performance. The values are always re-derived from the source timestamps so they cannot drift from the data.
3. **On-Time Flag Derivation:** Assigned `on_time_delivery` flags (`On-Time` vs `Delayed` for delivered orders, `Not Delivered` where no delivery date exists yet).
4. **Text Cleaning & Translation:** Cleaned review comments and verified English product category mappings.
5. **Geolocation:** The shipped `cleaned_geolocation.csv` is validated as provided (19,015 deduplicated postal prefixes, see `DATASET_GUIDE.md`); the script checks its schema and keys but does not re-derive it.
6. **Schema & Key Validation:** Every table is checked for required columns, null primary keys and duplicate keys; order items and orders are checked against their parent tables for orphan references.

---

## 8. SQL Analysis
The project includes a complete analytical SQL suite in [SQL/olist_analytics_queries.sql](SQL/olist_analytics_queries.sql):
* Complete relational DDL schemas with primary/foreign key constraints (all 8 tables, including geolocation) plus indexes on the join/filter columns.
* Revenue and review KPIs aggregate payments and reviews in separate CTEs first, so orders with several payments or reviews cannot inflate GMV or skew the average score.
* Marketplace GMV, order volume, unique customers, and AOV calculations.
* Delivery transit day averages and SLA breach rate percentages.
* Review score correlation with delivery latency.
* Top product categories by merchandise GMV and freight costs.
* Seller revenue concentration and customer destination states.

---

## 9. Python Implementation
* **[Python/process_olist_data.py](Python/process_olist_data.py):** ETL/validation script for all 8 relational tables — schema and primary-key checks, timestamp standardisation, delivery-metric derivation, review-text cleaning, and referential-integrity verification. Validation-only by default; pass `--write` to also write validated, primary-key-sorted CSVs to `validated/` (git-ignored). See `tests/test_process_olist_data.py` for the smoke tests.

---

## 10. Power BI Dashboard
The dashboard [Enterprise-Grade E-Commerce Marketplace Dashboard.pbix](Enterprise-Grade%20E-Commerce%20Marketplace%20Dashboard.pbix) comprises 4 executive analytical pages:
1. **Executive Performance:** Revenue trajectory, order volume, AOV, payment method share, and delivery status.
2. **Customer Acquisition & Growth:** Cumulative customer acquisition curves, monthly order growth, and state-level demand.
3. **Logistics & Delivery Performance:** Average transit days (12.56 days), on-time delivery rate (91.88%), SLA breach rate (8.12%), and carrier delivery delay analysis.
4. **Category & Product Analysis:** Revenue by product category, top-selling SKUs, freight ratios, and review scores.

---

## 11. Dashboard Screenshots
High-resolution dashboard previews extracted directly from the executive report:

### Page 1: Executive Marketplace Performance
![Executive Performance](Screenshots/01_olist_executive_performance.png)

### Page 2: Customer Acquisition & Growth
![Customer Growth](Screenshots/02_customer_acquisition_and_growth.png)

### Page 3: Logistics & Delivery Performance
![Logistics Performance](Screenshots/03_logistics_and_delivery_performance.png)

### Page 4: Category Revenue & Product Matrix
![Category Revenue](Screenshots/04_category_revenue_and_products.png)

*PDF Report available at [Enterprise-Grade E-Commerce Marketplace Dashboard.pdf](Enterprise-Grade%20E-Commerce%20Marketplace%20Dashboard.pdf).*

---

## 12. Key Performance Indicators (KPIs)
KPI figures below are as reported by the Power BI dashboard (section 10), not recomputed by the Python script.

| KPI | Value | Business Significance |
|:---|:---:|:---|
| **Total Revenue (GMV)** | R$ 15.44M | Total marketplace sales volume (~$3.1M USD) |
| **Total Orders** | 98,666 | Total orders fulfilled across Brazil |
| **Unique Customers** | 99,441 | Unique individual purchasers |
| **Average Order Value (AOV)** | R$ 156.50 | Mean consumer basket size |
| **On-Time Delivery Rate** | 91.88% | Orders arriving on or before estimated SLA |
| **Average Delivery Lead Time** | 12.56 days | Continental transit time from click to doorstep |
| **SLA Breach Rate** | 8.12% | Deliveries exceeding committed date |
| **Average Review Score** | 4.09 ⭐ | Customer satisfaction score out of 5 stars |

---

## 13. Business Insights
*Detailed analytical findings available in [Documentation/Olist_Analytics_Insights.md](Documentation/Olist_Analytics_Insights.md).*
* **The Delivery Delay Penalty:** On-time deliveries average **4.48 ⭐**, while late deliveries collapse to **1.62 ⭐** (over 68% 1-star reviews). Punctuality is the primary driver of customer sentiment.
* **Geographic Imbalance:** The state of São Paulo (`SP`) represents **41.7% of all customers** and **70.4% of all active sellers**, creating an asymmetric logistics model where products travel outward across the country.
* **Installment Culture:** Over **73.9% of GMV** is transacted via Credit Card with an average of **3.5 installments**, demonstrating the essential role of credit financing in Brazilian retail.

---

## 14. Strategic Recommendations
1. **Regional Fulfillment Hubs:** Partner with regional warehouses in Northeast Brazil (Recife/Salvador) to reduce Amazonian delivery lead times from 24 days to under 8 days.
2. **Dynamic SLA Buffering:** Expand estimated delivery dates by +5 business days for remote states to protect customer expectations and prevent 1-star reviews.
3. **Seller Punctuality Governance:** Penalize sellers with late carrier handoff rates (>48 hours) to protect overall platform reputation.

---

## 15. Project Folder Structure
```
Olist-Ecommerce-Marketplace/
│
├── Enterprise-Grade E-Commerce Marketplace Dashboard.pbix  # Interactive Power BI report (37.7 MB)
├── Enterprise-Grade E-Commerce Marketplace Dashboard.pdf   # Executive 4-page report
├── DATASET_GUIDE.md                                       # Architecture & table guide
├── requirements.txt                                       # Pinned Python dependencies
├── LICENSE                                                # MIT
├── .env.example                                           # Optional data-dir config
├── cleaned_orders.csv                                     # Cleaned orders fact table
├── cleaned_order_items.csv                                # Order line items junction table
├── cleaned_customers.csv                                  # Customers dimension
├── cleaned_products.csv                                   # Products dimension
├── cleaned_payments.csv                                   # Payment transaction records
├── cleaned_reviews.csv                                    # Review scores & comments
├── cleaned_sellers.csv                                    # Sellers dimension
├── cleaned_geolocation.csv                                # Postal coordinates
├── Python/
│   └── process_olist_data.py                              # Validation/ETL pipeline
├── SQL/
│   └── olist_analytics_queries.sql                        # Analytical SQL suite (DDL + queries)
├── Documentation/
│   ├── DAX_Measures.md                                    # Comprehensive DAX catalog
│   └── Olist_Analytics_Insights.md                        # Business findings
├── tests/
│   └── test_process_olist_data.py                         # Stdlib smoke tests (tiny fixtures)
├── .github/workflows/ci.yml                               # Compile + smoke tests on push/PR
└── Screenshots/
    ├── 01_olist_executive_performance.png
    ├── 02_customer_acquisition_and_growth.png
    ├── 03_logistics_and_delivery_performance.png
    └── 04_category_revenue_and_products.png
```

---

## 16. Installation Instructions
```bash
# Clone the repository
git clone https://github.com/VIKRAM-1318/Olist-Ecommerce-Marketplace.git
cd Olist-Ecommerce-Marketplace

# Install Python dependencies
pip install -r requirements.txt
```

Data files (`cleaned_*.csv`, ~85 MB) are committed in the repository, so no
download is needed. If you keep the CSVs elsewhere, point the script at them
with `--data-dir <dir>` or `OLIST_DATA_DIR` (see `.env.example`); never commit
a real `.env` — it is git-ignored.

---

## 17. Execution Instructions
```bash
# Validate all 8 tables (read-only; exits non-zero on validation failure):
python Python/process_olist_data.py

# Also write validated, primary-key-sorted CSVs to validated/:
python Python/process_olist_data.py --write

# Use CSVs stored elsewhere:
python Python/process_olist_data.py --data-dir /path/to/cleaned-csvs
# or: OLIST_DATA_DIR=/path/to/cleaned-csvs python Python/process_olist_data.py
```

## 18. Testing
No dataset download is needed: the tests build tiny fixture CSVs in a
temporary directory.

```bash
# Smoke tests (stdlib unittest, 9 tests):
python -m unittest discover -s tests -v

# Compile check:
python -m py_compile Python/process_olist_data.py tests/test_process_olist_data.py
```

CI (`.github/workflows/ci.yml`) runs the same compile check and smoke tests
on Python 3.11 and 3.12 for every push and pull request.

---

## 19. Dataset Download Instructions
See [DATASET_GUIDE.md](DATASET_GUIDE.md) for complete details. Raw files can be downloaded from [Kaggle - Olist Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).

---

## 20. Limitations & Future Work
* **Historical Horizon:** Dataset terminates in late 2018; post-2020 quick-commerce logistics advances are not captured.
* **Dashboard figures are not recomputed here:** the KPI values in section 12 come from the Power BI dashboard; the Python script validates table structure, keys and derived delivery metrics, not the dashboard's aggregates.
* **Large committed files:** the cleaned CSVs (~85 MB total) and the `.pbix` (37.7 MB) are committed in the repo. They are the project's content, not build artefacts — do not delete them to "clean up". Any future move to Git LFS or external storage is a deliberate, user-approved change.
* **Future Work:** Build machine learning models to predict carrier delivery delay probability at the time of order checkout.

---

## 21. Contact & Maintainer
* **Developer & Maintainer:** R Vikram
* **GitHub:** [VIKRAM-1318 (R VIKRAM)](https://github.com/VIKRAM-1318)
* **Email:** `rv367629@gmail.com`
