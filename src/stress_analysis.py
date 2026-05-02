import ee
import datetime
import numpy as np
import pandas as pd
import config

class StressIntelligenceEngine:
    """
    Advanced intelligence engine for detecting crop stress through temporal anomalies.
    Moves beyond simple snapshots to identify 'industry-grade' stress signals.
    """
    
    @staticmethod
    def get_historical_baseline(roi, current_date, years=config.HISTORICAL_YEARS):
        """
        Fetches historical NDVI baseline (Mean/StdDev) for the same period over past years.
        """
        print(f"  Calculating {years}-year historical baseline for ROI...")
        
        # Define the 'window' (e.g., same month/day +- 15 days)
        start_date = ee.Date(current_date)
        
        def get_yearly_image(year_offset):
            year_date = start_date.advance(ee.Number(year_offset).multiply(-1), 'year')
            # Look at a 30-day window around the target date in history
            window_start = year_date.advance(-15, 'day')
            window_end = year_date.advance(15, 'day')
            
            collection = ee.ImageCollection(config.S2_COLLECTION) \
                .filterBounds(roi) \
                .filterDate(window_start, window_end) \
                .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', config.MAX_CLOUD_COVER))
            
            # Calculate NDVI for this window
            def add_ndvi(img):
                ndvi = img.normalizedDifference(['B8', 'B4']).rename('NDVI')
                return img.addBands(ndvi)
            
            return collection.map(add_ndvi).select('NDVI').median()

        # Create a list of historical years
        year_offsets = ee.List.sequence(1, years)
        historical_images = ee.ImageCollection.fromImages(year_offsets.map(get_yearly_image))
        
        # Calculate Stats across the collection
        mean_image = historical_images.mean()
        std_image = historical_images.reduce(ee.Reducer.stdDev())
        
        return mean_image, std_image

    @staticmethod
    def detect_anomalies(current_ndvi_image, roi, current_date):
        """
        Calculates the Z-Score to identify statistically significant stress.
        Z = (Current - Historical Mean) / Historical StdDev
        """
        mean_img, std_img = StressIntelligenceEngine.get_historical_baseline(roi, current_date)
        
        # Z-Score calculation
        # Adding a small constant to stdDev to avoid division by zero
        z_score = current_ndvi_image.subtract(mean_img).divide(std_img.add(0.001)).rename('z_score')
        
        # Threshold for 'Industry-Ready' Stress detection
        # Z < -1.5 typically indicates significant deviation from normal health
        stress_mask = z_score.lt(config.ANOMALY_THRESHOLD).rename('stress_anomaly')
        
        return z_score, stress_mask

    @staticmethod
    def calculate_water_stress(ee_image):
        """
        Detects leaf water content using the NDWI (Normalized Difference Water Index).
        Formula: (NIR - SWIR) / (NIR + SWIR)
        Note: SWIR is Band 11 (B11) in Sentinel-2.
        """
        ndwi = ee_image.normalizedDifference(['B8', 'B11']).rename('NDWI')
        return ndwi

    @staticmethod
    def generate_stress_report_data(z_score_arr, ndwi_arr, farm_id="PLOT_001"):
        """
        Aggregates array data into a business-ready summary.
        """
        # Percentage of farm area under critical stress
        total_pixels = z_score_arr.size
        stressed_pixels = np.sum(z_score_arr < config.ANOMALY_THRESHOLD)
        stress_percentage = (stressed_pixels / total_pixels) * 100
        
        avg_ndwi = np.mean(ndwi_arr)
        
        status = "Healthy"
        if stress_percentage > 20: status = "Warning: Moderate Stress"
        if stress_percentage > 50: status = "Critical: High Loss Risk"
        
        report = {
            "farm_id": farm_id,
            "timestamp": datetime.datetime.now().isoformat(),
            "stress_area_pct": round(stress_percentage, 2),
            "avg_moisture_index": round(float(avg_ndwi), 4),
            "status": status,
            "recommendation": "Increase irrigation" if avg_ndwi < config.WATER_STRESS_THRESHOLD else "Monitor localized pests"
        }
        
        return report
    @staticmethod
    def generate_prescription_grid(roi, ee_image, grid_size_meters=10):
        """
        Divides the farm into a grid (Rows & Columns) and calculates average stress per cell.
        This is the 'Industry Standard' for variable rate application (VRA).
        """
        print(f"  Generating {grid_size_meters}m prescription grid...")
        
        # 1. Create a grid over the ROI
        grid = roi.coveringGrid(roi.projection(), grid_size_meters)
        
        # IMPORTANT: Filter grid to only those intersecting the farm
        grid = grid.filterBounds(roi)
        
        # 2. Calculate mean values for each grid cell
        # We take NDVI and Z-Score
        grid_stats = ee_image.reduceRegions(
            collection=grid,
            reducer=ee.Reducer.mean(),
            scale=10
        )
        
        # 3. Filter out cells that don't overlap with the actual farm boundary
        grid_stats = grid_stats.filter(ee.Filter.notNull(['NDVI']))
        
        return grid_stats

    # ========================================================================
    # SAR-Based Anomaly Detection (Cloud-Penetrating)
    # ========================================================================
    
    @staticmethod
    def detect_sar_structural_anomaly(sar_composite, roi, historical_vvvh=None):
        """
        Detect canopy structural damage using SAR VV/VH ratio.
        
        Works through cloud cover — essential during monsoon when optical
        data has gaps for weeks. Changes in the VV/VH ratio indicate
        physical damage to the crop canopy (pest feeding, wind damage,
        lodging, or severe disease causing plant collapse).
        
        Args:
            sar_composite: ee.Image — SAR composite with VV, VH bands
            roi: ee.Geometry — Region of Interest
            historical_vvvh: float — Optional historical mean VV/VH ratio
            
        Returns:
            dict with SAR anomaly statistics
        """
        print("  Analyzing SAR structural integrity...")
        
        try:
            vv = sar_composite.select('VV')
            vh = sar_composite.select('VH')
            
            # Current VV/VH ratio
            vvvh_ratio = vv.subtract(vh).rename('VV_VH_RATIO')
            
            # Get statistics
            stats = vvvh_ratio.reduceRegion(
                reducer=ee.Reducer.mean().combine(
                    reducer2=ee.Reducer.stdDev(), sharedInputs=True
                ),
                geometry=roi,
                scale=10,
                maxPixels=1e9
            ).getInfo()
            
            current_mean = stats.get('VV_VH_RATIO_mean', 0)
            current_std = stats.get('VV_VH_RATIO_stdDev', 0)
            
            # If historical baseline provided, compute Z-score
            sar_anomaly = None
            if historical_vvvh is not None:
                sar_anomaly = (current_mean - historical_vvvh) / max(current_std, 0.01)
            
            result = {
                'vvvh_mean': current_mean,
                'vvvh_std': current_std,
                'sar_z_score': sar_anomaly,
                'structural_status': 'Normal'
            }
            
            if sar_anomaly is not None:
                if sar_anomaly < -1.5:
                    result['structural_status'] = 'Significant canopy damage detected'
                elif sar_anomaly < -1.0:
                    result['structural_status'] = 'Moderate structural change'
            elif current_std > 3:
                result['structural_status'] = 'High spatial variability — potential localized damage'
            
            print(f"  ✓ SAR Analysis: Mean VV/VH = {current_mean:.2f}, Status = {result['structural_status']}")
            return result
            
        except Exception as e:
            print(f"  ✗ SAR analysis failed: {e}")
            return {'structural_status': 'SAR data unavailable'}

    @staticmethod
    def classify_stress_with_weather(spectral_stats, weather_stats):
        """
        Weather-correlated stress classification.
        
        Combines spectral indices with meteorological data to determine
        the most likely CAUSE of observed stress (not just its presence).
        
        Args:
            spectral_stats: dict — NDVI, NDRE, NDWI, CIRE values
            weather_stats: dict — TEMPERATURE, HUMIDITY, RAINFALL values
            
        Returns:
            dict with stress classification and confidence
        """
        ndvi = spectral_stats.get('NDVI', 0.5)
        ndre = spectral_stats.get('NDRE', 0.4)
        ndwi = spectral_stats.get('NDWI', 0.2)
        cire = spectral_stats.get('CIRE', 2.0)
        
        temp = weather_stats.get('TEMPERATURE', 25)
        humidity = weather_stats.get('HUMIDITY', 60)
        rainfall_7d = weather_stats.get('RAINFALL_7D', 10)
        
        classifications = []
        
        # Rule 1: Low NDVI + Low NDWI + High Temp = Drought
        if ndvi < 0.5 and ndwi < 0.15 and temp > 32:
            classifications.append({
                'type': 'Drought/Heat Stress',
                'confidence': 0.85,
                'evidence': f'Low vegetation ({ndvi:.2f}), dry canopy ({ndwi:.2f}), high temp ({temp:.0f}°C)'
            })
        
        # Rule 2: Low NDRE + Normal NDWI + High Humidity = Fungal/Disease
        if ndre < 0.35 and ndwi > 0.15 and humidity > 70:
            classifications.append({
                'type': 'Fungal/Disease Infection',
                'confidence': 0.80,
                'evidence': f'Chlorophyll loss ({ndre:.2f}), wet conditions ({humidity:.0f}%), adequate moisture ({ndwi:.2f})'
            })
        
        # Rule 3: Low CIRE + Normal NDVI = Early Stage Nutrient Deficiency
        if cire < 1.5 and ndvi > 0.5:
            classifications.append({
                'type': 'Nutrient Deficiency',
                'confidence': 0.75,
                'evidence': f'Low chlorophyll index ({cire:.2f}) despite normal canopy ({ndvi:.2f})'
            })
        
        # Rule 4: High Rainfall + Low NDVI + Normal Temp = Waterlogging
        if rainfall_7d > 40 and ndvi < 0.5 and temp < 35:
            classifications.append({
                'type': 'Waterlogging/Root Damage',
                'confidence': 0.80,
                'evidence': f'Heavy rainfall ({rainfall_7d:.0f}mm/7d), declining vegetation ({ndvi:.2f})'
            })
        
        if not classifications:
            classifications.append({
                'type': 'Healthy / No Significant Stress',
                'confidence': 0.90,
                'evidence': 'All spectral and environmental parameters within normal ranges'
            })
        
        # Sort by confidence
        classifications.sort(key=lambda x: x['confidence'], reverse=True)
        
        return {
            'primary_diagnosis': classifications[0],
            'all_diagnoses': classifications,
            'data_used': {
                'spectral': spectral_stats,
                'weather': weather_stats
            }
        }
