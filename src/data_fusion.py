"""
Multi-Sensor Data Fusion Engine
Fuses satellite data from Sentinel-2, Sentinel-1 SAR, Landsat 8/9,
MODIS, ERA5 weather, and CHIRPS rainfall into a unified multi-band
composite image for comprehensive crop analysis.

Workflow:
  1. Temporal alignment — All sources composited to common window
  2. Spatial resampling — Everything to 10m (Sentinel-2 native)
  3. Band stacking — Creates single ee.Image with 25+ bands
  4. Quality masking — Cloud-free optical + all-weather SAR fallback
"""

import ee
import sys
sys.path.insert(0, '../config')
from config import *
from multi_satellite_manager import (
    Sentinel1Manager, LandsatManager, MODISManager, WeatherDataManager
)


class DataFusionEngine:
    """
    Fuses multi-source satellite and weather data into a single
    analysis-ready composite image at 10m resolution.
    """

    @staticmethod
    def resample_to_target(image, target_scale=S2_SCALE):
        """
        Resample an image to the target scale (default 10m) using
        bilinear interpolation. This is critical for fusing data from
        sensors with different native resolutions (30m Landsat, 250m MODIS,
        ~11km ERA5) into a uniform grid.
        """
        return image.resample('bilinear').reproject(
            crs='EPSG:4326',
            scale=target_scale
        )

    @staticmethod
    def create_fused_composite(roi, start_date, end_date, s2_composite=None):
        """
        Master fusion pipeline. Fetches all available data sources and
        combines them into a single multi-band image.
        
        Args:
            roi: ee.Geometry — Region of Interest
            start_date: str — 'YYYY-MM-DD'
            end_date: str — 'YYYY-MM-DD'
            s2_composite: ee.Image — Optional pre-computed Sentinel-2 composite
                          (avoids re-fetching if already available from main pipeline)
        
        Returns:
            dict with keys:
                'fused_image': ee.Image — The unified multi-band composite
                'available_sources': list — Which data sources were successfully loaded
                'band_catalog': dict — Band name → description mapping
        """
        print("\n" + "="*70)
        print("MULTI-SATELLITE DATA FUSION ENGINE")
        print("="*70)
        
        available_sources = []
        bands_to_merge = []
        band_catalog = {}
        
        # -------------------------------------------------------------------
        # SOURCE 1: Sentinel-2 (Primary optical — already in pipeline)
        # -------------------------------------------------------------------
        if s2_composite is not None:
            bands_to_merge.append(s2_composite)
            available_sources.append('Sentinel-2')
            band_catalog.update({
                'NDVI': 'Vegetation health (S2 B8/B4)',
                'NDRE': 'Early stress chlorophyll (S2 B8A/B5)',
                'NDWI': 'Water content (S2 B3/B8)',
                'NDMI': 'Moisture index (S2 B8A/B11)',
                'CIRE': 'Chlorophyll Red-Edge (S2 B7/B5)',
                'SAVI': 'Soil-adjusted vegetation (S2)',
            })
            print(f"\n  [1/6] Sentinel-2 ✓ (pre-computed, passed in)")
        else:
            print(f"\n  [1/6] Sentinel-2 — Not provided, skipping")
        
        # -------------------------------------------------------------------
        # SOURCE 2: Sentinel-1 SAR (All-weather radar)
        # -------------------------------------------------------------------
        print(f"  [2/6] Fetching Sentinel-1 SAR (cloud-penetrating radar)...")
        try:
            s1_composite = Sentinel1Manager.get_composite(roi, start_date, end_date)
            if s1_composite is not None:
                bands_to_merge.append(s1_composite)
                available_sources.append('Sentinel-1 SAR')
                band_catalog.update({
                    'VV': 'SAR vertical backscatter (dB)',
                    'VH': 'SAR cross-pol backscatter (dB)',
                    'VV_VH_RATIO': 'Canopy structure indicator',
                    'DpRVI': 'Radar vegetation index',
                    'SOIL_MOISTURE_PROXY': 'Soil moisture from VV',
                })
        except Exception as e:
            print(f"    ⚠ Sentinel-1 SAR failed: {e}")
        
        # -------------------------------------------------------------------
        # SOURCE 3: Landsat 8/9 (Thermal + optical)
        # -------------------------------------------------------------------
        print(f"  [3/6] Fetching Landsat 8/9 (thermal infrared)...")
        try:
            landsat_composite = LandsatManager.get_composite(roi, start_date, end_date)
            if landsat_composite is not None:
                # Resample from 30m to 10m
                landsat_resampled = DataFusionEngine.resample_to_target(landsat_composite)
                bands_to_merge.append(landsat_resampled)
                available_sources.append('Landsat 8/9')
                band_catalog.update({
                    'LST': 'Land Surface Temperature (°C)',
                    'NDVI_LANDSAT': 'Cross-validated NDVI (Landsat)',
                })
        except Exception as e:
            print(f"    ⚠ Landsat failed: {e}")
        
        # -------------------------------------------------------------------
        # SOURCE 4: MODIS (Phenology baseline)
        # -------------------------------------------------------------------
        print(f"  [4/6] Fetching MODIS phenology baseline...")
        try:
            modis_mean, modis_std = MODISManager.get_phenology_baseline(roi, end_date)
            modis_current = MODISManager.get_current_ndvi(roi, start_date, end_date)
            
            if modis_mean is not None:
                modis_resampled = DataFusionEngine.resample_to_target(modis_mean)
                bands_to_merge.append(modis_resampled)
                available_sources.append('MODIS')
                band_catalog['MODIS_NDVI_BASELINE'] = '5-year mean NDVI for this period'
                
            if modis_std is not None:
                modis_std_resampled = DataFusionEngine.resample_to_target(modis_std)
                bands_to_merge.append(modis_std_resampled)
                band_catalog['MODIS_NDVI_STD'] = 'Historical NDVI standard deviation'
                
            if modis_current is not None:
                modis_curr_resampled = DataFusionEngine.resample_to_target(modis_current)
                bands_to_merge.append(modis_curr_resampled)
                band_catalog['MODIS_NDVI_CURRENT'] = 'Current MODIS NDVI (250m)'
        except Exception as e:
            print(f"    ⚠ MODIS failed: {e}")
        
        # -------------------------------------------------------------------
        # SOURCE 5: ERA5-Land (Weather)
        # -------------------------------------------------------------------
        print(f"  [5/6] Fetching ERA5-Land weather data...")
        try:
            era5 = WeatherDataManager.get_era5_data(roi, start_date, end_date)
            if era5 is not None:
                era5_resampled = DataFusionEngine.resample_to_target(era5)
                bands_to_merge.append(era5_resampled)
                available_sources.append('ERA5-Land')
                band_catalog.update({
                    'TEMPERATURE': 'Mean air temperature (°C)',
                    'HUMIDITY': 'Relative humidity (%)',
                    'SOIL_TEMP': 'Soil temperature (°C)',
                    'TEMP_MAX': 'Maximum temperature (°C)',
                })
        except Exception as e:
            print(f"    ⚠ ERA5 weather failed: {e}")
        
        # -------------------------------------------------------------------
        # SOURCE 6: CHIRPS (Rainfall)
        # -------------------------------------------------------------------
        print(f"  [6/6] Fetching CHIRPS rainfall data...")
        try:
            chirps = WeatherDataManager.get_chirps_rainfall(roi, start_date, end_date)
            if chirps is not None:
                chirps_resampled = DataFusionEngine.resample_to_target(chirps)
                bands_to_merge.append(chirps_resampled)
                available_sources.append('CHIRPS')
                band_catalog.update({
                    'RAINFALL_7D': 'Cumulative rainfall - 7 days (mm)',
                    'RAINFALL_14D': 'Cumulative rainfall - 14 days (mm)',
                    'RAINFALL_MEAN': 'Mean daily rainfall (mm/day)',
                })
        except Exception as e:
            print(f"    ⚠ CHIRPS rainfall failed: {e}")
        
        # -------------------------------------------------------------------
        # FUSION: Stack all bands into a single image
        # -------------------------------------------------------------------
        if len(bands_to_merge) == 0:
            print("\n✗ FUSION FAILED: No data sources available")
            return None
        
        # Start with the first image, add bands from the rest
        fused = bands_to_merge[0]
        for additional_bands in bands_to_merge[1:]:
            fused = fused.addBands(additional_bands)
        
        # Clip to ROI
        fused = fused.clip(roi)
        
        print(f"\n{'='*70}")
        print(f"  FUSION COMPLETE")
        print(f"  Sources loaded: {len(available_sources)}/6 — {', '.join(available_sources)}")
        print(f"  Total bands: {len(band_catalog)}")
        print(f"  Resolution: 10m (unified)")
        print(f"{'='*70}")
        
        return {
            'fused_image': fused,
            'available_sources': available_sources,
            'band_catalog': band_catalog
        }

    @staticmethod
    def get_fused_statistics(fused_image, roi, scale=10):
        """
        Compute mean statistics for all bands in the fused image.
        Used for generating numerical reports and risk scores.
        """
        try:
            stats = fused_image.reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=roi,
                scale=scale,
                maxPixels=1e9
            ).getInfo()
            
            print("✓ Computed fused statistics for all bands")
            return stats
        except Exception as e:
            print(f"✗ Error computing fused statistics: {e}")
            return {}

    @staticmethod
    def get_fused_percentiles(fused_image, roi, scale=10, percentiles=[2, 25, 50, 75, 98]):
        """
        Compute percentiles for all bands — used for dynamic visualization
        and anomaly thresholding.
        """
        try:
            stats = fused_image.reduceRegion(
                reducer=ee.Reducer.percentile(percentiles),
                geometry=roi,
                scale=scale,
                maxPixels=1e9
            ).getInfo()
            return stats
        except Exception as e:
            print(f"✗ Error computing percentiles: {e}")
            return {}
