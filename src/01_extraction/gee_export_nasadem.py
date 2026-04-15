"""
Export NASADEM (elevation, slope, aspect) as a single Float32 GeoTIFF.
Fixes: "inconsistent types: Int16 and Float32" by casting elevation to Float32.
"""
import ee

ee.Initialize(project='gis-hub-464402')
print("✅ Earth Engine initialized.")

india_states = ee.FeatureCollection("FAO/GAUL/2015/level1")
study_area = (india_states
    .filter(ee.Filter.eq('ADM1_NAME', 'Arunachal Pradesh'))
    .geometry().buffer(50000))

elev = ee.Image('NASA/NASADEM_HGT/001').select('elevation').toFloat()  # Int16 → Float32
slope = ee.Terrain.slope(elev).rename('slope')       # already Float32
aspect = ee.Terrain.aspect(elev).rename('aspect')     # already Float32
terrain = elev.addBands([slope, aspect])

folder = 'NFC_Research_Extractions/NASADEM'
file_name = 'NASADEM_ArunachalPradesh_30m'

task = ee.batch.Export.image.toDrive(
    image=terrain.clip(study_area),
    description=file_name,
    folder=folder,
    fileNamePrefix=file_name,
    region=study_area,
    scale=30,
    crs='EPSG:4326',
    maxPixels=1e13,
)
task.start()
print(f"✅ Queued: {file_name}.tif  →  {folder}/")
print("🔗 https://code.earthengine.google.com/tasks")
