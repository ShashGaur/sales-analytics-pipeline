# Sales Analytics Pipeline

**End-to-end sales analytics pipeline built with Python (Pandas + SQL) and Power BI — ingesting messy multi-source CRM + ERP data, cleaning it through a Bronze → Silver → Gold medallion architecture, and surfacing business KPIs through a conformed star schema.**

![Python](https://img.shields.io/badge/Python-3.14-blue)
![Pandas](https://img.shields.io/badge/Pandas-3.0.5-blue)
![SQL](https://img.shields.io/badge/SQL-Analytics-purple)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-yellow)
![Status](https://img.shields.io/badge/Status-Silver%20Complete-brightgreen)

---

## Business Problem

A mid-size bicycle manufacturer sells through multiple channels. Sales data lives in two disconnected systems:

- **CRM** holds customer records, product catalog, and transactional sales
- **ERP** holds customer enrichment (birthdate, gender), location, and a product category hierarchy

Neither system has a single source of truth. The CRM's customer table contains SCD-style duplicate rows from re-enrichment events. Product keys use three different formats across CRM sales, CRM products, and ERP categories — making it impossible to join reliably. The sales table contains invalid amounts and business-rule violations.

**Goal:** build a trustworthy, reproducible pipeline that unifies these sources into a star schema for Power BI reporting — so the business can answer questions like _"what's revenue by product category this quarter?"_ without the answer depending on which team you ask.

---

## What This Project Demonstrates

- **Medallion architecture** — Bronze → Silver → Gold, with strict layer separation and dependency-aware sequencing
- **Data quality engineering** — 5 documented issues resolved: SCD deduplication, 200 inverted date ranges, 25 recovered sales amounts, 3-format product key reconciliation, cross-source customer ID normalization
- **Cross-source reconciliation** — verified 18,484 CRM customers = 18,484 ERP customers (100% overlap) before any join
- **Star schema design** — conformed dimensions + fact table with explicit business-rule decisions (in progress)
- **SQL + Pandas** — analytics layer and Power BI dashboard (in progress)

---

## Tech Stack

| Category      | Tools                              |
| ------------- | ---------------------------------- |
| **Languages** | Python 3.14, SQL                   |
| **Libraries** | Pandas 3.0.5, NumPy 2.5.3, PyArrow |
| **Storage**   | Parquet (Bronze / Silver / Gold)   |
| **BI**        | Power BI                           |
| **Tooling**   | Git, VS Code, pytest               |

---

## Quick Start

```bash
# 1. Setup
python -m venv .venv
source .venv/bin/activate       # or: .venv\Scripts\activate
pip install -r requirements.txt

# 2. Run Bronze + Silver (Gold pending — Tasks 16–18)
python -m src.bronze.ingest
python -m src.silver.erp.px_cat_g1v2   # categories first
python -m src.silver.crm.customers
python -m src.silver.crm.products      # must run before sales (lookup source)
python -m src.silver.crm.sales
python -m src.silver.erp.cust_az12
python -m src.silver.erp.loc_a101
```

**Expected row counts after Silver:**

| Table             | Expected rows | Notes                                 |
| ----------------- | ------------- | ------------------------------------- |
| `crm_customers`   | 18,484        | From 18,490 after SCD dedup           |
| `crm_products`    | 397           | All 397 have `product_category_id`    |
| `crm_sales`       | 60,398        | All 60,398 have `product_category_id` |
| `erp_cust_az12`   | 18,484        |                                       |
| `erp_loc_a101`    | 18,484        |                                       |
| `erp_px_cat_g1v2` | 37            | Reference table                       |

Any deviation signals regression — check `WARNING` lines in the log first.

---

## Key Design Decisions

Each decision below was chosen over a plausible alternative. The reasoning matters more than the outcome.

| Decision                                           | Alternative rejected       | Why                                                       | Detail                  |
| -------------------------------------------------- | -------------------------- | --------------------------------------------------------- | ----------------------- |
| **SCD dedup → Type 1**                             | Type 2 (attribute history) | Duplicates were enrichment artifacts, not business events | [→](#scd-dedup)         |
| **Inverted dates → null, not swap**                | Swap start ↔ end           | Swapping fabricates history; nulling admits uncertainty   | [→](#inverted-dates)    |
| **25 sales amounts → recover; 10 → defer to Gold** | Fix all in Silver          | The 10 require business rule arbitration, not guessing    | [→](#sales-amounts)     |
| **Product keys → canonicalize to ERP format**      | Hand-maintained prefix map | Lookup built from products is self-maintaining            | [→](#product-keys)      |
| **Cross-source IDs → normalize + verify overlap**  | Join on raw strings        | 100% overlap confirmed before any merge                   | [→](#cross-source-keys) |

<details>
<summary><strong>📋 Full Data Quality Log — 5 case studies (click to expand)</strong></summary>

<br>

The pipeline found and resolved **five categories of data quality issues** in the raw data. Each is documented below with the _symptom_, the _root cause_, the _decision_ made, and the _verification_ that the fix took effect.

### SCD Dedup

**Symptom:** 18,490 rows in CRM customers, but only 18,484 distinct customer IDs.

**Root cause:** 6 customer IDs appeared more than once — 5 with two rows, 1 with three. These weren't classic SCD Type 2 (attribute history), but **placeholder + enrichment events**: a row was created empty when the customer first registered, then filled in when more data arrived. The "duplicate" wasn't a business event — it was a data ingestion artifact.

**Decision:** collapse to **Type 1** (one row per customer, latest wins):

```python
df = df.sort_values("created_date").drop_duplicates(
    subset="customer_id", keep="last"
)
```

SQL equivalent:

```sql
ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY created_date DESC) = 1
```

**Verification:** 18,484 distinct CRM customer IDs = 18,484 distinct ERP customer IDs. 100% overlap confirmed — no real customers dropped.

**Why not Type 2?** Type 2 dimensions require a _business event_ triggering a new version — a price change, a tier upgrade, a territory move. Enrichment events are upstream data plumbing, not business history. Storing them as Type 2 would clutter the dimension with rows that mean nothing to the business.

---

### Inverted Dates

**Symptom:** 200 of 397 products had `product_start_date >= product_end_date` — impossible by definition.

**Root cause:** The inversion wasn't random. It was **systematic** — every bad row had a `start - end` gap of ~1,281 days with a standard deviation of just 0.48 days. Too clean to be coincidence: this is what a **systematic column swap or source-system offset** looks like.

**Decision:** **null the `end_date`, keep the `start_date`.** Do NOT swap them.

| Option                   | Effect                                           | Verdict                                                                         |
| ------------------------ | ------------------------------------------------ | ------------------------------------------------------------------------------- |
| Swap start ↔ end         | 200 products suddenly have end dates in the past | ❌ **Fabricates history** — creates version overlap impossible in manufacturing |
| Null both dates          | Loses known-good `start_date`                    | ❌ Discards real information                                                    |
| **Null `end_date` only** | Keeps 200 products as "currently active"         | ✅ **Admits uncertainty** without inventing facts                               |

**Why nulling is _more_ honest than swapping:** in manufacturing, a product version can stay available while a new version ramps up — stock-clearing periods legitimately produce **overlapping sale windows**. Nulling an end date says _"we don't know when this ended."_ Swapping invents an end date from a buggy source column. **False precision is worse than admitted ignorance.**

**Verification:** after nulling, 397 of 397 products have `end_date = NaT` — consistent with "all currently active." Log now reads `397 rows have missing end date` (was stale at 197 before the post-fix recompute — see Task 13 for the "log lies" lesson).

---

### Sales Amounts

**Symptom:** 35 sales rows failed the business rule `sales_amount == quantity × price`.

**Root cause:** two distinct patterns:

| Pattern                          | Count | Symptom                                       | Handling                                                                                   |
| -------------------------------- | ----- | --------------------------------------------- | ------------------------------------------------------------------------------------------ |
| **A — negative or zero amounts** | 25    | `sales_amount <= 0` or `price <= 0`           | Recovered in Silver: `sales = qty × abs(price)` (13 rows); `price = sales / qty` (12 rows) |
| **B — quantity-price mismatch**  | 10    | All three positive, but `sales ≠ qty × price` | **Deferred to Gold** — requires business rule decision                                     |

**Decision:**

- **25 recoverable rows fixed in Silver** using bidirectional arithmetic (fix sales from qty × price, or fix price from sales / qty — whichever side was corrupted)
- **10 genuinely mismatched rows deferred to Gold:**
  - **Pattern A (6 rows):** `sales == price` even when `qty > 1` — suggests `price` column actually holds a **line total**, not a unit price. This is a _business rule_ question: **how should the fact table define "unit price" when the source never guaranteed a unit price?**
  - **Pattern B (4 rows):** genuine mismatch, unknown cause. Preserved as-is.

**Why defer?** Fixing them in Silver requires **guessing what the business meant**. If `price` is a line total, `qty × price` double-counts. If it's truly a unit price, the source was wrong. Only the business can arbitrate — so this becomes a documented _fact table design choice_ in Gold, not a silent cleaning decision.

**Verification:** after fix, remaining bad sales = 0, remaining bad prices = 0. The 10 mismatches are logged with row IDs and will be resolved (with an explicit rule) in `fact_sales.py`.

---

### Product Keys

**Symptom:** three sources stored product identifiers in three incompatible formats — impossible to join reliably.

| Source                        | Format                  | Example                          | Segments |
| ----------------------------- | ----------------------- | -------------------------------- | -------- |
| `crm_products.product_number` | dash-separated          | `CO-RF-FR-R92B-58`               | 4–5      |
| `crm_sales.product_number`    | dash-separated, shorter | `BK-R93R-62` (3) / `HL-U509` (2) | 2–3      |
| `erp_px_cat_g1v2.category_id` | underscore-separated    | `CO_RF`                          | 2        |

**Root cause:** each system generates its own SKU namespace. CRM products store the **full** identifier (category + subcategory + SKU tail + optional size), while sales and ERP store **truncated views** of the same identity.

**Diagnostic phase (8 queries) — before designing the mapping:**

1. Product keys split into 2 metadata segments + up to 3 SKU-tail segments: `[CAT]_[SUBCAT]-[SALES_KEY_TAIL]`
2. The 2-segment metadata prefix, joined with `_`, equals the ERP category ID: `CO-RF-FR-R92B-58` → `CO_RF` → matches `erp_px_cat_g1v2.category_id`
3. Every sales key appears as a **contiguous segment tail** of exactly one product key — `130/130` T1 contiguous match, zero coincidental substring hits
4. **`BK` in sales ≠ `BI` in categories** — but the discrepancy isn't a 1:1 swap. **`BK` splits into three bike subcategories** (`BI_RB` Road, `BI_MB` Mountain, `BI_TB` Touring) based on the SKU's second character.

**Decision: canonicalize everything to the ERP `category_id` format.**

**Products side** (`src/silver/crm/products.py`):

- New column `product_category_id` derived by slicing: `[0:2] + "_" + [3:5]`
- 390/397 products match a valid ERP category via this rule
- **7 exceptions** — the `CO-PE-PD-*` family. `PE` is spurious (no `CO_PE` exists in ERP). Real subcategory is `PD` at position `[6:8]`.
  - **Do NOT mutate `product_number`** — original source key preserved for traceability
  - **Override only `product_category_id`** for these 7 rows → `CO_PD` (Pedals)
  - Root cause of the spurious `PE` segment unknown — flagged for upstream investigation

**Sales side** (`src/silver/crm/sales.py`):

- New column `product_category_id` populated via a **lookup built from products** (not a hand-maintained prefix map)
- Every 5-segment product contributes **two entries** — its 3-segment tail (e.g. `BK-R93R-62`) and its 2-segment tail (e.g. `BK-R93R`). This covers both sales-key shapes without per-family special cases.
- Every 4-segment product contributes **one entry** — its 2-segment tail (e.g. `WB-H098`).
- The 7 `CO-PE-PD-*` exceptions are **excluded** (no valid sales tail) and logged explicitly.

**Verification:**

| Check                                                    | Result                                                                                                                                                |
| -------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `crm_products.product_category_id` non-null              | 397 / 397 ✅                                                                                                                                          |
| `crm_products.product_category_id` in ERP category table | 397 / 397 ✅                                                                                                                                          |
| `crm_sales.product_category_id` non-null                 | 60,398 / 60,398 ✅                                                                                                                                    |
| `crm_sales.product_category_id` in ERP category table    | 60,398 / 60,398 ✅                                                                                                                                    |
| Sales categories ⊆ Product categories                    | ✅ (empty set difference)                                                                                                                             |
| Distribution sanity                                      | `BK` (15,205 sales) splits cleanly across `BI_RB` + `BI_MB` + `BI_TB`; `TI` + `TT` + `PK` collapse into `AC_TT` (Tires and Tubes — all tire variants) |

**Why this matters for Gold:** without this reconciliation, `dim_products.py` would `merge(products, categories, on="category_id")` and silently produce **all-null `category` and `subcategory`** — because the join keys would never match. Row count would stay 397 (no error raised), but Power BI would show **blank category hierarchies** for every product. **Silent, structural, and only visible downstream** — the most insidious class of data bug.

---

### Cross-Source Keys

**Symptom:** even after per-table cleaning, CRM and ERP customer IDs didn't match — potential 100% join miss at the Silver → Gold boundary.

**Root cause:** ERP stores customer IDs with source-specific prefixes/dashes CRM doesn't have:

| ERP table       | Raw format             | Cleaning           | Rows affected |
| --------------- | ---------------------- | ------------------ | ------------- |
| `erp_cust_az12` | `NAS12345`             | Strip `NAS` prefix | 11,042        |
| `erp_loc_a101`  | `123-45-6789` (dashes) | Strip dashes       | 18,484        |
| `crm_cust_info` | `12345`                | (already clean)    | —             |

**Decision:** normalize both sides to the same canonical format **before** any join, and **verify overlap count** as the test that normalization worked.

**Verification:** after normalization, `CRM.customer_number` distinct = 18,484 = `ERP.customer_number` distinct. **100% overlap confirmed** — no orphans on either side. This became the passing gate that allowed Tasks 11–14 to proceed on a solid cross-source foundation.

**Related normalization:**

- **Gender** (`erp_cust_az12`): `M`/`F`/`MALE`/`FEMALE` variants → `Male` (8,612), `Female` (8,396), `Unknown` (1,476). Used `.map()` — full categorical conversion, unmapped → `Unknown`.
- **Country** (`erp_loc_a101`): `USA`/`US`/`United States` → `US` (7,482); similar for `AU`, `UK`, `FR`, `DE`, `CA`, `Unknown` (337). Used `.replace()` — only known variants swapped, everything else preserved. **`.map()` here would have silently wiped unrecognized countries to NaN** — the bug caught during Task 9 is documented in code comments.
- **Maintenance** (`erp_px_cat_g1v2`): `YES`/`NO` → `Yes`/`No` (37 rows).

---

### Duplicate Audit

After all cleaning, ran a full-row duplicate check across **all six Silver tables**:

| Table             | Full-row duplicates |
| ----------------- | ------------------- |
| `crm_customers`   | 0                   |
| `crm_products`    | 0                   |
| `crm_sales`       | 0                   |
| `erp_cust_az12`   | 0                   |
| `erp_loc_a101`    | 0                   |
| `erp_px_cat_g1v2` | 0                   |

Zero duplicates at the full-row level. **Row counts preserved** across all six tables (except the intended SCD dedup drop of 6). This is the gate before Gold: any accidental duplication would compound through joins.

</details>

<br>

<details>
<summary><strong>🏗️ Architecture — Layer responsibilities and design rationale</strong></summary>

<br>

Data flows through four layers, each serving a distinct purpose:

```
┌─────────────────────────────────────────────────────────────────────┐
│  RAW  →  6 CSVs (CRM: 3 files, ERP: 3 files)                        │
│         Messy: inconsistent key formats, SCD duplicates, bad dates  │
└─────────────────────────────┬───────────────────────────────────────┘
                              │  src/bronze/ingest.py
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│  BRONZE  →  Parquet (1:1 with raw)                                  │
│            Column names preserved as-is, no transformations         │
└─────────────────────────────┬───────────────────────────────────────┘
                              │  src/silver/*.py (6 modules)
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│  SILVER  →  Cleaned, typed, key-reconciled parquet                  │
│            Schema standardized, columns renamed, quality enforced   │
└─────────────────────────────┬───────────────────────────────────────┘
                              │  src/gold/*.py (pending)
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│  GOLD  →  Star schema (dim_customers, dim_products, fact_sales)     │
│          Ready for SQL analytics + Power BI                         │
└─────────────────────────────┬───────────────────────────────────────┘
                              ▼
                       Power BI Dashboard
```

**Layered responsibilities:**

| Layer         | What lives here               | What it does NOT do                            |
| ------------- | ----------------------------- | ---------------------------------------------- |
| **Raw**       | Original CSVs from CRM / ERP  | Never modified — auditable source              |
| **Bronze**    | Parquet, 1:1 with raw         | No cleaning, no renaming                       |
| **Silver**    | Cleaned + reconciled tables   | No cross-table joins (each table stands alone) |
| **Gold**      | Star schema (dim + fact)      | No KPIs, no aggregations — just shaped data    |
| **Analytics** | SQL queries + Pandas analyses | No data writes — read-only views               |
| **Power BI**  | Dashboard connected to Gold   | No data transformations                        |

The **strict separation** is the point: when a KPI looks wrong, you can trace it back through each layer to find whether the bug was in cleaning (Silver), modeling (Gold), or aggregation (Analytics). No layer hides a mistake made by another.

</details>

<br>

---

## Findings / KPIs

_This section will be populated after the Gold layer (Tasks 16–18) and Analytics layer (Task 19) are complete._

**Planned analyses:**

- **Revenue over time** — monthly / quarterly sales trend
- **Product category performance** — revenue by category / subcategory (now possible thanks to Task 14's key reconciliation)
- **Customer segmentation** — RFM-style: Recency / Frequency / Monetary
- **Geography** — revenue by country (using ERP location data)
- **Product line comparison** — Road vs Mountain vs Sport vs Touring
- **Data quality impact** — how much revenue would have been lost / misattributed if the 5 documented issues had shipped unfixed

**To be surfaced in Power BI:** executive summary page + drill-down pages for category, customer, and product.

---

## Future Enhancements

- **Pipeline maturity** — incremental loads (currently full refresh), orchestrator (`scripts/run_pipeline.py`), pinned dependency versions + Dockerfile, structured JSON logs
- **Testing** — pytest unit tests per Silver module, data contracts (row count + null-fraction bounds), end-to-end snapshot tests
- **Analytics** — Power BI incremental refresh via SQL Server / DuckDB, additional sources (returns, inventory, marketing attribution), anomaly detection on daily sales
- **Documentation** — dbt-style column lineage, full Gold data dictionary

---

## Repository Structure

```
sales-analytics-pipeline/
├── config/             # settings.py — paths, rename maps, constants
├── data/
│   ├── raw/            # Source CSVs (CRM: 3, ERP: 3)
│   ├── bronze/         # Parquet, 1:1 with raw (gitignored)
│   ├── silver/         # Cleaned parquet (gitignored)
│   └── gold/           # Star schema (pending — gitignored)
├── src/
│   ├── bronze/         # ingest.py
│   ├── silver/         # 6 cleaning modules (crm/, erp/)
│   ├── gold/           # dim + fact builders (pending)
│   ├── analytics/      # KPI queries (pending)
│   └── utils/          # logger.py
├── sql/                # SQL queries (schema/, gold/, analytics/)
├── powerbi/            # .pbix dashboard (pending)
├── tests/              # pytest suite (pending)
├── scripts/            # run_pipeline.py orchestrator (pending)
└── requirements.txt
```

---

## License & Data

Sample dataset from a public bicycle manufacturer data model, used for demonstration. No PII. All customer / product identifiers are synthetic.
