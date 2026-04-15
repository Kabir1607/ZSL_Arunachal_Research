# AI Agent Context: Arunachal Pradesh 40-Year LULC Experimental Pipeline

## 1. Project Overview
This repository contains a comprehensive 40-year (1985-2025) Land Use Land Cover (LULC) classification pipeline for Arunachal Pradesh, India (including a 50km buffer). The data is strictly derived from harmonized Landsat (5, 7, 8, 9) imagery, filtered exclusively to December to prevent monsoon phenology bleed. 

The goal is to execute a massive A/B testing matrix across datasets, feature engineering techniques, and machine learning models to identify the optimal pipeline for generating physically accurate, full-state spatial classification maps.

## 2. The Multi-Axis Testing Matrix
Every phase of this project must be evaluated against the following testing axes:

* **Axis 1: Dataset Provenance**
    * `Dataset-1`: Pure on-ground GPS points collected by field teams.
    * `Dataset-2`: Points collected via manual visual identification on GEE.
    * `Dataset-3`: Hybrid combination of Dataset 1 and 2.
* **Axis 2: LULC Binning Taxonomy**
    * Testing varying levels of hierarchical binning (e.g., merging minor agricultural classes vs. keeping them distinct) to maximize spectral separability.
* **Axis 3: Cloud Masking Strategy** (Reference: `mass_data_extraction_reference.py`)
    * `Strategy A`: Traditional Minimum-Cloud sorting (Strict `<2` vs Loose `<=2`) followed by Median compositing.
    * `Strategy B`: Advanced Medoid compositing integrated with a 3D NASADEM "Hillshade Rescue" algorithm to prevent masking steep mountain shadows.
* **Axis 4: Algorithm Selection**
    * *Tree-based:* Random Forest, XGBoost, LightGBM.
    * *Margin/Distance-based:* SVM.
    * *Future Scope:* Spatial ensembles using CNNs and LSTMs.
* **Axis 5: GEE Temporal Reference**
    * `date_accurate`: GEE data is extracted relative to the actual date/year from which each ground truth point originates.
    * `not_date_accurate`: GEE data is extracted relative to a standard reference year (2025), regardless of the point's original collection date.

## 3. The LULC Pipeline Architecture

### Phase 1: Data Extraction & Preprocessing
* **Cleaning & EDA:** Drop spatial duplicates, handle missing values, and scale indices (e.g., NDVI, NDWI, PRI) mathematically to `int16` for memory efficiency.
* **Extraction:** Point-based extraction from massive GEE raster exports.
* **Binning:** Apply hierarchical dictionaries to map messy raw field notes to standardized Level-1/Level-2 targets.

### Phase 2: Unsupervised Learning & Feature Engineering
* **Dimensionality Reduction:** Execute PCA to understand variance.
* **Supervised Projection:** Use LDA (Linear Discriminant Analysis) to assess the linear separability of the binned classes.
* *Objective:* Determine if engineered cluster IDs should be added as hybrid features for Phase 3.

### Phase 2.5: Spatial Analytics & Imbalance Mitigation
* **Spatial Autocorrelation:** Calculate Moran's I on geographic coordinates to quantify the degree of spatial clustering in the ground truth points.
* **Class Imbalance (SMOTE):** Synthesize minority classes to stabilize model training.

### Phase 3: Supervised Learning (The Showdown)
* Train the models defined in Axis 4 across the varying datasets and masking strategies.
* **Hyperparameter Tuning:** Strictly utilize Bayesian Optimization (e.g., Optuna).

### Phase 4: Analysis of Results
* Generate comprehensive classification reports, confusion matrices, and feature importance graphs.
* Compare Strategy A vs. Strategy B using metrics derived exclusively from spatially isolated test folds.

### Phase 5: Spatial Inference & Cartography
* Deploy the mathematically superior, fully-optimized model from Phase 4 to classify the entire Arunachal Pradesh landscape for all 40 years.
* Use `rasterio` block-by-block processing to predict LULC classes on the full-state `.geotiff` rasters without triggering OOM (Out of Memory) crashes.

## 4. Critical Data Engineering Directives for the AI Agent
1.  **Strict Spatial Cross-Validation:** Standard `train_test_split` or generic `KFold` is strictly forbidden due to Tobler's First Law of Geography. You MUST use `GroupKFold` coupled with geographic clustering (Spatial Blocking) to evaluate models on geographically unseen data.
2.  **The SMOTE Leakage Rule:** SMOTE must NEVER be applied globally to the dataset before splitting. It must be applied dynamically *only to the `X_train` data* inside the specific cross-validation loop.
3.  **Temporal Lock:** The feature `Julian_Day_Selected` may be retained as metadata but MUST be dropped from the `X` feature matrix prior to model training to prevent the model from memorizing the calendar.
4.  **No Extraneous Bands:** Limit features strictly to the optical bands (Blue, Green, Red, NIR, SWIR1, SWIR2), Topography (Elevation, Slope, Aspect, Hillshade, Illumination_IC), and calculated indices. Do not feed QA masks or Thermal bands into the models unless explicitly instructed.