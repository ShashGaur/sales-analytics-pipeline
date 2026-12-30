from config import settings
from src.utils.logger import get_logger
import pandas as pd

logger=get_logger(__name__)

def clean_crm_sales():

  df=pd.read_parquet(settings.BRONZE_DIR/"crm_sales_details.parquet")

  products = pd.read_parquet(settings.SILVER_DIR / "crm_products.parquet")

  cat=pd.read_parquet(settings.SILVER_DIR/"erp_px_cat_g1v2.parquet")
  
  logger.info(f"Loaded {len(df)} rows and {len(df.columns)} columns")

  logger.info(f"Loaded {len(products)} rows and {len(products.columns)} columns for lookup")

  logger.info(f"Loaded {len(cat)} rows and {len(cat.columns)} columns for category match")

  if "product_category_id" not in products.columns:
    raise ValueError('Products do not contain category IDs — run products.py first')
  
  stringcols=df.columns[df.dtypes=="str"]
  
  for col in stringcols:
    df[col]=df[col].str.strip()
    
  logger.info(f"Trimmed unnecessary whitespaces from {len(stringcols)} columns")

  # Date parsing — int YYYYMMDD -> datetime; bad values -> NaT
  df["sls_order_dt"] = pd.to_datetime(df["sls_order_dt"].astype(str), format="%Y%m%d", errors="coerce")
  df["sls_ship_dt"] = pd.to_datetime(df["sls_ship_dt"].astype(str), format="%Y%m%d", errors="coerce")
  df["sls_due_dt"] = pd.to_datetime(df["sls_due_dt"].astype(str), format="%Y%m%d", errors="coerce")
  logger.info("Normalized integer dates to Date format")

  # Fix bad sales amounts — recover from qty * abs(price)
  bad_sales = (df["sls_sales"].isna()) | (df["sls_sales"] <= 0)
  bad_sales_count = bad_sales.sum()
  df.loc[bad_sales, "sls_sales"] = df.loc[bad_sales, "sls_quantity"] * df.loc[bad_sales, "sls_price"].abs()
  logger.info(f"Fixed {bad_sales_count} bad sales amounts")

  # Fix bad prices — recover from abs(sales / qty)
  bad_price = (df["sls_price"].isna()) | (df["sls_price"] <= 0)
  bad_price_count = bad_price.sum()
  df.loc[bad_price, "sls_price"] = (df.loc[bad_price, "sls_sales"] / df.loc[bad_price, "sls_quantity"]).abs()
  logger.info(f"Fixed {bad_price_count} bad prices")

  # Re-check remaining bad
  bad_sales_cn2 = ((df["sls_sales"].isna()) | (df["sls_sales"] <= 0)).sum()
  logger.info(f"Remaining {bad_sales_cn2} bad sales")
  bad_price_cn2 = ((df["sls_price"].isna()) | (df["sls_price"] <= 0)).sum()
  logger.info(f"Remaining {bad_price_cn2} bad prices")

  # Mismatch audit — the 10 deferred for Gold
  mismatch = (df["sls_sales"] != df["sls_quantity"] * df["sls_price"])
  logger.info(f"Business rule mismatches after fix: {mismatch.sum()}")
  logger.warning(f"Deferred mismatches (sample):\n"f"{df.loc[mismatch, ['sls_ord_num', 'sls_quantity', 'sls_sales', 'sls_price']].head(10).to_string()}")

  # Dup audit
  dup_rows = df.duplicated().sum()
  logger.info(f"Full-row duplicates found: {dup_rows}")
  if dup_rows:
      df = df.drop_duplicates()
      logger.info(f"Dropped {dup_rows} full-row duplicate rows")

  lookup = {}
  excluded = []

  for row in products.itertuples():
    segs = row.product_number.split("-")
  
    if len(segs) == 4 and segs[1] == "PE":
      excluded.append(row.product_number)
      continue

    
    if len(segs) == 5:
      lookup["-".join(segs[2:5])] = row.product_category_id  
      lookup["-".join(segs[2:4])] = row.product_category_id  
  
    elif len(segs) == 4:
      lookup["-".join(segs[2:4])] = row.product_category_id  

    else:
      excluded.append(row.product_number)

  df["product_category_id"] = df["sls_prd_key"].map(lookup)

  notna = df["product_category_id"].notna().sum()

  isna = df["product_category_id"].isna().sum()

  logger.info(f"product_category_id notna: {notna} / {len(df)}")

  logger.info(f"product_category_id nulls: {isna}")

  logger.info(f"Built lookup with {len(lookup)} entries")

  logger.warning(f"Excluded {len(excluded)} products (no valid sales tail): {excluded}")


  not_in_cat = (~df["product_category_id"].isin(cat["category_id"])).sum()

  logger.info(f"product_category_id values NOT in cat table: {not_in_cat}")

  logger.info(
    f"sales category distribution (top 10):\n"
    f"{df['product_category_id'].value_counts().head(10).to_string()}"
  )


  df = df.rename(columns=settings.RENAME_SALES_DETAILS)

  logger.info("Renamed columns")

  output_path = settings.SILVER_DIR / "crm_sales.parquet"

  df.to_parquet(output_path, index=False)
  
  logger.info(f"Written {len(df)} rows to {output_path}")


if __name__ == "__main__":
  clean_crm_sales()
