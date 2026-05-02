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
