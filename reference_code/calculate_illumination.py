import ee
import math

def calculate_illumination(image, dem):
    # 1. Get Sun Position from Image Metadata
    sun_azimuth = ee.Number(image.get('SUN_AZIMUTH'))
    sun_elevation = ee.Number(image.get('SUN_ELEVATION'))
    
    # 2. Calculate Zenith
    sun_zenith = ee.Number(90).subtract(sun_elevation)
    
    # 3. Get Terrain variables from NASADEM
    slope = ee.Terrain.slope(dem)
    aspect = ee.Terrain.aspect(dem)
    
    # 4. Convert everything to Radians for GEE Trigonometry
    zenith_rad = sun_zenith.multiply(math.pi / 180)
    azimuth_rad = sun_azimuth.multiply(math.pi / 180)
    slope_rad = slope.multiply(math.pi / 180)
    aspect_rad = aspect.multiply(math.pi / 180)
    
    # 5. The Formula: cos(Z)*cos(S) + sin(Z)*sin(S)*cos(Az - Asp)
    term1 = zenith_rad.cos().multiply(slope_rad.cos())
    term2 = zenith_rad.sin().multiply(slope_rad.sin()).multiply(
        (azimuth_rad.subtract(aspect_rad)).cos()
    )
    
    # Add them together, name the band, and clip negative shadows to 0
    illumination = term1.add(term2).max(0.0).rename('Illumination_IC')
    
    return image.addBands(illumination)