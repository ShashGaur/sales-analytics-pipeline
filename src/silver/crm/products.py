from config import settings
from src.utils.logger import get_logger
import pandas as pd

logger=get_logger(__name__)

def clean_crm_products():
  df=pd.read_parquet(settings.BRONZE_DIR/"crm_prd_info.parquet")

  cat=pd.read_parquet(settings.SILVER_DIR/"erp_px_cat_g1v2.parquet")

  logger.info(f"Loaded {len(df)} rows and {len(df.columns)} columns")

  stringcols=df.columns[df.dtypes=="str"]

  for col in stringcols:
    df[col]=df[col].str.strip()
  
  logger.info(f"Trimmed unnecessary whitespaces from {len(stringcols)} columns")

  df["prd_start_dt"] = pd.to_datetime(df["prd_start_dt"], format=settings.DATE_FORMAT_YMD, errors="coerce")

  df["prd_end_dt"] = pd.to_datetime(df["prd_end_dt"], format=settings.DATE_FORMAT_YMD, errors="coerce")

  logger.info(f"Normalized string dates to Date format")

  numn=df['prd_cost'].isna().sum()

  df['prd_cost']=df['prd_cost'].fillna(0)

  logger.info(f"Replaced {numn} null costs with 0")

  counts = df["prd_line"].value_counts(dropna=False)

  logger.info(f"prd_line raw values: {counts}")

  PRD_LINE_MAP={"R": "Road", "M": "Mountain", "S": "Sport","T": "Touring"}

  df["prd_line"] = df["prd_line"].str.upper().map( PRD_LINE_MAP).fillna("Unknown")
  
  logger.info(f"Normalized product line names")

  start_after_end = ((df["prd_start_dt"].notna()) & (df["prd_end_dt"].notna()) & (df["prd_start_dt"] >= df["prd_end_dt"])).sum()

  both_missing = (df["prd_start_dt"].isna() & df["prd_end_dt"].isna()).sum()

  start_missing=(df["prd_start_dt"].isna()).sum()

  if start_after_end:
    logger.warning(f"{start_after_end} rows have start_date >= end_date")

    bad_mask=df['prd_start_dt'].notna() & df['prd_end_dt'].notna() & (df["prd_start_dt"] >= df["prd_end_dt"])

    gaps = (df.loc[bad_mask, "prd_start_dt"] - df.loc[bad_mask, "prd_end_dt"]).dt.days

    logger.warning(f"Gap (start - end) days — min:{gaps.min()}, max:{gaps.max()}, std:{gaps.std():.2f}")

    df.loc[bad_mask,"prd_end_dt"]=pd.NaT

    logger.info(f"Nulled end_date for {start_after_end} rows — unrecoverable, kept as active versions")

  end_missing=(df["prd_end_dt"].isna()).sum()

  if both_missing:
    logger.warning(f"{both_missing} rows have both start and end dates missing")

  if start_missing:
    logger.warning(f"{start_missing} rows have missing start dates")

  if end_missing:
    logger.info(f"{end_missing} rows have missing end date")

  dup_rows = df.duplicated().sum()
  
  logger.info(f"Full-row duplicates found: {dup_rows}")

  if dup_rows:
    df = df.drop_duplicates()
    logger.info(f"Dropped {dup_rows} full-row duplicate rows")

  product_category_id=df['prd_key'].str[:2]+"_"+df['prd_key'].str[3:5]

  prodcat_prsnt=product_category_id.isin(cat["category_id"])

  logger.warning(f'Following products do not match erp product categories {df.loc[~prodcat_prsnt,'prd_key'].to_dict()}')

  df['product_category_id']=product_category_id

  df.loc[~prodcat_prsnt,'product_category_id']=df.loc[~prodcat_prsnt,'product_category_id'].str[:2]+'_'+df.loc[~prodcat_prsnt,'prd_key'].str[6:8]

  logger.info(f'Transformed product_category_ids keys:\n{df.loc[~prodcat_prsnt,'product_category_id']}')

  logger.info(df['product_category_id'].value_counts(dropna=False).to_dict())

  remaining = (~df["product_category_id"].isin(cat["category_id"])).sum()

  logger.info(f"product_category_id values NOT in cat table: {remaining}")

  df = df.rename(columns=settings.RENAME_PRD_INFO)
  
  logger.info("Renamed columns")

  output_path=settings.SILVER_DIR/"crm_products.parquet"

  df.to_parquet(output_path, index=False)

  logger.info(f"Written {len(df)} rows to {output_path}")

if __name__ == "__main__":
  clean_crm_products()
