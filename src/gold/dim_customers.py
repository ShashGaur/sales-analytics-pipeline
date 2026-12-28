from config import settings
from src.utils.logger import get_logger
import pandas as pd
import numpy as np

logger=get_logger(__name__)

def create_dim_cust():

  crm_cust= pd.read_parquet(settings.SILVER_DIR / "crm_customers.parquet")
  logger.info(f"Loaded {len(crm_cust)} rows and {len(crm_cust.columns)} columns")

  erp_cust= pd.read_parquet(settings.SILVER_DIR / "erp_cust_az12.parquet")
  logger.info(f"Loaded {len(erp_cust)} rows and {len(erp_cust.columns)} columns")

  erp_loc  = pd.read_parquet(settings.SILVER_DIR / "erp_loc_a101.parquet")
  logger.info(f"Loaded {len(erp_loc)} rows and {len(erp_loc.columns)} columns")

  for name, df in [("crm_customers", crm_cust), ("erp_cust_az12", erp_cust), ("erp_loc_a101", erp_loc)]:
    if "customer_number" not in df.columns:
        raise ValueError(f"{name}.parquet missing 'customer_number' — check RENAME map / Silver state")

  merged = crm_cust.merge(erp_cust, on="customer_number", how="left", suffixes=("_crm", "_erp"))

  logger.info(f"After merge with erp_cust: {len(merged)} rows, "f"birthdate nulls: {merged['birthdate'].isna().sum()}, "f"gender_erp nulls: {merged['gender_erp'].isna().sum()}")

  merged = merged.merge(erp_loc, on="customer_number",how="left")

  logger.info(f"After merge with erp_loc:  {len(merged)} rows, "f"country nulls: {merged['country'].isna().sum()}")

  crm_gender = merged["gender_crm"].replace({"n/a": "Unknown"})

  erp_gender = merged["gender_erp"]

  gender=crm_gender.copy()

  logger.info(f'Normalized CRM "n/a" to "Unknown"')

  gnd_msk=(gender=="Unknown")

  merged["gender_conflict"] = ((crm_gender != erp_gender) & (crm_gender != "Unknown") & (erp_gender != "Unknown"))

  gender.loc[gnd_msk]=merged.loc[gnd_msk, "gender_erp"]

  merged['gender']=gender

  merged = merged.drop(columns=["gender_crm", "gender_erp"])

  logger.info(f"gender distribution:\n{merged['gender'].value_counts(dropna=False).to_string()}")

  logger.info(f"gender_conflict rows: {merged['gender_conflict'].sum()}")

  today = pd.Timestamp.today().normalize()

  bad = merged["birthdate"] > today

  bad_count = int(bad.sum())

  merged.loc[bad, "birthdate"] = pd.NaT

  logger.info(f"Nulled {bad_count} future birthdates (sentinels + typos)")

  snapshot = merged["created_date"].max()
  logger.info(f"Snapshot date (max created_date): {snapshot.date()}")

  merged["age"] = np.floor((snapshot - merged["birthdate"]).dt.days / 365.25).astype("Int64")

  logger.info(f"age nulls: {merged['age'].isna().sum()}")

  logger.info(f"age range: {merged['age'].min()} – {merged['age'].max()}")

  logger.info("=== VERIFICATION ===")

  logger.info(f"rows: {len(merged)}")

  logger.info(f"customer_id unique: {merged['customer_id'].nunique()}")

  logger.info(f"gender nulls: {merged['gender'].isna().sum()}")

  logger.info(f"gender 'n/a': {(merged['gender'] == 'n/a').sum()}")

  logger.info(f"gender 'Unknown': {(merged['gender'] == 'Unknown').sum()}")

  logger.info(f"gender_conflict: {merged['gender_conflict'].sum()}")

  logger.info(f"birthdate nulls: {merged['birthdate'].isna().sum()}")

  logger.info(f"age nulls: {merged['age'].isna().sum()}")

  logger.info(f"country nulls: {merged['country'].isna().sum()}")

  logger.info(f"country 'Unknown': {(merged['country'] == 'Unknown').sum()}")

  output_path = settings.GOLD_DIR / "dim_customers.parquet"

  merged.to_parquet(output_path, index=False)

  logger.info(f"Written {len(merged)} rows to {output_path}")

if __name__ == "__main__":
  create_dim_cust()
  