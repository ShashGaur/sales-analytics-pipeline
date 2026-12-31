from config import settings
from src.utils.logger import get_logger
import pandas as pd

logger=get_logger(__name__)

def create_fact_sales():

  sales = pd.read_parquet(settings.SILVER_DIR / "crm_sales.parquet")
  logger.info(f"Loaded {len(sales)} rows and {len(sales.columns)} columns")

  cust = pd.read_parquet(settings.GOLD_DIR / "dim_customers.parquet")
  logger.info(f"Loaded {len(cust)} rows and {len(cust.columns)} columns")

  prod = pd.read_parquet(settings.GOLD_DIR / "dim_products.parquet")
  logger.info(f"Loaded {len(prod)} rows and {len(prod.columns)} columns")

  for name, df, col in [("crm_sales", sales, "customer_id"), ("dim_customers", cust, "customer_id"),("dim_products", prod, "product_id")]:
    if col not in df.columns:
      raise ValueError(f"{name}.parquet missing '{col}'")

  sk_lookup = {}

  for pid, pn, sdate in prod[["product_id", "product_number", "product_start_date"]].itertuples(index=False):
    segs = pn.split("-")
    if len(segs) == 4 and segs[1] == "PE":
      continue
    if len(segs) == 5:
      sk_lookup.setdefault("-".join(segs[2:5]), []).append((pid, sdate, 2))
      sk_lookup.setdefault("-".join(segs[2:4]), []).append((pid, sdate, 3))
    elif len(segs) == 4:
      sk_lookup.setdefault("-".join(segs[2:4]), []).append((pid, sdate, 1))

  logger.info(f"Built lookup: {len(sk_lookup)} distinct sales keys")

  def resolve(sales_key, order_date):
    cands = sk_lookup.get(sales_key, [])
    if not cands:
        return None, "no_candidates"

    min_pri = min(c[2] for c in cands)
    top = [c for c in cands if c[2] == min_pri]
    if pd.isna(order_date):
        best = max(top, key=lambda c: (c[1] if pd.notna(c[1]) else pd.Timestamp.min, -c[0]))
        return best[0], "date_null_fallback"

    valid = [c for c in top if pd.notna(c[1]) and c[1] <= order_date]
    if not valid:
        earliest = min(top, key=lambda c: (c[1] if pd.notna(c[1]) else pd.Timestamp.max, c[0]))
        return earliest[0], "orphan_before_versions"

    best = max(valid, key=lambda c: (c[1], -c[0]))
    return best[0], "ok"

  results = sales.apply(lambda r: resolve(r["product_number"], r["order_date"]), axis=1, result_type="expand")

  sales["product_id"] = results[0].values

  sales["dq_reason"] = results[1].values

  sales["dq_amount_mismatch"] = sales["sales_amount"]!=sales["quantity"] * sales["price"]

  sales["data_quality_flag"] = (sales["dq_reason"] != "ok") | sales["dq_amount_mismatch"]

  sales["unit_price"] = (sales["sales_amount"] / sales["quantity"]).round(2)

  sales = sales.drop(columns=["product_number", "product_category_id"])

  logger.info("=== VERIFICATION ===")

  logger.info(f"rows: {len(sales)}")

  logger.info(f"product_id nulls: {sales['product_id'].isna().sum()}")

  logger.info(f"customer_id nulls: {sales['customer_id'].isna().sum()}")

  logger.info(f"dq_reason distribution:\n{sales['dq_reason'].value_counts().to_string()}")

  logger.info(f"dq_amount_mismatch: {sales['dq_amount_mismatch'].sum()}")

  logger.info(f"data_quality_flag: {sales['data_quality_flag'].sum()}")

  logger.info(f"order_date nulls: {sales['order_date'].isna().sum()}")

  logger.info(f"unit_price nulls: {sales['unit_price'].isna().sum()}")

  logger.info(f"sales_amount sum: {sales['sales_amount'].sum():,.2f}")

  logger.info(f"quantity sum: {sales['quantity'].sum():,}")

  
  output_path = settings.GOLD_DIR / "fact_sales.parquet"

  sales.to_parquet(output_path, index=False)

  logger.info(f"Written {len(sales)} rows to {output_path}")

if __name__ == "__main__":
  create_fact_sales()
  