import ee
import time

try:
    ee.Initialize(project='gis-hub-464402')
    print("Earth Engine Initialized Successfully.")
except Exception as e:
    print("Authentication required. Run 'earthengine authenticate'.")
    raise e

# --- PRODUCTION CONFIGURATION ---
START_YEAR = 1989
END_YEAR = 2025
PARENT_FOLDER = 'Arunachal_Geotiff_Files'
STANDARD_BANDS = ['Blue', 'Green', 'Red', 'NIR', 'SWIR1', 'SWIR2']

DEM = ee.Image('NASA/NASADEM_HGT/001').select('elevation')
india_states = ee.FeatureCollection("FAO/GAUL/2015/level1")
study_area_buffered = india_states.filter(ee.Filter.eq('ADM1_NAME', 'Arunachal Pradesh')).geometry().buffer(50000)

# --- FUNCTIONS ---
def prep_landsat_457(image):
    optical = image.select(['SR_B1', 'SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B7']).multiply(0.0000275).add(-0.2)
    return image.addBands(optical.rename(STANDARD_BANDS), overwrite=True)

def prep_landsat_89(image):
    optical = image.select(['SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B6', 'SR_B7']).multiply(0.0000275).add(-0.2)
    return image.addBands(optical.rename(STANDARD_BANDS), overwrite=True)

def add_cloud_metadata(image):
    qa = image.select('QA_PIXEL')
    cloud_conf = qa.rightShift(8).bitwiseAnd(3).rename('Cloud_Conf')
    inv_cloud = cloud_conf.multiply(-1).rename('Inv_Cloud_Conf')
    return image.addBands([cloud_conf, inv_cloud])

def apply_method_4_mask(image):
    azimuth = ee.Number(image.get('SUN_AZIMUTH'))
    zenith = ee.Number(90).subtract(ee.Number(image.get('SUN_ELEVATION')))
    hillshade = ee.Terrain.hillshade(DEM, azimuth, zenith).rename('Hillshade')
    qa = image.select('QA_PIXEL')
    cloud_conf = qa.rightShift(8).bitwiseAnd(3)
    shadow_conf = qa.rightShift(10).bitwiseAnd(3)
    is_cloud = cloud_conf.gte(2)
    is_shadow = shadow_conf.gte(2)
    is_dark_mountain = hillshade.lt(60)
    false_positive_shadow = is_shadow.And(is_dark_mountain)
    strict_mask = is_cloud.Not().And(is_shadow.Not())
    final_mask = strict_mask.Or(false_positive_shadow)
    return image.updateMask(final_mask)

# =============================================================
# QUEUE PASS 1: Method 1 (Strict Priority)
# =============================================================
print("\n--- QUEUE PASS 1: Submitting ONLY Method 1 (1989-2025) ---")
for year in range(START_YEAR, END_YEAR + 1):
    start_date = f'{year}-12-01'
    end_date = f'{year}-12-31'
    
    l5 = ee.ImageCollection("LANDSAT/LT05/C02/T1_L2").filterBounds(study_area_buffered).filterDate(start_date, end_date).map(prep_landsat_457)
    l7 = ee.ImageCollection("LANDSAT/LE07/C02/T1_L2").filterBounds(study_area_buffered).filterDate(start_date, end_date).map(prep_landsat_457)
    l8 = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2").filterBounds(study_area_buffered).filterDate(start_date, end_date).map(prep_landsat_89)
    l9 = ee.ImageCollection("LANDSAT/LC09/C02/T1_L2").filterBounds(study_area_buffered).filterDate(start_date, end_date).map(prep_landsat_89)
    raw_collection = l5.merge(l7).merge(l8).merge(l9)
    
    if raw_collection.size().getInfo() == 0:
        continue

    base_col = raw_collection.map(add_cloud_metadata)
    m1_col = base_col.map(lambda i: i.updateMask(i.select('Cloud_Conf').lt(2)))
    m1_comp = m1_col.qualityMosaic('Inv_Cloud_Conf').select(STANDARD_BANDS).clip(study_area_buffered)

    # Export M1
    desc = f'{year}_M_1'
    file_name = f"{desc}.geotiff"
    task = ee.batch.Export.image.toDrive(
        image=m1_comp, description=desc, folder=f'{PARENT_FOLDER}/Method_1',
        fileNamePrefix=file_name, region=study_area_buffered, scale=30, crs='EPSG:4326', maxPixels=1e13
    )
    task.start()
    print(f"Queued M1 for {year}")
    time.sleep(1)

# =============================================================
# QUEUE PASS 2: Methods 2, 3, and 4
# =============================================================
print("\n--- QUEUE PASS 2: Submitting Methods 2, 3, and 4 (1989-2025) ---")
for year in range(START_YEAR, END_YEAR + 1):
    start_date = f'{year}-12-01'
    end_date = f'{year}-12-31'
    
    l5 = ee.ImageCollection("LANDSAT/LT05/C02/T1_L2").filterBounds(study_area_buffered).filterDate(start_date, end_date).map(prep_landsat_457)
    l7 = ee.ImageCollection("LANDSAT/LE07/C02/T1_L2").filterBounds(study_area_buffered).filterDate(start_date, end_date).map(prep_landsat_457)
    l8 = ee.ImageCollection("LANDSAT/LC08/C02/T1_L2").filterBounds(study_area_buffered).filterDate(start_date, end_date).map(prep_landsat_89)
    l9 = ee.ImageCollection("LANDSAT/LC09/C02/T1_L2").filterBounds(study_area_buffered).filterDate(start_date, end_date).map(prep_landsat_89)
    raw_collection = l5.merge(l7).merge(l8).merge(l9)
    
    if raw_collection.size().getInfo() == 0:
        continue

    # Method 2 & 3 Setup
    base_col = raw_collection.map(add_cloud_metadata)
    m1_col = base_col.map(lambda i: i.updateMask(i.select('Cloud_Conf').lt(2)))
    m2_col = base_col.map(lambda i: i.updateMask(i.select('Cloud_Conf').lte(2)))
    
    m2_comp = m2_col.qualityMosaic('Inv_Cloud_Conf').select(STANDARD_BANDS).clip(study_area_buffered)
    m3_comp = m1_col.select(STANDARD_BANDS).median().clip(study_area_buffered)

    # Method 4 Setup
    m4_col = raw_collection.map(apply_method_4_mask)
    median_image = m4_col.select(STANDARD_BANDS).median()
    def calc_distance(img):
        dist = img.select(STANDARD_BANDS).spectralDistance(median_image).multiply(-1).rename('medoid_distance')
        return img.addBands(dist)
    m4_comp = m4_col.map(calc_distance).qualityMosaic('medoid_distance').select(STANDARD_BANDS).clip(study_area_buffered)

    tasks = [
        (m2_comp, f'{year}_M_2', 'Method_2'),
        (m3_comp, f'{year}_M_3', 'Method_3'),
        (m4_comp, f'{year}_M_4', 'Method_4')
    ]
    
    for comp, desc, folder_name in tasks:
        file_name = f"{desc}.geotiff"
        task = ee.batch.Export.image.toDrive(
            image=comp, description=desc, folder=f'{PARENT_FOLDER}/{folder_name}',
            fileNamePrefix=file_name, region=study_area_buffered, scale=30, crs='EPSG:4326', maxPixels=1e13
        )
        task.start()
        
    print(f"Queued M2, M3, M4 for {year}")
    time.sleep(1)

print("\nAll tasks submitted to GEE! Priority M1 is running first.")