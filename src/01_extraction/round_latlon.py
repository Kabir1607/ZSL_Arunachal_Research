"""
Round lat and lon columns to 6 decimal places in-place for:
  - dataset_3_hybrid/raw_dataset_hybrid
  - dataset_1_onground/raw_on_ground.csv
"""
import pandas as pd
import os

BASE_DIR = os.path.join("data", "0_raw_ground_truth")

files = [
    os.path.join(BASE_DIR, "dataset_3_hybrid", "raw_dataset_hybrid"),
    os.path.join(BASE_DIR, "dataset_1_onground", "raw_on_ground.csv"),
]

for fpath in files:
    print(f"Processing: {fpath}")
    df = pd.read_csv(fpath)
    
    # Coerce to numeric in case of dirty string values
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    
    nan_lat = df["lat"].isna().sum()
    nan_lon = df["lon"].isna().sum()
    if nan_lat or nan_lon:
        print(f"  WARNING: {nan_lat} NaN lat, {nan_lon} NaN lon after coercion")
    
    before_lat = df["lat"].head(3).tolist()
    before_lon = df["lon"].head(3).tolist()
    
    df["lat"] = df["lat"].round(6)
    df["lon"] = df["lon"].round(6)
    
    after_lat = df["lat"].head(3).tolist()
    after_lon = df["lon"].head(3).tolist()
    
    print(f"  lat (before -> after): {before_lat} -> {after_lat}")
    print(f"  lon (before -> after): {before_lon} -> {after_lon}")
    
    df.to_csv(fpath, index=False)
    print(f"  Saved ({len(df)} rows).\n")

print("Done.")
