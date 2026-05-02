"""
Earth Engine Data Pipeline Module
Handles authentication, ROI definition, Sentinel-2 data retrieval, and preprocessing
"""

import ee
import sys
sys.path.insert(0, '../config')
from config import *


class EarthEngineManager:
    """Manager class for Google Earth Engine operations"""
    
    def __init__(self, gcp_project_id=GCP_PROJECT_ID):
        """Initialize Earth Engine connection"""
        self.project_id = gcp_project_id
        self.initialize()
    
    def initialize(self):
        """Initialize Earth Engine authentication with support for Service Account keys"""
        import os
        import json
        
        try:
            # 1. Try Service Account Key from env var (for Cloud/Production)
            sa_key = os.environ.get('GCP_SERVICE_ACCOUNT_KEY')
            if sa_key:
                print("  Attempting Service Account authentication...")
                try:
                    # Handle both JSON string and file path
                    if sa_key.strip().startswith('{'):
                        key_dict = json.loads(sa_key)
                        credentials = ee.ServiceAccountCredentials(key_dict.get('client_email'), sa_key)
                        ee.Initialize(credentials, project=self.project_id)
                    else:
                        ee.Initialize(project=self.project_id) # Fallback to ADC
                    print(f"✓ Earth Engine initialized with Service Account on project: {self.project_id}")
                    return
                except Exception as sa_err:
                    print(f"  ⚠ Service Account auth failed: {sa_err}. Trying Default credentials...")

            # 2. Try Default Application Credentials (local dev)
            ee.Initialize(project=self.project_id)
            print(f"✓ Earth Engine initialized with project: {self.project_id}")
        except Exception as e:
            print(f"✗ Earth Engine initialization failed: {e}")
            print("  Attempting interactive authentication (Local Dev Only)...")
            try:
                ee.Authenticate()
                ee.Initialize(project=self.project_id)
                print("✓ Authentication successful")
            except Exception as auth_err:
                print(f"✗ Authentication failed: {auth_err}")
    
    def get_district_roi(self, district_name, state_name=None):
        """
        Retrieve Region of Interest for a specific district using GAUL 2015 dataset
        
        Args:
            district_name (str): Name of the district
            state_name (str): Optional state name for disambiguation
            
        Returns:
            ee.Geometry: The district boundary geometry
        """
        try:
            admin_boundaries = ee.FeatureCollection("FAO/GAUL/2015/level2")
            
            filter_criteria = ee.Filter.eq('ADM2_NAME', district_name)
            district_feature = admin_boundaries.filter(filter_criteria)
            
            roi = district_feature.geometry()
            print(f"✓ Retrieved ROI for {district_name}")
            return roi
        except Exception as e:
            print(f"✗ Error retrieving ROI: {e}")
            return None
            
    def get_polygon_roi(self, coords):
        """
        Create ee.Geometry.Polygon from coordinates list.
        
        Args:
            coords (list): List of [lon, lat] coordinates
            
        Returns:
            ee.Geometry: Polygon geometry
        """
        try:
            roi = ee.Geometry.Polygon(coords)
            print(f"✓ Created custom polygon ROI")
            return roi
        except Exception as e:
            print(f"✗ Error creating polygon ROI: {e}")
            return None
            
    def get_region_statistics(self, image, roi, scale=S2_SCALE):
        """
        Calculate mean statistics for the region of interest
        """
        try:
            stats = image.reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=roi,
                scale=scale,
                maxPixels=1e9
            ).getInfo()
            print("✓ Computed region statistics")
            return stats
        except Exception as e:
            print(f"✗ Error computing statistics: {e}")
            return None

    
    def get_sentinel2_collection(self, roi, start_date, end_date, max_cloud_cover=MAX_CLOUD_COVER):
        """
        Retrieve harmonized Sentinel-2 L2A Surface Reflectance data
        
        Args:
            roi (ee.Geometry): Region of interest
            start_date (str): Start date in format 'YYYY-MM-DD'
            end_date (str): End date in format 'YYYY-MM-DD'
            max_cloud_cover (int): Maximum cloud cover percentage
            
        Returns:
            ee.ImageCollection: Filtered Sentinel-2 collection
        """
        try:
            collection = (ee.ImageCollection(S2_COLLECTION)
                         .filterBounds(roi)
                         .filterDate(start_date, end_date)
                         .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', max_cloud_cover)))
            
            print(f"✓ Retrieved {collection.size().getInfo()} Sentinel-2 images")
            return collection
        except Exception as e:
            print(f"✗ Error retrieving Sentinel-2 collection: {e}")
            return None
    
    def mask_clouds(self, image):
        """
        Apply cloud masking using QA60 band
        
        Args:
            image (ee.Image): Input Sentinel-2 image
            
        Returns:
            ee.Image: Cloud-masked image
        """
        qa = image.select('QA60')
        
        # Bits 10 and 11 are clouds and cirrus respectively
        cloudBitMask = ee.Number(2).pow(10).int()
        cirrusBitMask = ee.Number(2).pow(11).int()
        
        # Clear pixels when both cloud and cirrus bits are 0
        mask = qa.bitwiseAnd(cloudBitMask).eq(0).And(qa.bitwiseAnd(cirrusBitMask).eq(0))
        
        # Divide ONLY raw bands by 10000
        raw_bands = ['B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'B8', 'B8A', 'B9', 'B11', 'B12']
        # We also keep QA60 for reference if needed
        image_raw = image.select(raw_bands).divide(10000)
        return image.addBands(image_raw, overwrite=True).updateMask(mask)
    
    def add_vegetation_indices(self, image):
        """
        Calculate vegetation indices (NDVI, NDRE, NDWI, EVI, CIRE, SAVI) and add as bands
        
        Args:
            image (ee.Image): Input image with spectral bands
            
        Returns:
            ee.Image: Image with added vegetation index bands
        """
        # Standard Indices
        ndvi = image.normalizedDifference(['B8', 'B4']).rename('NDVI')
        ndre = image.normalizedDifference(['B8A', 'B5']).rename('NDRE')
        ndwi = image.normalizedDifference(['B3', 'B8']).rename('NDWI')
        ndmi = image.normalizedDifference(['B8A', 'B11']).rename('NDMI')
        
        # Chlorophyll Index Red Edge (CIRE) - Highly sensitive to early stress/disease
        # Formula: (B7 / B5) - 1
        cire = image.expression('(B7 / B5) - 1', {
            'B7': image.select('B7'),
            'B5': image.select('B5')
        }).rename('CIRE')
        
        # Soil Adjusted Vegetation Index (SAVI)
        # Better for early growth or sparse crops
        savi = image.expression(
            '((NIR - RED) / (NIR + RED + 0.5)) * 1.5', {
                'NIR': image.select('B8'),
                'RED': image.select('B4')
            }
        ).rename('SAVI')
        
        # Enhanced Vegetation Index (EVI)
        # Corrects for atmospheric and soil background — better in dense canopies
        # where NDVI saturates. Formula: 2.5 * (NIR - RED) / (NIR + 6*RED - 7.5*BLUE + 1)
        evi = image.expression(
            '2.5 * ((NIR - RED) / (NIR + 6 * RED - 7.5 * BLUE + 1))', {
                'NIR': image.select('B8'),
                'RED': image.select('B4'),
                'BLUE': image.select('B2')
            }
        ).rename('EVI')
        
        return image.addBands([ndvi, ndre, ndwi, ndmi, cire, savi, evi])
    
    def process_collection(self, collection):
        """
        Apply cloud masking and vegetation index calculation to collection
        
        Args:
            collection (ee.ImageCollection): Input collection
            
        Returns:
            ee.ImageCollection: Processed collection
        """
        processed = collection.map(self.mask_clouds).map(self.add_vegetation_indices)
        print(f"✓ Processed collection with cloud masking and indices")
        return processed
    
    def create_composite(self, collection, composite_type='median'):
        """
        Create a composite image from collection
        
        Args:
            collection (ee.ImageCollection): Input collection
            composite_type (str): 'median' or 'max'
            
        Returns:
            ee.Image: Composite image
        """
        if composite_type == 'median':
            composite = collection.median()
        elif composite_type == 'max':
            composite = collection.max()
        else:
            composite = collection.median()
        
        print(f"✓ Created {composite_type} composite image")
        return composite
    
    def get_map_id(self, image, vis_params=None, use_percentile=True, geometry=None):
        """
        Get map tile URL with optional percentile-based contrast stretching
        """
        if vis_params is None:
            vis_params = VIS_PARAMS.copy()
        
        try:
            if use_percentile:
                # Industry standard: 2% - 98% contrast stretching to make colors 'pop'
                # This prevents the 'yellow mush' look
                region = geometry if geometry else image.geometry().bounds()
                stats = image.reduceRegion(
                    reducer=ee.Reducer.percentile([2, 98]),
                    geometry=region,
                    scale=100,
                    maxPixels=1e8
                ).getInfo()
                
                # Update vis_params with dynamic range
                band_names = image.bandNames().getInfo()
                if band_names:
                    band_name = band_names[0]
                    vis_params['min'] = stats.get(f"{band_name}_p2", 0.1)
                    vis_params['max'] = stats.get(f"{band_name}_p98", 0.8)

            map_id_dict = image.getMapId(vis_params)
            return map_id_dict
        except Exception as e:
            print(f"✗ Error generating map ID: {e}")
            return None

    def get_multi_temporal_stack(self, roi, end_date, count=5):
        """
        Retrieves the last 'count' clear images for Multi-Temporal Super-Resolution.
        """
        try:
            # Use ee.Date for server-side date math
            end = ee.Date(end_date)
            start = end.advance(-6, 'month')
            
            collection = (ee.ImageCollection(S2_COLLECTION)
                         .filterBounds(roi)
                         .filterDate(start, end)
                         .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', MAX_CLOUD_COVER)))
            
            # Sort by date and take the most recent clear images
            recent_clear = collection.sort('system:time_start', False).limit(count)
            processed = self.process_collection(recent_clear)
            
            if recent_clear.size().getInfo() == 0:
                print("⚠ No multi-temporal images found, falling back to composite.")
                return None
                
            return processed
        except Exception as e:
            print(f"✗ Error retrieving multi-temporal stack: {e}")
            return None
    
    def extract_features_from_points(self, image, points_fc, scale=S2_SCALE):
        """
        Extract pixel values at specific points (for training data)
        
        Args:
            image (ee.Image): Image to sample from
            points_fc (ee.FeatureCollection): Feature collection with points
            scale (int): Scale in meters
            
        Returns:
            ee.FeatureCollection: Features with extracted values
        """
        try:
            sampled = image.sampleRegions(
                collection=points_fc,
                scale=scale,
                geometries=True
            )
            print(f"✓ Extracted features from points")
            return sampled
        except Exception as e:
            print(f"✗ Error extracting features: {e}")
            return None
    
    def export_image_to_asset(self, image, asset_id, scale=S2_SCALE):
        """
        Export processed image to Earth Engine asset
        
        Args:
            image (ee.Image): Image to export
            asset_id (str): Asset ID for storage
            scale (int): Export scale in meters
        """
        task = ee.batch.Export.image.toAsset(
            image=image,
            description='Export stress map',
            assetId=asset_id,
            scale=scale,
            maxPixels=1e13
        )
        task.start()
        print(f"✓ Export task started: {asset_id}")
    
    def export_image_to_gcs(self, image, bucket_name, file_name, scale=S2_SCALE):
        """
        Export image to Google Cloud Storage
        
        Args:
            image (ee.Image): Image to export
            bucket_name (str): GCS bucket name
            file_name (str): File name in bucket
            scale (int): Export scale in meters
        """
        task = ee.batch.Export.image.toCloudStorage(
            image=image,
            description='Export to GCS',
            bucket=bucket_name,
            fileNamePrefix=file_name,
            scale=scale,
            maxPixels=1e13,
            fileFormat='GeoTIFF'
        )
        task.start()
        print(f"✓ GCS export task started")


def generate_stress_map(roi, name, start_date, end_date):
    """
    Main function to generate stress map for a region of interest
    
    Args:
        roi (ee.Geometry): Region of Interest
        name (str): Name/identifier for the ROI
        start_date (str): Start date 'YYYY-MM-DD'
        end_date (str): End date 'YYYY-MM-DD'
        
    Returns:
        dict: Contains processed image, metadata and statistics
    """
    em = EarthEngineManager()
    
    # Get Sentinel-2 data
    collection = em.get_sentinel2_collection(roi, start_date, end_date)
    if collection is None or collection.size().getInfo() == 0:
        print("No images found for the specified parameters")
        return None
    
    # Process collection
    processed = em.process_collection(collection)
    
    # Create composite
    composite = em.create_composite(processed, 'median')
    
    # Select indices and raw bands for downstream tasks (SR, Anomaly detection)
    stress_map = composite.select(['NDVI', 'NDRE', 'NDWI', 'NDMI', 'CIRE', 'SAVI', 'EVI', 'B2', 'B3', 'B4', 'B5', 'B7', 'B8', 'B8A', 'B11'])
    
    # Compute real statistics over the polygon
    stats = em.get_region_statistics(stress_map, roi)
    
    return {
        'image': stress_map,
        'roi': roi,
        'manager': em,
        'stats': stats,
        'metadata': {
            'name': name,
            'start_date': start_date,
            'end_date': end_date
        }
    }


if __name__ == "__main__":
    # Example usage
    em = EarthEngineManager()
    roi = em.get_district_roi("Raipur")
    result = generate_stress_map(roi, "Raipur", "2023-10-01", "2023-10-31")
    if result:
        print("\n✓ Stress map generated successfully")
