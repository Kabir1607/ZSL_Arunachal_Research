"""
GEE Point-Based Landsat Band Extraction
========================================
Extracts pixel values at ground truth points from December Landsat composites.

Outputs (to Google Drive):
  16 CSVs: 4 cloud methods x 2 date modes x 2 datasets
  1 GeoTIFF: NASADEM (elevation, slope, aspect)

Bands: Blue, Green, Red, NIR, SWIR1, SWIR2, Illumination_IC

Cloud Methods:
  M1: Strict (cloud_conf < 2)  + qualityMosaic
  M2: Loose  (cloud_conf <= 2) + qualityMosaic
  M3: Strict (cloud_conf < 2)  + median
  M4: Hillshade rescue         + medoid

Date Modes:
  date_accurate:     Dec composite from the point's collection year
  not_date_accurate: Dec 2025 composite for ALL points

Usage: python3 src/01_extraction/gee_batch_export.py
"""
import ee
import pandas as pd
import math
import time

# ===================== INITIALIZATION =====================
try:
    ee.Initialize(project='gis-hub-464402')
    print("✅ Earth Engine initialized.")
except Exception as e:
    print("❌ Run: earthengine authenticate")
    raise e

# ===================== CONFIGURATION =====================
STANDARD_BANDS = ['Blue', 'Green', 'Red', 'NIR', 'SWIR1', 'SWIR2']
ALL_BANDS = STANDARD_BANDS + ['Illumination_IC']

# FIX: The exact bands required to survive harmonization for merging and masking.
# QA_PIXEL is retained here so the masking functions can read the cloud data.
COMMON_BANDS = STANDARD_BANDS + ['QA_PIXEL'] 

DEM = ee.Image('NASA/NASADEM_HGT/001').select('elevation')
DRIVE_ROOT = 'NFC_Research_Extractions'
REFERENCE_YEAR = 2025
MAX_YEAR = 2025  # Clamp 2026 → 2025

# Human-readable method names for file naming
METHOD_NAMES = {
    'M1': 'Strict_QualityMosaic',
    'M2': 'Loose_QualityMosaic',
    'M3': 'Strict_Median',
    'M4': 'HillshadeRescue_Medoid',
}

# Human-readable dataset names
DATASET_DISPLAY = {
    'onground': 'Dataset_1_OnGround',
    'hybrid':   'Dataset_3_Hybrid',
}

india_states = ee.FeatureCollection("FAO/GAUL/2015/level1")
STUDY_AREA = (india_states
    .filter(ee.Filter.eq('ADM1_NAME', 'Arunachal Pradesh'))
    .geometry().buffer(50000))

DATASETS = {
    'onground': {
        'path': 'data/0_raw_ground_truth/dataset_1_onground/raw_on_ground.csv',
        'sno_col': 'SNo',
    },
    'hybrid': {
        'path': 'data/0_raw_ground_truth/dataset_3_hybrid/raw_dataset_hybrid',
        'sno_col': 'S.no',
    },
}

METHODS = ['M1', 'M2', 'M3', 'M4']
METADATA_PROPS = ['sno', 'lat', 'lon', 'class_label', 'date_collected', 'location']

# ===================== LANDSAT BAND HARMONIZATION =====================
def prep_landsat_457(image):
    optical = (image.select(['SR_B1', 'SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B7'])
               .multiply(0.0000275).add(-0.2))
    image = image.addBands(optical.rename(STANDARD_BANDS), overwrite=True)
    # FIX: Strip sensor-specific bands before merge
    return image.select(COMMON_BANDS)

def prep_landsat_89(image):
    optical = (image.select(['SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B6', 'SR_B7'])
               .multiply(0.0000275).add(-0.2))
    image = image.addBands(optical.rename(STANDARD_BANDS), overwrite=True)
    # FIX: Strip sensor-specific bands before merge
    return image.select(COMMON_BANDS)

# ===================== ILLUMINATION =====================
def add_illumination(image):
    sun_az = ee.Number(image.get('SUN_AZIMUTH'))
    sun_el = ee.Number(image.get('SUN_ELEVATION'))
    sun_zen = ee.Number(90).subtract(sun_el)
    slope = ee.Terrain.slope(DEM)
    aspect = ee.Terrain.aspect(DEM)
    # FIX: Convert sun angles to constant images so all math stays in image-space
    zr = ee.Image.constant(sun_zen.multiply(math.pi / 180))
    ar = ee.Image.constant(sun_az.multiply(math.pi / 180))
    sr = slope.multiply(math.pi / 180)
    aspr = aspect.multiply(math.pi / 180)
    t1 = zr.cos().multiply(sr.cos())
    t2 = zr.sin().multiply(sr.sin()).multiply(ar.subtract(aspr).cos())
    illum = t1.add(t2).max(0.0).rename('Illumination_IC')
    return image.addBands(illum)

# ===================== CLOUD MASKING =====================
def add_cloud_metadata(image):
    qa = image.select('QA_PIXEL')
    cc = qa.rightShift(8).bitwiseAnd(3).rename('Cloud_Conf')
    inv = cc.multiply(-1).rename('Inv_Cloud_Conf')
    return image.addBands([cc, inv])

def mask_strict(image):
    return image.updateMask(image.select('Cloud_Conf').lt(2))

def mask_loose(image):
    return image.updateMask(image.select('Cloud_Conf').lte(2))

def apply_m4_mask(image):
    az = ee.Number(image.get('SUN_AZIMUTH'))
    zen = ee.Number(90).subtract(ee.Number(image.get('SUN_ELEVATION')))
    hs = ee.Terrain.hillshade(DEM, az, zen).rename('Hillshade')
    qa = image.select('QA_PIXEL')
    cc = qa.rightShift(8).bitwiseAnd(3)
    sc = qa.rightShift(10).bitwiseAnd(3)
    is_cloud = cc.gte(2)
    is_shadow = sc.gte(2)
    is_dark_mtn = hs.lt(60)
    false_pos = is_shadow.And(is_dark_mtn)
    strict = is_cloud.Not().And(is_shadow.Not())
    return image.updateMask(strict.Or(false_pos))

# ===================== COLLECTION BUILDER =====================
def get_december_collection(year):
    year = min(int(year), MAX_YEAR)
    s, e = f'{year}-12-01', f'{year}-12-31'
    cols = []
    if year <= 2012:
        cols.append(ee.ImageCollection("LANDSAT/LT05/C02/T1_L2")
                    .filterBounds(STUDY_AREA).filterDate(s, e).map(prep_landsat_457))
    if 1999 <= year <= 2022:
        cols.append(ee.ImageCollection("LANDSAT/LE07/C02/T1_L2")
                    .filterBounds(STUDY_AREA).filterDate(s, e).map(prep_landsat_457))
    if year >= 2013:
        cols.append(ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
                    .filterBounds(STUDY_AREA).filterDate(s, e).map(prep_landsat_89))
    if year >= 2021:
        cols.append(ee.ImageCollection("LANDSAT/LC09/C02/T1_L2")
                    .filterBounds(STUDY_AREA).filterDate(s, e).map(prep_landsat_89))
    merged = cols[0]
    for c in cols[1:]:
        merged = merged.merge(c)
    return merged

# ===================== COMPOSITE FACTORY =====================
def build_composite(year, method):
    raw = get_december_collection(year)
    if method == 'M1':
        col = raw.map(add_cloud_metadata).map(mask_strict).map(add_illumination)
        return col.qualityMosaic('Inv_Cloud_Conf').select(ALL_BANDS)
    elif method == 'M2':
        col = raw.map(add_cloud_metadata).map(mask_loose).map(add_illumination)
        return col.qualityMosaic('Inv_Cloud_Conf').select(ALL_BANDS)
    elif method == 'M3':
        col = raw.map(add_cloud_metadata).map(mask_strict).map(add_illumination)
        return col.select(ALL_BANDS).median()
    elif method == 'M4':
        col = raw.map(apply_m4_mask).map(add_illumination)
        med = col.select(STANDARD_BANDS).median()
        def add_dist(img):
            d = (img.select(STANDARD_BANDS)
                 .spectralDistance(med).multiply(-1).rename('medoid_distance'))
            return img.addBands(d)
        return col.map(add_dist).qualityMosaic('medoid_distance').select(ALL_BANDS)

# ===================== POINT LOADING =====================
def load_as_fc(config):
    df = pd.read_csv(config['path'])
    sno_col = config['sno_col']
    # Clamp 2026 → 2025
    df['date collected'] = df['date collected'].clip(upper=MAX_YEAR)
    features = []
    for _, row in df.iterrows():
        props = {
            'sno':            int(row[sno_col]) if pd.notna(row[sno_col]) else 0,
            'lat':            float(row['lat']),
            'lon':            float(row['lon']),
            'class_label':    str(row['class']),
            'date_collected': int(row['date collected']),
            'location':       str(row.get('location', '')) if pd.notna(row.get('location')) else '',
        }
        geom = ee.Geometry.Point([props['lon'], props['lat']])
        features.append(ee.Feature(geom, props))
    return ee.FeatureCollection(features), df

# ===================== EXTRACTION =====================
def extract_not_date_accurate(fc, method, ds_name):
    composite = build_composite(REFERENCE_YEAR, method)
    sampled = composite.sampleRegions(
        collection=fc, properties=METADATA_PROPS, scale=30, geometries=True)
    ds_display = DATASET_DISPLAY[ds_name]
    method_display = METHOD_NAMES[method]
    folder = f'{DRIVE_ROOT}/{ds_display}/not_date_accurate'
    file_name = f'{ds_display}_Dec{REFERENCE_YEAR}_{method_display}'
    task = ee.batch.Export.table.toDrive(
        collection=sampled, description=file_name,
        folder=folder, fileNamePrefix=file_name, fileFormat='CSV')
    task.start()
    print(f"    ✅ {file_name}  →  {folder}/")
    return task

def extract_date_accurate(fc, df, method, ds_name):
    years = sorted(df['date collected'].unique())
    year_results = []
    for year in years:
        y = int(year)
        yfc = fc.filter(ee.Filter.eq('date_collected', y))
        comp = build_composite(y, method)
        sampled = comp.sampleRegions(
            collection=yfc, properties=METADATA_PROPS, scale=30, geometries=True)
        year_results.append(sampled)
    merged = year_results[0]
    for r in year_results[1:]:
        merged = merged.merge(r)
    ds_display = DATASET_DISPLAY[ds_name]
    method_display = METHOD_NAMES[method]
    folder = f'{DRIVE_ROOT}/{ds_display}/date_accurate'
    file_name = f'{ds_display}_DateMatched_{method_display}'
    task = ee.batch.Export.table.toDrive(
        collection=merged, description=file_name,
        folder=folder, fileNamePrefix=file_name, fileFormat='CSV')
    task.start()
    print(f"    ✅ {file_name}  →  {folder}/")
    return task

# ===================== NASADEM EXPORT =====================
def export_nasadem():
    elev = ee.Image('NASA/NASADEM_HGT/001').select('elevation').toFloat()  # Int16 → Float32
    slope = ee.Terrain.slope(elev).rename('slope')
    aspect = ee.Terrain.aspect(elev).rename('aspect')
    terrain = elev.addBands([slope, aspect])
    folder = f'{DRIVE_ROOT}/NASADEM'
    file_name = 'NASADEM_ArunachalPradesh_30m'
    task = ee.batch.Export.image.toDrive(
        image=terrain.clip(STUDY_AREA),
        description=file_name,
        folder=folder, fileNamePrefix=file_name,
        region=STUDY_AREA, scale=30, crs='EPSG:4326', maxPixels=1e13)
    task.start()
    print(f"    ✅ {file_name}.tif  →  {folder}/")
    return task

# ===================== MAIN =====================
if __name__ == '__main__':
    all_tasks = []

    print("\n📦 Exporting NASADEM GeoTIFF …")
    all_tasks.append(export_nasadem())
    time.sleep(1)

    for ds_name, config in DATASETS.items():
        print(f"\n📂 Loading: {ds_name}")
        fc, df = load_as_fc(config)
        yrs = sorted(df['date collected'].unique())
        print(f"   {len(df)} points | years: {yrs}")

        for method in METHODS:
            print(f"\n  🔧 {method}")
            all_tasks.append(extract_not_date_accurate(fc, method, ds_name))
            time.sleep(1)
            all_tasks.append(extract_date_accurate(fc, df, method, ds_name))
            time.sleep(1)

    print(f"\n{'='*60}")
    print(f"  🚀 {len(all_tasks)} tasks submitted to GEE")
    print(f"  📁 Drive root: '{DRIVE_ROOT}/'")
    print(f"  🔗 https://code.earthengine.google.com/tasks")
    print(f"{'='*60}")