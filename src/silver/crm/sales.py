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
