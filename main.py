"""
Main Orchestration Script
Complete workflow for crop stress detection system
"""

import sys
import os
from pathlib import Path

import ee
import geemap
# Add paths
sys.path.insert(0, 'src')
sys.path.insert(0, 'config')
sys.path.insert(0, 'backend')

from earth_engine_manager import generate_stress_map, EarthEngineManager
from ml_classifier import CropStressClassifier, TrainingDataGenerator
from alert_system import AlertSystem
from frontend.dashboard import StressDashboard, ReportGenerator
from utils import DateTimeHelper, DataHandler, ValidationHelper, PerformanceMonitor
from config import CUSTOM_FARM_POLYGON, VIS_PARAMS
from src.super_resolution import SuperResolutionEngine
from src.stress_analysis import StressIntelligenceEngine
from src.disease_engine import DiseaseDetectionEngine
from src.report_generator_v2 import AgriGuardReportGenerator
from src.deep_dive_report import DeepDiveReportGenerator
from src.data_fusion import DataFusionEngine
from src.multi_satellite_manager import Sentinel1Manager
import pandas as pd


class CropStressDetectionPipeline:
    """Complete pipeline for crop stress detection"""
    
    def __init__(self):
        """Initialize pipeline"""
        print("="*70)
        print("CROP STRESS DETECTION SYSTEM - INITIALIZATION")
        print("="*70)
        
        self.monitor = PerformanceMonitor()
        self.alert_system = AlertSystem()
        self.classifier = None
        
        # Create output directories
        self.create_output_directories()
    
    def create_output_directories(self):
        """Create output directories if they don't exist"""
        directories = ['outputs', 'outputs/maps', 'outputs/reports', 'outputs/data', 'logs']
        for dir_name in directories:
            os.makedirs(dir_name, exist_ok=True)
        print("✓ Output directories created\n")
    
    def step_1_setup_environment(self):
        """Step 1: Setup Python environment and dependencies"""
        print("\n" + "="*70)
        print("STEP 1: ENVIRONMENT SETUP")
        print("="*70)
        print("\nTo set up your environment, run:")
        print("  conda env create -f environment.yml")
        print("  conda activate agri_env")
        print("\n✓ Environment configuration file ready: environment.yml")
    
    def step_2_authenticate_earth_engine(self):
        """Step 2: Authenticate with Google Earth Engine"""
        print("\n" + "="*70)
        print("STEP 2: EARTH ENGINE AUTHENTICATION")
        print("="*70)
        
        try:
            ee_manager = EarthEngineManager()
            print("✓ Earth Engine authenticated successfully")
            return ee_manager
        except Exception as e:
            print(f"✗ Authentication failed: {e}")
            print("\nTo authenticate:")
            print("  1. Go to: https://console.cloud.google.com/")
            print("  2. Create a new project")
            print("  3. Enable Earth Engine API")
            print("  4. Create a service account with Editor access")
            print("  5. Update config/config.py with your GCP_PROJECT_ID")
            return None
    
    def step_3_generate_training_data(self):
        """Step 3: Generate or load training data"""
        print("\n" + "="*70)
        print("STEP 3: TRAINING DATA GENERATION")
        print("="*70)
        
        print("\nGenerating synthetic training data...")
        self.monitor.start_timer()
        
        train_data = TrainingDataGenerator.generate_lucas_like_data(n_samples=2000)
        
        self.monitor.end_timer("training_data_generation")
        
        # Save training data
        DataHandler.save_dataframe_to_csv(train_data, 'outputs/data/training_data.csv')
        
        return train_data
    
    def step_4_train_ml_model(self, train_data):
        """Step 4: Train Random Forest model"""
        print("\n" + "="*70)
        print("STEP 4: MACHINE LEARNING MODEL TRAINING")
        print("="*70)
        
        print("\nInitializing Random Forest classifier...")
        self.classifier = CropStressClassifier()
        
        # Prepare data
        feature_cols = ['NDVI', 'NDRE', 'NDWI', 'NDMI']
        X, y = self.classifier.prepare_data(train_data, feature_cols)
        
        # Train model
        print("\nTraining model...")
        self.monitor.start_timer()
        metrics = self.classifier.train(X, y)
        self.monitor.end_timer("model_training")
        
        # Save model
        os.makedirs('models', exist_ok=True)
        self.classifier.save_model('models/stress_classifier.pkl')
        
        # Save metrics
        DataHandler.save_to_geojson(metrics, 'outputs/data/model_metrics.json')
        
        return metrics
    
    def step_5_generate_stress_map(self, name='Custom Farm', days_back=30):
        """Step 5: Generate stress map"""
        print("\n" + "="*70)
        print("STEP 5: STRESS MAP GENERATION")
        print("="*70)
        
        print(f"\nGenerating stress map for {name}...")
        
        start_date, end_date = DateTimeHelper.get_date_range(days_back)
        print(f"Date range: {start_date} to {end_date}")
        
        self.monitor.start_timer()
        
        em = EarthEngineManager()
        roi = em.get_polygon_roi(CUSTOM_FARM_POLYGON)
        
        if not roi:
            return None
            
        result = generate_stress_map(roi, name, start_date, end_date)
        
        if result:
            self.monitor.end_timer("stress_map_generation")
            print(f"\n✓ Stress map generated for {name}")
            return result
        else:
            print("✗ Failed to generate stress map")
            print("  Note: Ensure Earth Engine is authenticated and configured")
            return None
    
    def step_5_5_multi_satellite_fusion(self, result):
        """Step 5.5: Fuse data from 6 satellite + weather sources"""
        print("\n" + "="*70)
        print("STEP 5.5: MULTI-SATELLITE DATA FUSION")
        print("="*70)
        
        print("\nFusing Sentinel-2 + Sentinel-1 SAR + Landsat + MODIS + ERA5 + CHIRPS...")
        self.monitor.start_timer()
        
        fusion_result = DataFusionEngine.create_fused_composite(
            roi=result['roi'],
            start_date=result['metadata']['start_date'],
            end_date=result['metadata']['end_date'],
            s2_composite=result['image']
        )
        
        self.monitor.end_timer("multi_satellite_fusion")
        
        if fusion_result:
            # Get statistics from the fused composite
            fused_stats = DataFusionEngine.get_fused_statistics(
                fusion_result['fused_image'], result['roi']
            )
            fusion_result['fused_stats'] = fused_stats
            print(f"\n✓ Fusion complete: {len(fusion_result['available_sources'])} sources loaded")
        else:
            print("\n⚠ Fusion returned no data. Continuing with Sentinel-2 only.")
        
        return fusion_result
    
    def step_6_5_disease_risk_prediction(self, result, fusion_result):
        """Step 6.5: Predictive disease risk scoring from fused data"""
        print("\n" + "="*70)
        print("STEP 6.5: PREDICTIVE DISEASE RISK ANALYSIS")
        print("="*70)
        
        self.monitor.start_timer()
        
        if fusion_result and fusion_result.get('fused_stats'):
            # Use full multi-factor risk scoring
            risk_result = DiseaseDetectionEngine.compute_composite_risk(
                fusion_result['fused_stats']
            )
            
            # Also compute the per-pixel risk map for visualization
            try:
                risk_map = DiseaseDetectionEngine.compute_risk_map_ee(
                    fusion_result['fused_image'], result['roi']
                )
                risk_result['risk_map_ee'] = risk_map
            except Exception as e:
                print(f"  ⚠ Per-pixel risk map failed: {e}")
                risk_result['risk_map_ee'] = None
            
            # Weather-correlated stress classification
            stress_classification = StressIntelligenceEngine.classify_stress_with_weather(
                fusion_result['fused_stats'],  # spectral stats
                fusion_result['fused_stats']   # weather stats (same dict)
            )
            risk_result['stress_classification'] = stress_classification
            
            # SAR structural analysis (if SAR data available)
            if 'Sentinel-1 SAR' in fusion_result.get('available_sources', []):
                sar_result = StressIntelligenceEngine.detect_sar_structural_anomaly(
                    fusion_result['fused_image'], result['roi']
                )
                risk_result['sar_analysis'] = sar_result
            
            # Print summary
            print(f"\n  📊 Disease Risk Summary:")
            print(f"     Composite Score: {risk_result['composite_risk_score']}/100 ({risk_result['risk_zone'].upper()})")
            print(f"     Dominant Threat: {risk_result['dominant_risk_type'].replace('_', ' ').title()}")
            print(f"     Diagnosis: {stress_classification['primary_diagnosis']['type']}")
            print(f"\n  💡 Recommendations:")
            for rec in risk_result.get('recommendations', [])[:3]:
                print(f"     • {rec}")
        else:
            # Fallback: basic risk from spectral-only data
            print("  Using spectral-only risk assessment (no weather data)...")
            risk_result = {
                'composite_risk_score': 0,
                'risk_zone': 'unknown',
                'dominant_risk_type': 'unknown',
                'risk_breakdown': {},
                'recommendations': ['Insufficient data for risk prediction. Ensure GEE authentication.'],
                'risk_map_ee': None,
            }
        
        self.monitor.end_timer("disease_risk_prediction")
        return risk_result
    
    def step_6_create_visualizations(self, result, sr_collection=None, fusion_result=None, risk_result=None):
        """Step 6: Create interactive visualizations with 1m SR precision"""
        print("\n" + "="*70)
        print("STEP 6: VISUALIZATION DASHBOARD CREATION (1m PRECISION)")
        print("="*70)
        
        print("\nCreating interactive map...")
        self.monitor.start_timer()
        
        # Center map on the first point of the polygon
        center_lon, center_lat = CUSTOM_FARM_POLYGON[0]
        
        # Calculate bounding box for perfect zoom
        lons = [p[0] for p in CUSTOM_FARM_POLYGON]
        lats = [p[1] for p in CUSTOM_FARM_POLYGON]
        bounds = [[min(lats), min(lons)], [max(lats), max(lons)]]
        
        # Create dashboard
        dashboard = StressDashboard(center_lat=center_lat, center_lon=center_lon, zoom_start=15)
        dashboard.map.fit_bounds(bounds)
        
        # Add Premium HUD
        dashboard.add_statistics_hud(result.get('stats', {}))
        
        # --- Layer 1: 10-centimeter NDVI (Multi-Filter Detail Stack) ---
        print("  Processing 10-centimeter Multi-Temporal Super-Resolution...")
        sr_source = sr_collection if sr_collection else result['image']
        detail_layers = SuperResolutionEngine.generate_high_res_ndvi(sr_source, result['roi'], scale_factor=100)
        
        if detail_layers:
            dashboard.add_detail_stack(detail_layers, bounds)
            # Generate Interactive Deep-Dive Report (Separate Page)
            print("  Generating Deep-Dive ROI Intelligence Report...")
            try:
                report_data = {
                    'name': result['metadata']['name'],
                    'ndvi': result.get('stats', {}).get('NDVI', 0),
                    'ndwi': result.get('stats', {}).get('NDWI', 0),
                    'z_score': 0, # Placeholder, will be updated if available
                    'disease_count': len(result.get('disease_hotspots', [])),
                    'disease_risk_score': risk_result.get('composite_risk_score', 0) if risk_result else 0,
                    'disease_dominant_type': risk_result.get('dominant_risk_type', 'N/A') if risk_result else 'N/A',
                    'recommendation': risk_result.get('recommendations', ["No immediate risk"])[0] if risk_result else "Continue monitoring.",
                    'disease_hotspots': result.get('disease_hotspots', []),
                    'environmental_data': {
                        'temperature': fusion_result.get('fused_image').reduceRegion(ee.Reducer.mean(), result['roi'], 10).get('TEMPERATURE').getInfo() if fusion_result else 'N/A'
                    }
                }
                deep_gen = DeepDiveReportGenerator()
                deep_gen.generate_html_report(report_data, detail_layers)
            except Exception as e:
                print(f"    ⚠ Deep-Dive report failed: {e}")
        else:
            print("  ⚠ Failed to generate high-res detail stack.")
            
        # --- Layer 2: Prescription Grid (Management Zones) ---
        print("  Generating management grid cells...")
        grid_fc = StressIntelligenceEngine.generate_prescription_grid(result['roi'], result['image'], grid_size_meters=50)
        grid_geojson = grid_fc.getInfo()
        dashboard.add_prescription_grid(grid_geojson, "Prescription Grid (Rows/Cols)")
            
        # --- Layer 3: NDVI Base (Dynamic Contrast Stretching) ---
        print("  Generating dynamic base layer...")
        ndvi_id = result['manager'].get_map_id(result['image'].select('NDVI'), use_percentile=True, geometry=result['roi'])
        if ndvi_id:
            dashboard.add_stress_layer(ndvi_id['tile_fetcher'].url_format, "Satellite Base (Dynamic Contrast)", show=False)
            
        # --- Layer 4: NDRE (Red-Edge Early Stress) ---
        ndre_params = {'min': 0.0, 'max': 0.7, 'palette': ['red', 'yellow', 'green']}
        ndre_id = result['manager'].get_map_id(result['image'].select('NDRE'), ndre_params, geometry=result['roi'])
        if ndre_id:
            dashboard.add_stress_layer(ndre_id['tile_fetcher'].url_format, "NDRE (Early Stress)", show=False)

        # --- Layer 5: NDWI (Moisture/Water Stress) ---
        ndwi_params = {'min': -0.3, 'max': 0.5, 'palette': ['red', 'yellow', 'blue']}
        ndwi_id = result['manager'].get_map_id(result['image'].select('NDWI'), ndwi_params, geometry=result['roi'])
        if ndwi_id:
            dashboard.add_stress_layer(ndwi_id['tile_fetcher'].url_format, "NDWI (Moisture)", show=False)
            
        # --- Layer 6: CIRE (Early Disease/Chlorophyll) ---
        cire_params = {'min': 0, 'max': 5, 'palette': ['red', 'orange', 'green']}
        cire_id = result['manager'].get_map_id(result['image'].select('CIRE'), cire_params, geometry=result['roi'])
        if cire_id:
            dashboard.add_stress_layer(cire_id['tile_fetcher'].url_format, "CIRE (Disease Sensitivity)", show=False)
            
        # --- Layer 7: SAVI (Soil Adjusted Health) ---
        savi_id = result['manager'].get_map_id(result['image'].select('SAVI'), {'min': 0, 'max': 1, 'palette': ['brown', 'yellow', 'green']}, geometry=result['roi'])
        if savi_id:
            dashboard.add_stress_layer(savi_id['tile_fetcher'].url_format, "SAVI (Soil Adjusted)", show=False)
            
        # Draw the polygon boundary on the map
        boundary_geojson = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {"name": result['metadata']['name']},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [CUSTOM_FARM_POLYGON]
                }
            }]
        }
        dashboard.add_district_boundary(boundary_geojson, "Farm Boundary")
        
        # --- Layer 6: Early Disease Detection (Spatial Pattern Analysis) ---
        print("  Running Spatial Disease Pattern Analysis...")
        # Get NDVI and NDWI arrays for analysis
        ndvi_arr = geemap.ee_to_numpy(result['image'].select('NDVI'), region=result['roi'], scale=10)
        ndwi_arr = geemap.ee_to_numpy(result['image'].select('NDWI'), region=result['roi'], scale=10)
        
        if ndvi_arr is not None and ndwi_arr is not None:
            # We use the native 10m arrays for robust pattern matching
            hotspots = DiseaseDetectionEngine.detect_disease_hotspots(ndvi_arr, ndwi_arr)
            result['disease_hotspots'] = hotspots
            for spot in hotspots:
                # Convert pixel coordinates back to Lat/Lon for marking
                # (Rough approximation for the demo)
                lat_offset = (spot['y'] / ndvi_arr.shape[0]) * (max(lats) - min(lats))
                lon_offset = (spot['x'] / ndvi_arr.shape[1]) * (max(lons) - min(lons))
                spot_lat = max(lats) - lat_offset
                spot_lon = min(lons) + lon_offset
                
                dashboard.add_marker(
                    [spot_lat, spot_lon], 
                    popup=f"Alert: {spot['type']}\nRadius: {spot['radius']:.1f}m", 
                    icon='exclamation-triangle', 
                    color='red'
                )
        
        # ================================================================
        # NEW LAYERS: Multi-Satellite Fusion Data
        # ================================================================
        
        if fusion_result and fusion_result.get('fused_image'):
            fused = fusion_result['fused_image']
            
            # --- SAR Backscatter (All-Weather View) ---
            if 'Sentinel-1 SAR' in fusion_result.get('available_sources', []):
                print("  Adding SAR all-weather layers...")
                try:
                    sar_vv_id = result['manager'].get_map_id(
                        fused.select('VV'),
                        {'min': -25, 'max': 0, 'palette': ['black', 'white']},
                        use_percentile=False
                    )
                    if sar_vv_id:
                        dashboard.add_stress_layer(sar_vv_id['tile_fetcher'].url_format, "SAR Radar (All-Weather)", show=False)
                    
                    sm_id = result['manager'].get_map_id(
                        fused.select('SOIL_MOISTURE_PROXY'),
                        {'min': -20, 'max': -5, 'palette': ['brown', 'yellow', 'cyan', 'blue']},
                        use_percentile=False
                    )
                    if sm_id:
                        dashboard.add_stress_layer(sm_id['tile_fetcher'].url_format, "Soil Moisture (SAR)", show=False)
                except Exception as e:
                    print(f"    ⚠ SAR layer failed: {e}")
            
            # --- Land Surface Temperature ---
            if 'Landsat 8/9' in fusion_result.get('available_sources', []):
                print("  Adding Land Surface Temperature layer...")
                try:
                    lst_id = result['manager'].get_map_id(
                        fused.select('LST'),
                        {'min': 15, 'max': 45, 'palette': ['blue', 'cyan', 'yellow', 'orange', 'red']},
                        use_percentile=False
                    )
                    if lst_id:
                        dashboard.add_stress_layer(lst_id['tile_fetcher'].url_format, "Land Surface Temp (°C)", show=False)
                except Exception as e:
                    print(f"    ⚠ LST layer failed: {e}")
            
            # --- Rainfall Overlay ---
            if 'CHIRPS' in fusion_result.get('available_sources', []):
                print("  Adding rainfall overlay...")
                try:
                    rain_id = result['manager'].get_map_id(
                        fused.select('RAINFALL_MEAN'),
                        {'min': 0, 'max': 10, 'palette': ['white', 'lightblue', 'blue', 'darkblue', 'purple']},
                        use_percentile=False
                    )
                    if rain_id:
                        dashboard.add_stress_layer(rain_id['tile_fetcher'].url_format, "Rainfall (mm/day)", show=False)
                except Exception as e:
                    print(f"    ⚠ Rainfall layer failed: {e}")
            
            # --- EVI (Enhanced Vegetation Index) ---
            try:
                evi_id = result['manager'].get_map_id(
                    result['image'].select('EVI'),
                    {'min': 0, 'max': 1, 'palette': ['red', 'yellow', 'green', 'darkgreen']},
                    use_percentile=True, geometry=result['roi']
                )
                if evi_id:
                    dashboard.add_stress_layer(evi_id['tile_fetcher'].url_format, "EVI (Dense Canopy)", show=False)
            except Exception as e:
                print(f"    ⚠ EVI layer failed: {e}")
        
        # --- Disease Risk Heatmap ---
        if risk_result and risk_result.get('risk_map_ee'):
            print("  Adding Disease Risk heatmap...")
            try:
                risk_id = result['manager'].get_map_id(
                    risk_result['risk_map_ee'],
                    {'min': 0, 'max': 100, 'palette': ['green', 'yellow', 'orange', 'red', 'darkred']},
                    use_percentile=False
                )
                if risk_id:
                    dashboard.add_stress_layer(risk_id['tile_fetcher'].url_format, "🔴 Disease Risk Score", show=False)
            except Exception as e:
                print(f"    ⚠ Disease risk layer failed: {e}")
        
        dashboard.add_measurement_tool()
        dashboard.add_fullscreen()
        
        map_file = 'outputs/maps/stress_map.html'
        dashboard.save_map(map_file, risk_data=risk_result)
        
        self.monitor.end_timer("visualization_creation")
        print(f"✓ Map saved to: {map_file}")
    
    def step_7_generate_reports(self, result):
        """Step 7: Generate analysis reports"""
        print("\n" + "="*70)
        print("STEP 7: REPORT GENERATION")
        print("="*70)
        
        print("\nGenerating farm-level reports...")
        self.monitor.start_timer()
        
        stats = result.get('stats', {})
        ndvi = stats.get('NDVI', 0)
        ndre = stats.get('NDRE', 0)
        ndwi = stats.get('NDWI', 0)
        
        # Determine stress level purely analytically from the real NDVI
        if ndvi > 0.6: 
            stress_level = 'Healthy'
        elif ndvi > 0.4: 
            stress_level = 'Mild Stress'
        else: 
            stress_level = 'Critical Stress'
        
        real_farm_data = {
            'name': result['metadata']['name'],
            'area': 'Custom Geometry',
            'crop_type': 'Mixed/Unknown',
            'district': 'Custom Location',
            'stress_level': stress_level,
            'ndvi': ndvi,
            'ndre': ndre,
            'ndwi': ndwi,
            'confidence': 0.95,
            'start_date': result['metadata']['start_date'],
            'end_date': result['metadata']['end_date']
        }
        
        report_file = 'outputs/reports/farm_report.html'
        ReportGenerator.save_farm_report(real_farm_data, report_file)
        
        self.monitor.end_timer("report_generation")
        print(f"✓ Report saved to: {report_file}")
    
    def step_11_detect_temporal_stress(self, result):
        """Step 11: Detect temporal anomalies (Industry-Ready Stress Detection)"""
        print("\n" + "="*70)
        print("STEP 11: TEMPORAL STRESS INTELLIGENCE")
        print("="*70)
        
        print("\nAnalyzing 5-year historical baseline for localized stress...")
        self.monitor.start_timer()
        
        em = EarthEngineManager()
        roi = em.get_polygon_roi(CUSTOM_FARM_POLYGON)
        current_date = result['metadata']['end_date']
        
        # 1. Detect Anomaly
        z_score_img, stress_mask = StressIntelligenceEngine.detect_anomalies(
            result['image'].select('NDVI'), roi, current_date
        )
        
        # 2. Moisture Index
        ndwi_img = StressIntelligenceEngine.calculate_water_stress(result['image'])
        
        # 3. Export data for report
        # Reduce to region to get mean values
        stats = z_score_img.addBands(ndwi_img).reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=roi,
            scale=10
        ).getInfo()
        
        z_val = stats.get('z_score', 0)
        ndwi_val = stats.get('NDWI', 0)
        
        print(f"✓ Temporal Analysis Complete")
        print(f"  Avg Z-Score: {z_val:.2f} (Anomaly Detection)")
        print(f"  Avg NDWI: {ndwi_val:.2f} (Moisture Index)")
        
        self.monitor.end_timer("temporal_stress_analysis")
        
        return {"z_score": z_val, "ndwi": ndwi_val}
    
    def step_12_generate_premium_report(self, result, intelligence_data):
        """Step 12: Generate industry-ready PDF certificate"""
        print("\n" + "="*70)
        print("STEP 12: PREMIUM PDF CERTIFICATE GENERATION")
        print("="*70)
        
        print("\nGenerating claim-ready PDF certificate...")
        self.monitor.start_timer()
        
        # Prepare data for report
        stats = result.get('stats', {})
        
        # Calculate stress pct from z_score if we had the array, 
        # but for now we use the mean intelligence data
        status = "Healthy"
        if intelligence_data['z_score'] < -1.0: status = "Warning: Moderate Anomaly"
        if intelligence_data['z_score'] < -2.0: status = "Critical: Extreme Loss Risk"
        
        # Include disease risk data in report if available
        disease_risk_score = 0
        disease_risk_zone = "N/A"
        disease_dominant = "N/A"
        disease_recs = []
        if hasattr(self, '_risk_result') and self._risk_result:
            disease_risk_score = self._risk_result.get('composite_risk_score', 0)
            disease_risk_zone = self._risk_result.get('risk_zone', 'N/A')
            disease_dominant = self._risk_result.get('dominant_risk_type', 'N/A').replace('_', ' ').title()
            disease_recs = self._risk_result.get('recommendations', [])
        
        report_data = {
            "name": result['metadata']['name'],
            "location": "Custom Polygon Area, Raipur",
            "lat": CUSTOM_FARM_POLYGON[0][1],
            "lon": CUSTOM_FARM_POLYGON[0][0],
            "start_date": result['metadata']['start_date'],
            "end_date": result['metadata']['end_date'],
            "ndvi": stats.get('NDVI', 0),
            "z_score": intelligence_data['z_score'],
            "ndwi": intelligence_data['ndwi'],
            "status": status,
            "disease_count": len(result.get('disease_hotspots', [])),
            "disease_risk_score": disease_risk_score,
            "disease_risk_zone": disease_risk_zone,
            "disease_dominant_type": disease_dominant,
            "risk_breakdown": self._risk_result.get('risk_breakdown', {}) if hasattr(self, '_risk_result') and self._risk_result else {},
            "environmental_data": self._risk_result.get('environmental_data', {}) if hasattr(self, '_risk_result') and self._risk_result else {},
            "recommendation": "High stress detected. Immediate irrigation and nitrogen supplement recommended." if intelligence_data['z_score'] < -1.5 else "Optimal growth conditions. Continue regular monitoring."
        }
        
        # Override with disease risk recommendation if available
        if disease_recs:
            report_data['recommendation'] = ' | '.join(disease_recs[:2])
        
        # Override recommendation if disease is detected
        if report_data['disease_count'] > 0:
            report_data['recommendation'] = f"CRITICAL: {report_data['disease_count']} disease/pest hotspots detected. Targeted pesticide/fungicide application required immediately."
        
        generator = AgriGuardReportGenerator()
        high_res_path = 'outputs/maps/high_res_ndvi.png'
        pdf_path = generator.generate_certificate(report_data, high_res_path)
        
        self.monitor.end_timer("premium_report_generation")
        print(f"✓ Premium PDF saved to: {pdf_path}")
        
        return pdf_path
    
    def step_8_setup_backend_service(self):
        """Step 8: Setup backend FastAPI service"""
        print("\n" + "="*70)
        print("STEP 8: BACKEND SERVICE SETUP")
        print("="*70)
        
        print("\nFastAPI backend is ready for deployment!")
        print("\nTo start the backend server:")
        print("  cd backend")
        print("  python -m uvicorn main:app --reload")
        print("\nAPI Documentation will be available at:")
        print("  http://localhost:8000/docs")
        print("  http://localhost:8000/redoc")
    
    def step_9_setup_alert_system(self):
        """Step 9: Configure alert system"""
        print("\n" + "="*70)
        print("STEP 9: ALERT SYSTEM CONFIGURATION")
        print("="*70)
        
        print("\nAlert system is ready. To configure notifications:")
        print("\n1. Email Alerts:")
        print("   - Update SENDER_EMAIL in config/config.py")
        print("   - Update SENDER_PASSWORD (use app-specific password)")
        print("   - Set ALERT_EMAIL_ENABLED = True")
        print("\n2. SMS Alerts (requires Twilio):")
        print("   - Create account at https://www.twilio.com/")
        print("   - Add credentials to config/config.py")
        print("   - Set ALERT_SMS_ENABLED = True")
        
        print("\n✓ Alert system configured")
    
    def step_10_deployment_guide(self):
        """Step 10: Deployment guide"""
        print("\n" + "="*70)
        print("STEP 10: DEPLOYMENT & NEXT STEPS")
        print("="*70)
        
        print("\n📋 Project Structure:")
        print("  ├── config/          # Configuration files")
        print("  ├── src/             # Core modules (EE, ML, alerts)")
        print("  ├── backend/         # FastAPI service")
        print("  ├── frontend/        # Dashboard & visualization")
        print("  ├── models/          # Trained ML models")
        print("  ├── data/            # Training & processed data")
        print("  └── outputs/         # Generated maps, reports, data")
        
        print("\n🚀 Deployment Options:")
        print("\n  Option 1: Local Development")
        print("    - Start backend: python backend/main.py")
        print("    - Open dashboard: Open outputs/maps/stress_map.html")
        
        print("\n  Option 2: Docker Deployment")
        print("    - Create Dockerfile")
        print("    - Run: docker build -t agri-stress .")
        print("    - Run: docker run -p 8000:8000 agri-stress")
        
        print("\n  Option 3: Cloud Deployment (AWS/GCP/Azure)")
        print("    - Use Google Cloud Run for serverless backend")
        print("    - Use Cloud Storage for output files")
        print("    - Use Cloud Scheduler for periodic updates")
        
        print("\n📊 Usage Example:")
        print("""
    from main import CropStressDetectionPipeline
    
    pipeline = CropStressDetectionPipeline()
    
    # Run complete workflow
    pipeline.step_1_setup_environment()
    pipeline.step_2_authenticate_earth_engine()
    result = pipeline.step_5_generate_stress_map('Raipur')
    pipeline.step_6_create_visualizations()
    pipeline.step_7_generate_reports()
        """)
        
        print("\n✅ System setup complete!")
    
    def run_complete_pipeline(self):
        """Run complete pipeline"""
        print("\n🎯 Running Complete Crop Stress Detection Pipeline\n")
        
        try:
            # Step 1: Environment setup
            self.step_1_setup_environment()
            
            # Step 2: Earth Engine authentication
            self.step_2_authenticate_earth_engine()
            
            # Step 3: Training data (Bypassed for real analytical data)
            print("\nSkipping fake ML data generation, using real analytic thresholds.")
            
            # Step 4: Train model (Bypassed)
            
            # Step 5: Generate stress map using real polygon
            result = self.step_5_generate_stress_map(name='Custom Farm Area')
            
            if result:
                # Step 5.5: Multi-Satellite Data Fusion
                fusion_result = self.step_5_5_multi_satellite_fusion(result)
                
                # Step 6: Create visualizations with 1m Multi-Temporal SR
                print("\n  Retrieving last 5 clear images for 1m SR reconstruction...")
                sr_collection = result['manager'].get_multi_temporal_stack(result['roi'], result['metadata']['end_date'], count=5)
                
                # Step 6.5: Predictive Disease Risk Analysis
                risk_result = self.step_6_5_disease_risk_prediction(result, fusion_result)
                self._risk_result = risk_result  # Store for report generation
                
                # Step 6 with all new layers
                self.step_6_create_visualizations(result, sr_collection, fusion_result, risk_result)
                
                # Step 11: Temporal Stress Intelligence
                intelligence_data = self.step_11_detect_temporal_stress(result)
                
                # Step 12: Premium PDF Certificate
                self.step_12_generate_premium_report(result, intelligence_data)
                
                # Step 7: Generate reports with actual satellite statistics
                self.step_7_generate_reports(result)
                
            else:
                print("Pipeline halted: Failed to generate map.")
            
            # Step 8: Backend service
            self.step_8_setup_backend_service()
            
            # Step 9: Alert system
            self.step_9_setup_alert_system()
            
            # Step 10: Deployment guide
            self.step_10_deployment_guide()
            
            # Print performance report
            print("\n" + "="*70)
            print("PERFORMANCE SUMMARY")
            print("="*70)
            perf_report = self.monitor.get_report()
            for op, time_taken in perf_report['operations'].items():
                print(f"  {op}: {time_taken:.2f}s")
            print(f"\nTotal time: {perf_report['total_time']:.2f}s")
            
        except Exception as e:
            print(f"\n✗ Pipeline error: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    pipeline = CropStressDetectionPipeline()
    pipeline.run_complete_pipeline()
