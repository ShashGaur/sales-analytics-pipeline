from config import settings
from src.utils.logger import get_logger
import duckdb

logger = get_logger(__name__)


def run_kpis():
    con = duckdb.connect()  # in-memory

    for name in ["dim_customers", "dim_products", "fact_sales"]:
        path = settings.GOLD_DIR / f"{name}.parquet"
        if not path.exists():
            raise FileNotFoundError(f"{path} missing — run Gold layer first")
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{path}')")
        logger.info(f"Registered view: {name}")

    sql_dir = settings.ROOT / "sql" / "analytics"
    sql_files = sorted(sql_dir.glob("*.sql"))
    if not sql_files:
        raise FileNotFoundError(f"No .sql files in {sql_dir}")

    out_dir = settings.ROOT / "outputs" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)

    for sql_file in sql_files:
        kpi = sql_file.stem
        logger.info(f"Running KPI: {kpi}")
        with open(sql_file) as f:
            query = f.read()
        df = con.execute(query).fetchdf()
        out_path = out_dir / f"{kpi}.csv"
        df.to_csv(out_path, index=False)
        logger.info(f"  → {len(df)} rows written to {out_path.name}")

    con.close()
    logger.info(f"Completed {len(sql_files)} KPIs")


if __name__ == "__main__":
    run_kpis()