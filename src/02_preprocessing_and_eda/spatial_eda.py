"""
Spatial EDA for GEE Extracted Data
===================================
Performs an Exploratory Data Analysis (EDA) on all raw GEE CSVs.
Leverages the GPU (cuDF) if available for faster data processing.
Checks for:
  - 0 values
  - NaN / Null values
  - Data ranges (Min, Max) for each numerical column
"""

import os
import glob
import time

try:
    import cudf as pd_engine
    GPU_ENABLED = True
    print("🚀 Hardware Acceleration: NVIDIA GPU Enabled (cuDF)")
except ImportError:
    import pandas as pd_engine
    GPU_ENABLED = False
    print("⚠️ Hardware Acceleration: cuDF not found. Falling back to CPU (Pandas)")

def perform_eda(directory):
    csv_paths = glob.glob(os.path.join(directory, '**', '*.csv'), recursive=True)
    
    if not csv_paths:
        print(f"❌ No CSV files found in '{directory}'!")
        return
        
    print(f"🔍 Found {len(csv_paths)} CSV datasets for EDA.\n")
    
    start_time = time.time()
    
    for path in sorted(csv_paths):
        filename = os.path.basename(path)
        print(f"{'='*90}")
        print(f"📊 Dataset: {filename}")
        
        # Load data to the engine (GPU or CPU)
        df = pd_engine.read_csv(path)
        print(f"   Shape: {df.shape[0]} rows, {df.shape[1]} columns")
        
        # Determine numeric columns
        numeric_cols = df.select_dtypes(include=['number']).columns
        
        # GPU calculation of metrics
        # .sum() computation happens on the GPU if cudf is used
        nans = df.isna().sum()
        zeros = (df == 0).sum()
        
        mins = df[numeric_cols].min()
        maxs = df[numeric_cols].max()
        
        # Pull the aggregated tiny Series back to CPU for easy loop/print formatting
        if GPU_ENABLED:
            nans = nans.to_pandas()
            zeros = zeros.to_pandas()
            mins = mins.to_pandas()
            maxs = maxs.to_pandas()
            
        print("\n   --- Column Metrics ---")
        print(f"   {'Column':<18} | {'Nulls':<6} | {'Zeros':<6} | {'Min':<15} | {'Max':<15}")
        print(f"   {'-'*18}-+-{'-'*6}-+-{'-'*6}-+-{'-'*15}-+-{'-'*15}")
        
        for col in df.columns:
            nan_cnt = int(nans.get(col, 0))
            zero_cnt = int(zeros.get(col, 0))
            
            if col in numeric_cols:
                # Format numeric min/max safely
                c_min = mins[col]
                c_max = maxs[col]
                
                # Check if it's a float to add decimals, otherwise print as is
                min_str = f"{c_min:.4f}" if isinstance(c_min, float) else str(c_min)
                max_str = f"{c_max:.4f}" if isinstance(c_max, float) else str(c_max)
                
                print(f"   {col:<18} | {nan_cnt:<6} | {zero_cnt:<6} | {min_str:<15} | {max_str:<15}")
            else:
                print(f"   {col:<18} | {nan_cnt:<6} | {zero_cnt:<6} | {'N/A (Categ)':<15} | {'N/A (Categ)':<15}")
                
        print(f"{'='*90}\n")
        
    elapsed = time.time() - start_time
    print(f"✅ EDA Completed for {len(csv_paths)} files in {elapsed:.2f} seconds.")

if __name__ == '__main__':
    TARGET_DIR = 'data/1_raw_gee'
    perform_eda(TARGET_DIR)
