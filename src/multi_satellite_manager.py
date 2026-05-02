"""
Multi-Satellite Data Acquisition Manager
Fetches and preprocesses data from multiple free satellite constellations
and weather datasets via Google Earth Engine.

Sources:
  - Sentinel-1 SAR (COPERNICUS/S1_GRD) — Cloud-penetrating radar
  - Landsat 8/9 (LANDSAT/LC08/C02/T1_L2, LC09) — Thermal + optical
  - MODIS (MODIS/061/MOD13Q1) — Regional phenology baseline
  - ERA5-Land (ECMWF/ERA5_LAND/DAILY_AGGR) — Temperature, humidity
  - CHIRPS (UCSB-CHG/CHIRPS/DAILY) — Daily precipitation
"""

import ee
import sys
sys.path.insert(0, '../config')
from config import *


class Sentinel1Manager:
    """
    Sentinel-1 SAR (Synthetic Aperture Radar) data pipeline.
    Provides cloud-penetrating radar imagery for soil moisture
    and crop structural analysis — works day/night, all weather.
    """

    @staticmethod
    def get_collection(roi, start_date, end_date):
        """
        Retrieve filtered Sentinel-1 GRD collection.
        
        Filters: IW mode, VV+VH dual polarization, descending orbit.
        Applies speckle noise reduction via focal median filter.
        
        Returns:
            ee.ImageCollection: Preprocessed SAR collection
        """
        try:
            collection = (ee.ImageCollection(S1_COLLECTION)
                .filterBounds(roi)
                .filterDate(start_date, end_date)
                .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
                .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
                .filter(ee.Filter.eq('instrumentMode', S1_INSTRUMENT_MODE))
                .filter(ee.Filter.eq('orbitProperties_pass', S1_ORBIT_PASS)))
            
            count = collection.size().getInfo()
            print(f"✓ Retrieved {count} Sentinel-1 SAR images")
            
            if count == 0:
                print("  ⚠ No SAR images found. Trying ASCENDING orbit...")
                collection = (ee.ImageCollection(S1_COLLECTION)
                    .filterBounds(roi)
                    .filterDate(start_date, end_date)
                    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
                    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
                    .filter(ee.Filter.eq('instrumentMode', S1_INSTRUMENT_MODE))
                    .filter(ee.Filter.eq('orbitProperties_pass', 'ASCENDING')))
                count = collection.size().getInfo()
                print(f"  ✓ Retrieved {count} SAR images (ASCENDING)")
            
            return collection
        except Exception as e:
            print(f"✗ Error retrieving Sentinel-1: {e}")
            return None

    @staticmethod
    def apply_speckle_filter(image):
        """
        Apply focal median speckle filter to reduce SAR noise.
        Uses a circular kernel of configurable radius.
        """
        return image.focal_median(S1_SPECKLE_KERNEL, 'circle', 'meters')

    @staticmethod
    def add_sar_indices(image):
        """
        Calculate SAR-derived indices for agricultural analysis.
        
        Computes:
          - VV_VH_RATIO: Structure indicator (canopy density/damage)
          - DpRVI: Dual-pol Radar Vegetation Index (biomass proxy)
          - SOIL_MOISTURE_PROXY: VV backscatter as soil moisture indicator
        """
        vv = image.select('VV')
        vh = image.select('VH')
        
        # VV/VH Ratio — sensitive to crop structure and canopy damage
        # When canopy is damaged (pest/disease), VH drops relative to VV
        vv_vh_ratio = vv.subtract(vh).rename('VV_VH_RATIO')
        
        # Dual-Polarization Radar Vegetation Index (DpRVI)
        # Normalized measure: (VV - VH) / (VV + VH)
        # Higher values = denser vegetation biomass
        dprvi = vv.subtract(vh).divide(vv.add(vh).add(0.001)).rename('DpRVI')
        
        # Soil Moisture Proxy — raw VV backscatter
        # Higher VV (less negative dB) = wetter soil
        # Calibrated against field data for specific regions
        soil_moisture = vv.rename('SOIL_MOISTURE_PROXY')
        
        return image.addBands([vv_vh_ratio, dprvi, soil_moisture])

    @staticmethod
    def process_collection(collection):
        """Apply speckle filtering and SAR index computation."""
        processed = (collection
            .map(Sentinel1Manager.apply_speckle_filter)
            .map(Sentinel1Manager.add_sar_indices))
        print("✓ SAR collection processed (speckle filter + indices)")
        return processed

    @staticmethod
    def get_composite(roi, start_date, end_date):
        """
        Full pipeline: fetch → filter → process → composite.
        Returns median composite with SAR bands and indices.
        """
        collection = Sentinel1Manager.get_collection(roi, start_date, end_date)
        if collection is None:
            return None
        
        processed = Sentinel1Manager.process_collection(collection)
        composite = processed.median()
        
        return composite.select(['VV', 'VH', 'VV_VH_RATIO', 'DpRVI', 'SOIL_MOISTURE_PROXY'])


class LandsatManager:
    """
    Landsat 8/9 data pipeline.
    Provides Land Surface Temperature (LST) from thermal bands
    and cross-validated NDVI for historical comparison.
    """

    @staticmethod
    def get_collection(roi, start_date, end_date):
        """
        Retrieve merged Landsat 8 + 9 collection.
        Both satellites share identical band structures in Collection 2.
        """
        try:
            # Merge Landsat 8 and 9 for maximum temporal coverage
            l8 = (ee.ImageCollection(LANDSAT8_COLLECTION)
                .filterBounds(roi)
                .filterDate(start_date, end_date)
                .filter(ee.Filter.lt('CLOUD_COVER', MAX_CLOUD_COVER)))
            
            l9 = (ee.ImageCollection(LANDSAT9_COLLECTION)
                .filterBounds(roi)
                .filterDate(start_date, end_date)
                .filter(ee.Filter.lt('CLOUD_COVER', MAX_CLOUD_COVER)))
            
            merged = l8.merge(l9)
            count = merged.size().getInfo()
            print(f"✓ Retrieved {count} Landsat 8/9 images")
            return merged
        except Exception as e:
            print(f"✗ Error retrieving Landsat: {e}")
            return None

    @staticmethod
    def mask_clouds_landsat(image):
        """
        Cloud masking for Landsat Collection 2 using QA_PIXEL band.
        Bits 3 (cloud) and 4 (cloud shadow) indicate contaminated pixels.
        """
        qa = image.select('QA_PIXEL')
        cloud_bit = ee.Number(2).pow(3).int()
        shadow_bit = ee.Number(2).pow(4).int()
        mask = (qa.bitwiseAnd(cloud_bit).eq(0)
                .And(qa.bitwiseAnd(shadow_bit).eq(0)))
        return image.updateMask(mask)

    @staticmethod
    def compute_lst(image):
        """
        Calculate Land Surface Temperature from Landsat thermal band.
        
        Landsat C2 L2 stores thermal radiance as ST_B10 (Band 10).
        Formula: LST_Celsius = (ST_B10 * 0.00341802 + 149.0) - 273.15
        
        Returns:
            ee.Image: Image with LST band in degrees Celsius
        """
        lst = image.select('ST_B10').multiply(0.00341802).add(149.0).subtract(273.15)
        return lst.rename('LST')

    @staticmethod
    def compute_ndvi_landsat(image):
        """
        NDVI from Landsat bands for cross-validation with Sentinel-2.
        Landsat 8/9: NIR = SR_B5, Red = SR_B4
        """
        # Apply scale factor for surface reflectance
        nir = image.select('SR_B5').multiply(0.0000275).add(-0.2)
        red = image.select('SR_B4').multiply(0.0000275).add(-0.2)
        ndvi = nir.subtract(red).divide(nir.add(red).add(0.001)).rename('NDVI_LANDSAT')
        return ndvi

    @staticmethod
    def get_composite(roi, start_date, end_date):
        """
        Full pipeline: fetch → mask → compute LST + NDVI → composite.
        """
        collection = LandsatManager.get_collection(roi, start_date, end_date)
        if collection is None:
            return None
        
        masked = collection.map(LandsatManager.mask_clouds_landsat)
        
        # Compute LST and NDVI for each image, then composite
        def process_image(img):
            lst = LandsatManager.compute_lst(img)
            ndvi = LandsatManager.compute_ndvi_landsat(img)
            return lst.addBands(ndvi)
        
        processed = masked.map(process_image)
        composite = processed.median()
        
        print("✓ Landsat LST + NDVI composite created")
        return composite


class MODISManager:
    """
    MODIS data pipeline.
    Provides long-term regional phenology baseline for determining
    whether current NDVI deviations are seasonal or anomalous.
    """

    @staticmethod
    def get_phenology_baseline(roi, current_date, years=5):
        """
        Calculate a multi-year NDVI phenology baseline for the same
        calendar period (±15 days) across the past N years.
        
        This tells us: "What should healthy vegetation look like right now?"
        
        Returns:
            tuple: (mean_image, stddev_image) for the baseline period
        """
        try:
            print(f"  Calculating {years}-year MODIS phenology baseline...")
            
            target_date = ee.Date(current_date)
            
            def get_yearly_modis(year_offset):
                year_date = target_date.advance(ee.Number(year_offset).multiply(-1), 'year')
                window_start = year_date.advance(-15, 'day')
                window_end = year_date.advance(15, 'day')
                
                return (ee.ImageCollection(MODIS_NDVI_COLLECTION)
                    .filterBounds(roi)
                    .filterDate(window_start, window_end)
                    .select('NDVI')
                    .median()
                    .multiply(0.0001))  # MODIS NDVI scale factor
            
            year_offsets = ee.List.sequence(1, years)
            historical = ee.ImageCollection.fromImages(year_offsets.map(get_yearly_modis))
            
            mean_ndvi = historical.mean().rename('MODIS_NDVI_BASELINE')
            std_ndvi = historical.reduce(ee.Reducer.stdDev()).rename('MODIS_NDVI_STD')
            
            print(f"  ✓ MODIS {years}-year baseline computed")
            return mean_ndvi, std_ndvi
        except Exception as e:
            print(f"  ✗ Error computing MODIS baseline: {e}")
            return None, None

    @staticmethod
    def get_current_ndvi(roi, start_date, end_date):
        """Get current MODIS NDVI for comparison with baseline."""
        try:
            collection = (ee.ImageCollection(MODIS_NDVI_COLLECTION)
                .filterBounds(roi)
                .filterDate(start_date, end_date)
                .select('NDVI'))
            
            composite = collection.median().multiply(0.0001).rename('MODIS_NDVI_CURRENT')
            return composite
        except Exception as e:
            print(f"  ✗ Error retrieving current MODIS: {e}")
            return None


class WeatherDataManager:
    """
    Weather data pipeline combining ERA5-Land and CHIRPS.
    Provides temperature, humidity, and rainfall data critical
    for disease outbreak prediction.
    """

    @staticmethod
    def get_era5_data(roi, start_date, end_date):
        """
        Retrieve ERA5-Land daily aggregated weather data.
        
        Returns composite with:
          - TEMPERATURE: Mean 2m air temperature (°C)
          - HUMIDITY: Relative humidity proxy from temp + dewpoint
          - SOIL_TEMP: Soil temperature at level 1 (°C)
        """
        try:
            collection = (ee.ImageCollection(ERA5_COLLECTION)
                .filterBounds(roi)
                .filterDate(start_date, end_date))
            
            count = collection.size().getInfo()
            print(f"  ✓ Retrieved {count} ERA5-Land weather records")
            
            def process_era5(image):
                # Temperature: Kelvin → Celsius
                temp = image.select(ERA5_BANDS['temperature']).subtract(273.15).rename('TEMPERATURE')
                
                # Dewpoint: Kelvin → Celsius
                dewpoint = image.select(ERA5_BANDS['dewpoint']).subtract(273.15).rename('DEWPOINT')
                
                # Relative Humidity approximation using Magnus formula
                # RH ≈ 100 * exp((17.625 * Td) / (243.04 + Td)) / exp((17.625 * T) / (243.04 + T))
                rh = dewpoint.expression(
                    '100 * exp((17.625 * Td) / (243.04 + Td)) / exp((17.625 * T) / (243.04 + T))',
                    {'Td': dewpoint, 'T': temp}
                ).rename('HUMIDITY')
                
                # Soil temperature
                soil_temp = image.select(ERA5_BANDS['soil_temp']).subtract(273.15).rename('SOIL_TEMP')
                
                return temp.addBands([rh, soil_temp])
            
            processed = collection.map(process_era5)
            
            # Mean temperature and humidity over the period
            mean_composite = processed.mean()
            
            # Also compute max temperature (for heat stress detection)
            max_temp = processed.select('TEMPERATURE').max().rename('TEMP_MAX')
            
            result = mean_composite.addBands(max_temp)
            
            print("  ✓ ERA5 weather composite created (temp, humidity, soil temp)")
            return result
        except Exception as e:
            print(f"  ✗ Error retrieving ERA5 data: {e}")
            return None

    @staticmethod
    def get_chirps_rainfall(roi, start_date, end_date):
        """
        Retrieve CHIRPS daily precipitation data.
        
        Returns composite with:
          - RAINFALL_7D: Cumulative rainfall over last 7 days (mm)
          - RAINFALL_14D: Cumulative rainfall over last 14 days (mm)
          - RAINFALL_MEAN: Mean daily rainfall (mm/day)
        """
        try:
            end = ee.Date(end_date)
            
            # 7-day cumulative
            start_7d = end.advance(-7, 'day')
            rain_7d = (ee.ImageCollection(CHIRPS_COLLECTION)
                .filterBounds(roi)
                .filterDate(start_7d, end)
                .select('precipitation')
                .sum()
                .rename('RAINFALL_7D'))
            
            # 14-day cumulative
            start_14d = end.advance(-14, 'day')
            rain_14d = (ee.ImageCollection(CHIRPS_COLLECTION)
                .filterBounds(roi)
                .filterDate(start_14d, end)
                .select('precipitation')
                .sum()
                .rename('RAINFALL_14D'))
            
            # Mean daily rainfall over the analysis period
            rain_mean = (ee.ImageCollection(CHIRPS_COLLECTION)
                .filterBounds(roi)
                .filterDate(start_date, end_date)
                .select('precipitation')
                .mean()
                .rename('RAINFALL_MEAN'))
            
            result = rain_7d.addBands([rain_14d, rain_mean])
            
            print("  ✓ CHIRPS rainfall data retrieved (7d, 14d cumulative + daily mean)")
            return result
        except Exception as e:
            print(f"  ✗ Error retrieving CHIRPS rainfall: {e}")
            return None

    @staticmethod
    def get_weather_composite(roi, start_date, end_date):
        """
        Full weather pipeline: ERA5 + CHIRPS combined.
        """
        era5 = WeatherDataManager.get_era5_data(roi, start_date, end_date)
        chirps = WeatherDataManager.get_chirps_rainfall(roi, start_date, end_date)
        
        if era5 is None and chirps is None:
            return None
        
        result = era5 if era5 else ee.Image.constant(0).rename('TEMPERATURE')
        if chirps:
            result = result.addBands(chirps)
        
        return result

class DataFusionEngine:
    """
    Multi-Sensor Analytical Brain.
    Fuses optical, radar, thermal, and meteorological data into a unified
    high-resolution agricultural composite.
    """

    @staticmethod
    def fuse_multi_sensor_data(roi, start_date, end_date, sentinel2_image=None):
        """
        Orchestrate data acquisition from 5 satellite/weather sources.
        
        Args:
            roi: ee.Geometry
            start_date, end_date: str (YYYY-MM-DD)
            sentinel2_image: ee.Image (optional)
            
        Returns:
            dict with fused ee.Image and availability metadata
        """
        print("\n  --- Multi-Sensor Data Fusion Engine ---")
        
        sources = []
        fused = sentinel2_image if sentinel2_image else ee.Image.constant(0).rename('BASE')
        if sentinel2_image:
            sources.append('Sentinel-2 Optical')
            
        # 1. SAR (Radar)
        sar = Sentinel1Manager.get_composite(roi, start_date, end_date)
        if sar:
            fused = fused.addBands(sar)
            sources.append('Sentinel-1 SAR')
            
        # 2. Landsat (Thermal)
        landsat = LandsatManager.get_composite(roi, start_date, end_date)
        if landsat:
            fused = fused.addBands(landsat)
            sources.append('Landsat 8/9')
            
        # 3. MODIS (Phenology Baseline)
        modis_base, modis_std = MODISManager.get_phenology_baseline(roi, end_date)
        modis_curr = MODISManager.get_current_ndvi(roi, start_date, end_date)
        if modis_base and modis_curr:
            fused = fused.addBands([modis_base, modis_std, modis_curr])
            sources.append('MODIS (Historical)')
            
        # 4. Weather (ERA5 + CHIRPS)
        weather = WeatherDataManager.get_weather_composite(roi, start_date, end_date)
        if weather:
            fused = fused.addBands(weather)
            sources.append('ERA5 + CHIRPS (Weather)')
            
        print(f"  ✓ Fused {len(sources)} sources into composite")
        print(f"    Active bands: {fused.bandNames().getInfo()}")
        
        return {
            'fused_image': fused,
            'available_sources': sources,
            'metadata': {
                'start_date': start_date,
                'end_date': end_date,
                'roi': roi.toGeoJSON()
            }
        }
