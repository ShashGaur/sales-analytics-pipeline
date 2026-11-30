from config import settings
from src.utils.logger import get_logger
import pandas as pd

logger = get_logger(__name__)

def diagnostic():

  p = pd.read_parquet(settings.SILVER_DIR / "crm_products.parquet")
  s = pd.read_parquet(settings.SILVER_DIR / "crm_sales.parquet")
  c = pd.read_parquet(settings.SILVER_DIR / "erp_px_cat_g1v2.parquet")

  print("1. products rows:        ", len(p),  "(expect 397)")
  print("2. sales rows:           ", len(s),  "(expect 60398)")
  print("3. products null cat:    ", p["product_category_id"].isna().sum(), "(expect 0)")
  print("4. sales null cat:       ", s["product_category_id"].isna().sum(), "(expect 0)")
  print("5. products not in cat:  ", (~p["product_category_id"].isin(c["category_id"])).sum(), "(expect 0)")
  print("6. sales not in cat:     ", (~s["product_category_id"].isin(c["category_id"])).sum(), "(expect 0)")

  only_in_sales = set(s["product_category_id"]) - set(p["product_category_id"])
  print("7. sales-only cats:      ", only_in_sales, "(expect set())")

  print("8. sales dist sum:       ", s["product_category_id"].value_counts().sum(), "(expect 60398)")
  print("   products dist sum:    ", p["product_category_id"].value_counts().sum(), "(expect 397)")
    
  # print(prod["product_number"].str.len().value_counts())
  # print(sales["product_number"].str.len().value_counts())
  # print(cat["category_id"].str.len().value_counts())

  # print(prod["product_number"].str.split("-").str.len().value_counts())
  # print(sales["product_number"].str.split("-").str.len().value_counts())
  # print(cat["category_id"].str.split("_").str.len().value_counts())

  # logger.info(f"D2 — Category Letter Frequency")

  # print(prod["product_number"].str[:2].value_counts(dropna=False))
  # print(sales["product_number"].str[:2].value_counts(dropna=False))
  # print(cat["category_id"].str[:2].value_counts(dropna=False))

  # logger.info(f"D3 — Test the Canonicalization for Products")

  # prod_canonical = prod["product_number"].str[:2] + "_" + prod["product_number"].str[3:5]

  # match_mask = prod_canonical.isin(cat["category_id"])
  
  # print(f"Products matching: {match_mask.sum()} / {len(prod)}")

  # print(prod.loc[~match_mask, "product_number"].head(20))
  # print(prod_canonical[~match_mask].head(20))
  

  # logger.info(f"D4 — Do Sales Products Overlap Products?")

  # in_products = sales["product_number"].isin(prod["product_number"])
  # print(f"Sales keys found in products: {in_products.sum()} / {len(sales)}")

  # print(sales.loc[~in_products, "product_number"].head(20))
  # print(sales.loc[~in_products, "product_number"].nunique())

  # logger.info(f"D5 — Print the full 37-row cat table")

  # print(cat.to_string())

  # logger.info(f"D6 — Sales prefix vs cat subcategory (the hypothesis test)")

  # cat_subcats = set(cat["category_id"].str[3:])
  # sales_prefs = set(sales["product_number"].str[:2])

  # print("Sales prefixes:", sorted(sales_prefs))
  # print("Cat subcats:", sorted(cat_subcats))
  # print("Overlap (sales prefix == cat subcat):", sorted(sales_prefs & cat_subcats))
  # print("Sales prefixes NOT in cat subcats:", sorted(sales_prefs - cat_subcats))

  # logger.info(f"D7 — Sample keys per sales prefix, with segment-count breakdown")

  # sales_pref = sales["product_number"].str[:2]
  # for pref in sorted(sales_pref.unique()):
  #   sub = sales.loc[sales_pref == pref, "product_number"]
  #   seg_counts = sub.str.split("-").str.len().value_counts().to_dict()
  #   print(f"{pref:3} | n={len(sub):6} | segs={seg_counts} | sample={sub.iloc[0]!r}")

  # Append to src/silver/diagnostic.py — new function, called from diagnostic() or main

#   def d8_segment_match(prod, sales):
#     logger.info("D8 — Segment-aware match (T1 contiguous, T2 subset, T3 none)")

#     # ---------- Step 1: build segment lists ----------
#     prod_keys = prod["product_number"].tolist()
#     prod_segs = [k.split("-") for k in prod_keys]

#     uniq_sales = sales["product_number"].drop_duplicates().tolist()

#     # ---------- Step 2: helper functions ----------
#     def contiguous_match(sales_segs, prod_segs):
#         """Return start index if sales_segs appear consecutively in prod_segs."""
#         n, m = len(sales_segs), len(prod_segs)
#         if n > m:
#             return None
#         for i in range(m - n + 1):
#             if prod_segs[i:i + n] == sales_segs:
#                 return i
#         return None

#     def subset_match(sales_segs, prod_segs):
#         """Return True if every sales segment is present in prod_segs (any order)."""
#         return set(sales_segs).issubset(set(prod_segs))

#     # ---------- Step 3: classify each unique sales key ----------
#     rows = []
#     for s in uniq_sales:
#         s_segs = s.split("-")
#         t1 = None   # (product_key, pos)
#         t2 = None   # product_key

#         for p_key, p_segs in zip(prod_keys, prod_segs):
#             if t1 is None:
#                 pos = contiguous_match(s_segs, p_segs)
#                 if pos is not None:
#                     t1 = (p_key, pos)
#             if t2 is None and subset_match(s_segs, p_segs):
#                 t2 = p_key
#             if t1 is not None and t2 is not None:
#                 break

#         if t1:
#             rows.append({"sales_key": s, "tier": "T1",
#                         "product_key": t1[0], "pos": t1[1]})
#         elif t2:
#             rows.append({"sales_key": s, "tier": "T2",
#                         "product_key": t2, "pos": None})
#         else:
#             rows.append({"sales_key": s, "tier": "T3",
#                         "product_key": None, "pos": None})

#     df = pd.DataFrame(rows)
#     df["prefix"] = df["sales_key"].str[:2]

#     # ---------- Step 4: report ----------
#     print("\n=== Tier counts ===")
#     print(df["tier"].value_counts().to_string())

#     print("\n=== T1 matches (all) ===")
#     t1_df = df[df["tier"] == "T1"][["sales_key", "product_key", "pos"]]
#     print(t1_df.head(20).to_string(index=False))
#     if len(t1_df) > 20:
#         print(f"... ({len(t1_df) - 20} more)")

#     print("\n=== T2-only (ambiguous — investigate) ===")
#     t2_df = df[df["tier"] == "T2"][["sales_key", "product_key"]]
#     print(t2_df.to_string(index=False) if len(t2_df) else "(none)")

#     print("\n=== T3 unmatched (all) ===")
#     t3_df = df[df["tier"] == "T3"][["sales_key", "prefix"]]
#     print(t3_df.to_string(index=False) if len(t3_df) else "(none)")

#     print("\n=== Per-prefix coverage ===")
#     coverage = df.groupby(["prefix", "tier"]).size().unstack(fill_value=0)
#     coverage = coverage.reindex(columns=["T1", "T2", "T3"], fill_value=0)
#     coverage["total"] = coverage.sum(axis=1)
#     print(coverage.sort_values("total", ascending=False).to_string())

#     # ---------- Sanity check ----------
#     total = coverage["total"].sum()
#     assert total == len(uniq_sales), f"MISMATCH: {total} vs {len(uniq_sales)}"
#     print(f"\n✅ Sanity: {total} unique sales keys classified = {len(uniq_sales)}")

#   d8_segment_match(prod, sales)


  # Call it from diagnostic():
  # d8_segment_match(prod, sales)


    # p = pd.read_parquet(settings.SILVER_DIR / "crm_products.parquet")
    # cat = pd.read_parquet(settings.SILVER_DIR / "erp_px_cat_g1v2.parquet")

    # print("V1 row count:              ", len(p), "(expect 397)")
    # print("V2 date dtype:             ", p["product_start_date"].dtype, "(expect datetime64)")
    # print("V3 end_date nulls:         ", p["product_end_date"].isna().sum(), "(expect 397)")
    # print("V4 product_line values:    ", p["product_line"].value_counts().to_dict(), "(expect Road/Mountain/Sport/Touring/Unknown only)")
    # print("V5 category_id present:    ", "product_category_id" in p.columns, "(expect True)")
    # print("V6 cat_ids NOT in cat:     ", (~p["product_category_id"].isin(cat["category_id"])).sum(), "(expect 0)")


if __name__ == "__main__":
  diagnostic()