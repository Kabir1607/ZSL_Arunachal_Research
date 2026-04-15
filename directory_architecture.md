# AI Agent Directives: File Placement & Architecture Rules

## Core Operational Rules
1. **Python Scripts Only:** Do not generate, suggest, or modify `.ipynb` Jupyter Notebooks. All Data Science workflows (including EDA, PCA, and visualization) must be written as executable `.py` scripts that output figures to a dedicated local directory or display them dynamically.
2. **Absolute Separation of Data and Logic:** Python scripts must ONLY reside in the `src/` directory. Data must ONLY reside in the `data/` directory. Never hardcode data within a script.
3. **Reference Code Immunity:** The `reference_code/` folder is strictly read-only. Use it for context on cloud-masking or legacy approaches, but do not overwrite files within it. 
4. **Relative Pathing:** All scripts must be designed to run from the root `NFC_Research/` directory. Use relative paths (e.g., `data/1_raw_gee/map.tif`) in all generated code.

## Directory Mapping for AI Agent Task Execution

When generating code, the AI must place the file in the correct sub-directory based on the pipeline phase:

### The `data/` Hierarchy (State & Storage)
* **`0_raw_ground_truth/`**: The starting point. Contains the raw GPS coordinate files (Dataset 1, 2, and 3) prior to any Earth Engine data extraction.
* **`1_raw_gee/`**: The landing zone for GEE `.geotiff` outputs and the initial merged CSVs containing pixel data. Subdivided by the GEE Temporal Reference testing axis (Axis 5):
    * **`date_accurate/`**: Extractions where imagery is filtered to the actual date/year of each ground truth point.
    * **`not_date_accurate/`**: Extractions where imagery is filtered to a standard reference year (2025), regardless of point origin date.
* **`2_interim/`**: Intermediary CSVs where missing values are handled, and duplicates are dropped.
* **`3_ml_ready/`**: The final matrices fed to the ML models. Data here is binned to standard taxonomy, topologically corrected, and scaled.
* **`4_spatial_inference/`**: Final, stitched `.geotiff` maps representing the 40-year LULC predictions.

### The `src/` Hierarchy (Execution Logic)
* **`01_extraction/`**: Scripts related to pinging Google Earth Engine APIs and using `rasterio` to sample pixel values at target coordinate locations.
* **`02_preprocessing_and_eda/`**: Scripts for data cleaning, calculating Moran's I, LULC binning taxonomies, PCA, and LDA separability tests.
* **`03_modeling/`**: Scripts for Optuna hyperparameter tuning, defining tree-based models, and implementing `GroupKFold` spatial cross-validation and fold-isolated SMOTE. 
* **`04_evaluation/`**: Scripts for generating classification reports, confusion matrices, and exporting performance graphs.
* **`05_inference/`**: The deployment scripts that take a trained `.pkl` model and run it across massive full-state GeoTIFFs using block-by-block processing.