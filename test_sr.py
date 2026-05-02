import ee
import geemap
import numpy as np
import scipy.ndimage
from config.config import CUSTOM_FARM_POLYGON, GCP_PROJECT_ID

def test():
    ee.Initialize(project=GCP_PROJECT_ID)
    roi = ee.Geometry.Polygon(CUSTOM_FARM_POLYGON)
    
    collection = ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED") \
        .filterBounds(roi) \
        .filterDate('2023-01-01', '2023-12-31') \
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 10))
    
    img = collection.median().clip(roi)
    
    try:
        # Download as numpy
        arr = geemap.ee_to_numpy(img, region=roi, bands=['B4', 'B8'], scale=10)
        print("Array shape:", arr.shape)
        
        # Upscale
        b4 = scipy.ndimage.zoom(arr[:,:,0], 4, order=3)
        b8 = scipy.ndimage.zoom(arr[:,:,1], 4, order=3)
        print("Upscaled shape:", b4.shape)
        
        # NDVI
        ndvi = (b8 - b4) / (b8 + b4 + 1e-10)
        print("NDVI min/max:", np.min(ndvi), np.max(ndvi))
        print("SUCCESS")
    except Exception as e:
        print("ERROR:", e)

if __name__ == "__main__":
    test()
