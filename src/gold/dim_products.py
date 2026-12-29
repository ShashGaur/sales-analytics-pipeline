from config import settings
from src.utils.logger import get_logger
import pandas as pd

logger=get_logger(__name__)

def create_dim_prod():

  prod = pd.read_parquet(settings.SILVER_DIR / "crm_products.parquet")
  logger.info(f"Loaded {len(prod)} rows and {len(prod.columns)} columns")

  cat = pd.read_parquet(settings.SILVER_DIR / "erp_px_cat_g1v2.parquet")
  logger.info(f"Loaded {len(cat)} rows and {len(cat.columns)} columns")

  for name, df, col in [("crm_products", prod, "product_category_id"), ("erp_px_cat_g1v2", cat, "category_id")]:
    if col not in df.columns:
      raise ValueError(f"{name}.parquet missing '{col}' — check Silver state / Task 14 output")

  merged = prod.merge(cat, left_on="product_category_id", right_on="category_id", how="left")

  logger.info(f"After merge: {len(merged)} rows")

  logger.info(f"category nulls: {merged['category'].isna().sum()}")

  logger.info(f"subcategory nulls: {merged['subcategory'].isna().sum()}")

  logger.info(f"maintenance nulls: {merged['maintenance'].isna().sum()}")

  merged = merged.drop(columns=["category_id"])

  logger.info("=== VERIFICATION ===")

  logger.info(f"rows: {len(merged)}")

  logger.info(f"product_id unique: {merged['product_id'].nunique()}")

  logger.info(f"product_number unique: {merged['product_number'].nunique()}")

  logger.info(f"category nulls: {merged['category'].isna().sum()}")

  logger.info(f"subcategory nulls: {merged['subcategory'].isna().sum()}")

  logger.info(f"maintenance nulls: {merged['maintenance'].isna().sum()}")

  logger.info(f"category distribution:\n{merged['category'].value_counts(dropna=False).to_string()}")

  logger.info(f"maintenance distribution:\n{merged['maintenance'].value_counts(dropna=False).to_string()}")

  co_pd = merged[merged["product_category_id"] == "CO_PD"]

  logger.info(f"CO_PD products: {len(co_pd)}")

  logger.info(f"CO_PD categories: {co_pd['category'].unique().tolist()}")
              
  logger.info(f"CO_PD subcategories: {co_pd['subcategory'].unique().tolist()}")

  output_path = settings.GOLD_DIR / "dim_products.parquet"

  merged.to_parquet(output_path, index=False)
  
  logger.info(f"Written {len(merged)} rows to {output_path}")

if __name__ == "__main__":
  create_dim_prod()
  