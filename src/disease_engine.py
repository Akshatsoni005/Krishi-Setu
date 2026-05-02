"""
Predictive Disease Risk Scoring Engine (v2)

Replaces the reactive blob-detection approach with a multi-factor
disease risk model that combines:
  1. Environmental signals (temperature, humidity, rainfall)
  2. Spectral anomalies (CIRE, NDRE, NDVI divergence)
  3. SAR structural indicators (canopy damage from VV/VH ratio)

The engine produces per-pixel disease risk scores (0-100) and classifies
the most likely stress type: fungal, root_rot, heat_stress, or pest/nutrient.
"""

import numpy as np
import scipy.ndimage
from skimage.feature import blob_log
import sys
sys.path.insert(0, '../config')
from config import DISEASE_RISK_THRESHOLDS, RISK_ZONES


class DiseaseDetectionEngine:
    """
    Advanced spatial analyzer for early disease and pest detection.
    Identifies localized patterns that indicate non-abiotic stress.
    """
    
    @staticmethod
    def detect_disease_hotspots(ndvi_sr, ndwi_sr):
        """
        Detects disease blobs using Laplacian of Gaussian (LoG).
        Differentiates from drought by checking moisture levels.
        
        (Retained for backward compatibility — spatial blob detection
        on the super-resolution arrays)
        """
        print("  Running Spatial Disease Pattern Analysis...")
        
        # 1. Invert NDVI to find 'low health' spots
        ndvi_range = ndvi_sr.max() - ndvi_sr.min()
        if ndvi_range == 0:
            return []
        inverted_ndvi = 1.0 - (ndvi_sr - ndvi_sr.min()) / ndvi_range
        
        # 2. Detect blobs (hotspots of localized stress)
        # min_sigma=1 (small spots), max_sigma=10 (larger clusters)
        blobs = blob_log(inverted_ndvi, min_sigma=2, max_sigma=15, num_sigma=10, threshold=.05)
        
        # 3. Filter blobs by Moisture (NDWI)
        # If the spot is stressed but moisture is HIGH, it's likely disease/pests (not drought)
        disease_candidates = []
        for i in range(len(blobs)):
            blob = blobs[i]
            y, x, sigma = blob[0], blob[1], blob[2]
            y, x = int(y), int(x)
            
            # Sample moisture in the blob center
            # Ensure within bounds
            if 0 <= y < ndwi_sr.shape[0] and 0 <= x < ndwi_sr.shape[1]:
                moisture = ndwi_sr[y, x]
                # High moisture + Low Health = High Disease Probability
                if moisture > 0.1:  # Threshold for 'not dry'
                    disease_candidates.append({
                        'y': y, 'x': x, 'radius': sigma * np.sqrt(2),
                        'probability': 0.85, # Logic-based prob
                        'type': 'Fungal/Pest Potential'
                    })
        
        print(f"  ✓ Identified {len(disease_candidates)} potential disease/pest hotspots")
        return disease_candidates

    @staticmethod
    def generate_disease_overlay(ndvi_sr, disease_candidates):
        """
        Generates a visual mask highlighting the hotspots.
        """
        mask = np.zeros_like(ndvi_sr)
        for cand in disease_candidates:
            y, x = cand['y'], cand['x']
            r = int(cand['radius'])
            # Create a simple circle mask
            yy, xx = np.ogrid[:mask.shape[0], :mask.shape[1]]
            dist_from_center = np.sqrt((yy - y)**2 + (xx - x)**2)
            mask[dist_from_center <= r] = 1.0
            
        return mask

    # ========================================================================
    # NEW: Predictive Disease Risk Scoring System
    # ========================================================================

    @staticmethod
    def calculate_fungal_risk(temperature, humidity, rainfall_7d, cire_current, cire_baseline):
        """
        Calculate fungal disease risk based on environmental conditions.
        
        Science: Fungal pathogens (blight, rust, powdery mildew) require:
          - Sustained high humidity (>80%) for spore germination
          - Warm temperatures (18-30°C) for mycelial growth
          - Wet leaf surfaces from recent rainfall
          - Declining chlorophyll (CIRE drop) as early tissue infection signal
        
        Args:
            temperature: float — Mean air temperature (°C)
            humidity: float — Relative humidity (%)
            rainfall_7d: float — 7-day cumulative rainfall (mm)
            cire_current: float — Current Chlorophyll Index Red-Edge
            cire_baseline: float — Historical CIRE baseline
        
        Returns:
            float — Risk score 0-100
        """
        thresholds = DISEASE_RISK_THRESHOLDS['fungal']
        risk = 0
        
        # Temperature in fungal growth range (18-30°C)
        if thresholds['temp_min'] <= temperature <= thresholds['temp_max']:
            # Peak risk at ~24°C (optimal for most pathogens)
            temp_distance = abs(temperature - 24) / 12  # normalized
            risk += 30 * (1 - temp_distance)
        
        # High humidity
        if humidity > thresholds['humidity_min']:
            excess = (humidity - thresholds['humidity_min']) / 20  # normalized (80-100%)
            risk += 30 * min(excess, 1.0)
        elif humidity > 65:
            risk += 10  # moderate humidity still contributes
        
        # Recent rainfall (wet canopy)
        if rainfall_7d > 20:
            rain_factor = min(rainfall_7d / 60, 1.0)  # normalized
            risk += 20 * rain_factor
        
        # Chlorophyll loss (CIRE decline from baseline)
        if cire_baseline > 0:
            cire_drop = ((cire_baseline - cire_current) / cire_baseline) * 100
            if cire_drop > thresholds['cire_drop_pct']:
                risk += 20 * min(cire_drop / 30, 1.0)
        
        return min(risk, 100)

    @staticmethod
    def calculate_root_rot_risk(rainfall_7d, rainfall_14d, soil_moisture, ndwi):
        """
        Calculate root rot / waterlogging risk.
        
        Science: Root rot pathogens (Pythium, Phytophthora) thrive when:
          - Soil is waterlogged (excess rainfall, poor drainage)
          - SAR VV backscatter shows saturated soil
          - High NDWI indicates standing water
        """
        thresholds = DISEASE_RISK_THRESHOLDS['root_rot']
        risk = 0
        
        # Excessive 7-day rainfall
        if rainfall_7d > thresholds['rainfall_7d_mm']:
            excess = (rainfall_7d - thresholds['rainfall_7d_mm']) / 50
            risk += 35 * min(excess, 1.0)
        elif rainfall_7d > 30:
            risk += 15
        
        # 14-day cumulative (sustained waterlogging)
        if rainfall_14d > thresholds['rainfall_7d_mm'] * 1.5:
            risk += 20
        
        # SAR soil moisture (high VV = wet soil)
        if soil_moisture is not None and soil_moisture > thresholds['soil_moisture_high']:
            risk += 25
        
        # High NDWI (water presence on surface)
        if ndwi > thresholds['ndwi_waterlog']:
            risk += 20
        
        return min(risk, 100)

    @staticmethod
    def calculate_heat_stress_risk(temp_max, soil_moisture, ndwi, ndvi):
        """
        Calculate heat/drought stress risk.
        
        Science: Heat stress causes:
          - Stomatal closure → reduced transpiration → leaf wilting
          - Protein denaturation above 35°C
          - Accelerated soil moisture depletion
        """
        thresholds = DISEASE_RISK_THRESHOLDS['heat_stress']
        risk = 0
        
        # Extreme high temperature
        if temp_max > thresholds['temp_critical']:
            excess = (temp_max - thresholds['temp_critical']) / 10
            risk += 40 * min(excess, 1.0)
        elif temp_max > 32:
            risk += 15
        
        # Dry soil (low VV backscatter)
        if soil_moisture is not None and soil_moisture < thresholds['soil_moisture_low']:
            risk += 30
        
        # Low moisture content in vegetation
        if ndwi < thresholds['ndwi_drought']:
            risk += 20
        
        # Low NDVI confirms visible stress
        if ndvi < 0.4:
            risk += 10
        
        return min(risk, 100)

    @staticmethod
    def calculate_pest_nutrient_risk(ndre_current, ndre_baseline, ndvi, sar_vvvh=None):
        """
        Calculate pest/nutrient deficiency risk.
        
        Science: Pest damage and nutrient deficiency cause:
          - Chlorophyll degradation (NDRE drops before NDVI)
          - Divergence between NDVI and NDRE (canopy looks green but is sick)
          - SAR VV/VH ratio changes when canopy structure is physically damaged
        """
        thresholds = DISEASE_RISK_THRESHOLDS['pest_nutrient']
        risk = 0
        
        # NDRE decline from baseline (early chlorophyll loss)
        if ndre_baseline > 0:
            ndre_drop = ((ndre_baseline - ndre_current) / ndre_baseline) * 100
            if ndre_drop > thresholds['ndre_drop_pct']:
                risk += 35 * min(ndre_drop / 40, 1.0)
        
        # NDVI-NDRE divergence (NDVI stable, NDRE dropping = early internal damage)
        divergence = ndvi - ndre_current
        if divergence > thresholds['ndvi_ndre_divergence']:
            risk += 30 * min(divergence / 0.3, 1.0)
        
        # SAR canopy damage indicator
        if sar_vvvh is not None:
            if sar_vvvh > thresholds['sar_vvvh_change']:
                risk += 20
        
        # Very low NDRE regardless of baseline
        if ndre_current < 0.25:
            risk += 15
        
        return min(risk, 100)

    @staticmethod
    def compute_composite_risk(fused_stats, baseline_stats=None):
        """
        Master method: Compute composite disease risk from all factors.
        
        Takes the fused statistics (mean values from all satellite + weather
        sources) and produces a comprehensive risk assessment.
        
        Args:
            fused_stats: dict — Mean band values from the fused composite
            baseline_stats: dict — Optional historical baseline values
        
        Returns:
            dict with:
                'composite_risk_score': int (0-100)
                'risk_zone': str — low/moderate/high/critical
                'dominant_risk_type': str — fungal/root_rot/heat_stress/pest_nutrient
                'risk_breakdown': dict — Individual risk scores per category
                'risk_factors': list — Human-readable risk factor descriptions
                'recommendations': list — Actionable recommendations for farmers
        """
        print("  Computing multi-factor disease risk scores...")
        
        # Extract values from fused stats (with safe defaults)
        temp = fused_stats.get('TEMPERATURE', 25)
        temp_max = fused_stats.get('TEMP_MAX', temp)
        humidity = fused_stats.get('HUMIDITY', 60)
        rainfall_7d = fused_stats.get('RAINFALL_7D', 10)
        rainfall_14d = fused_stats.get('RAINFALL_14D', 20)
        soil_moisture = fused_stats.get('SOIL_MOISTURE_PROXY', None)
        ndvi = fused_stats.get('NDVI', 0.5)
        ndre = fused_stats.get('NDRE', 0.4)
        ndwi = fused_stats.get('NDWI', 0.2)
        cire = fused_stats.get('CIRE', 2.0)
        sar_vvvh = fused_stats.get('VV_VH_RATIO', None)
        
        # Baseline values (use defaults if not provided)
        if baseline_stats:
            ndre_baseline = baseline_stats.get('NDRE', ndre * 1.1)
            cire_baseline = baseline_stats.get('CIRE', cire * 1.1)
        else:
            # Assume current is slightly below a healthy baseline
            ndre_baseline = max(ndre * 1.15, 0.45)
            cire_baseline = max(cire * 1.15, 2.5)
        
        # Calculate individual risk scores
        fungal_risk = DiseaseDetectionEngine.calculate_fungal_risk(
            temp, humidity, rainfall_7d, cire, cire_baseline
        )
        
        root_rot_risk = DiseaseDetectionEngine.calculate_root_rot_risk(
            rainfall_7d, rainfall_14d, soil_moisture, ndwi
        )
        
        heat_risk = DiseaseDetectionEngine.calculate_heat_stress_risk(
            temp_max, soil_moisture, ndwi, ndvi
        )
        
        pest_risk = DiseaseDetectionEngine.calculate_pest_nutrient_risk(
            ndre, ndre_baseline, ndvi, sar_vvvh
        )
        
        risk_breakdown = {
            'fungal': round(fungal_risk, 1),
            'root_rot': round(root_rot_risk, 1),
            'heat_stress': round(heat_risk, 1),
            'pest_nutrient': round(pest_risk, 1),
        }
        
        # Composite = weighted max (dominant threat drives the score)
        # We use 70% dominant + 30% mean to capture multi-threat scenarios
        max_risk = max(risk_breakdown.values())
        mean_risk = sum(risk_breakdown.values()) / len(risk_breakdown)
        composite_score = int(0.7 * max_risk + 0.3 * mean_risk)
        composite_score = min(composite_score, 100)
        
        # Determine dominant risk type
        dominant_type = max(risk_breakdown, key=risk_breakdown.get)
        
        # Determine risk zone
        risk_zone = 'low'
        for zone, (low, high) in RISK_ZONES.items():
            if low <= composite_score < high:
                risk_zone = zone
                break
        if composite_score >= 75:
            risk_zone = 'critical'
        
        # Generate human-readable risk factors
        risk_factors = []
        if temp > 30:
            risk_factors.append(f"High temperature ({temp:.1f}°C) accelerates pathogen activity")
        if humidity > 75:
            risk_factors.append(f"Elevated humidity ({humidity:.0f}%) creates favorable conditions for fungal growth")
        if rainfall_7d > 30:
            risk_factors.append(f"Heavy recent rainfall ({rainfall_7d:.0f}mm/7d) increases waterlogging risk")
        if ndre < 0.35:
            risk_factors.append(f"Low NDRE ({ndre:.3f}) indicates chlorophyll degradation — early stress signal")
        if ndvi < 0.5:
            risk_factors.append(f"Below-average NDVI ({ndvi:.3f}) shows visible vegetation stress")
        if soil_moisture is not None and soil_moisture > -10:
            risk_factors.append(f"SAR indicates elevated soil moisture — potential waterlogging")
        if sar_vvvh is not None and sar_vvvh > 8:
            risk_factors.append(f"SAR canopy structure anomaly detected — possible physical damage")
        
        if not risk_factors:
            risk_factors.append("All environmental parameters within normal ranges")
        
        # Generate recommendations
        recommendations = DiseaseDetectionEngine._generate_recommendations(
            dominant_type, composite_score, risk_breakdown, fused_stats
        )
        
        print(f"  ✓ Composite Risk Score: {composite_score}/100 ({risk_zone.upper()})")
        print(f"    Dominant threat: {dominant_type.replace('_', ' ').title()}")
        print(f"    Breakdown: {risk_breakdown}")
        
        return {
            'composite_risk_score': composite_score,
            'risk_zone': risk_zone,
            'dominant_risk_type': dominant_type,
            'risk_breakdown': risk_breakdown,
            'risk_factors': risk_factors,
            'recommendations': recommendations,
            'environmental_data': {
                'temperature': round(temp, 1),
                'humidity': round(humidity, 1),
                'rainfall_7d': round(rainfall_7d, 1),
                'rainfall_14d': round(rainfall_14d, 1),
                'soil_moisture_sar': round(soil_moisture, 2) if soil_moisture else None,
            }
        }

    @staticmethod
    def _generate_recommendations(dominant_type, score, breakdown, stats):
        """
        Generate actionable farmer recommendations based on risk analysis.
        """
        recs = []
        
        if score < 25:
            recs.append("✅ Crop health is good. Continue standard monitoring schedule.")
            return recs
        
        if dominant_type == 'fungal':
            recs.append("🍄 FUNGAL RISK DETECTED: Apply preventive fungicide (e.g., Mancozeb/Copper oxychloride)")
            recs.append("Ensure adequate plant spacing for air circulation")
            if stats.get('HUMIDITY', 0) > 80:
                recs.append("Reduce overhead irrigation — switch to drip irrigation to lower leaf wetness")
        
        elif dominant_type == 'root_rot':
            recs.append("💧 WATERLOGGING RISK: Improve field drainage immediately")
            recs.append("Apply Trichoderma-based bio-fungicide to protect roots")
            if stats.get('RAINFALL_7D', 0) > 60:
                recs.append("Consider raised bed planting for future seasons to avoid standing water")
        
        elif dominant_type == 'heat_stress':
            recs.append("🌡️ HEAT STRESS ALERT: Increase irrigation frequency — apply water during early morning")
            recs.append("Apply mulch (5-7cm straw) to reduce soil temperature and retain moisture")
            if stats.get('TEMP_MAX', 0) > 38:
                recs.append("CRITICAL: Consider temporary shade nets for high-value crops")
        
        elif dominant_type == 'pest_nutrient':
            recs.append("🐛 PEST/NUTRIENT DEFICIENCY: Conduct field scouting within 48 hours")
            recs.append("Check for visible insect damage, egg masses, or discoloration patterns")
            if stats.get('NDRE', 1) < 0.3:
                recs.append("Apply foliar nitrogen spray (2% urea) to address potential nitrogen deficiency")
            recs.append("If pest damage confirmed, apply targeted pesticide based on identified species")
        
        # Cross-cutting recommendations for moderate-to-high risk
        if score > 50:
            recs.append("⚠️ Schedule ground-truthing visit within 3 days to verify satellite observations")
            recs.append("Consider taking soil and leaf tissue samples for laboratory analysis")
        
        return recs

    @staticmethod
    def compute_risk_map_ee(fused_image, roi):
        """
        Compute a per-pixel disease risk map using Earth Engine server-side computation.
        
        This creates a risk score band that can be visualized as a heatmap layer on the map.
        Uses simplified thresholds for server-side computation.
        
        Args:
            fused_image: ee.Image — The fused multi-band composite
            roi: ee.Geometry — Region of interest
        
        Returns:
            ee.Image with band 'DISEASE_RISK' (0-100 scale)
        """
        import ee
        
        risk = ee.Image.constant(0).rename('DISEASE_RISK').toFloat()
        
        # --- Fungal Risk Component (temperature + humidity + rainfall) ---
        try:
            available_bands = fused_image.bandNames()
            
            # Check for Temperature
            temp_risk = ee.Image.constant(0)
            if available_bands.contains('TEMPERATURE').getInfo():
                temp = fused_image.select('TEMPERATURE')
                temp_risk = temp.subtract(18).divide(12).clamp(0, 1).multiply(
                    temp.lte(30).And(temp.gte(18))
                ).multiply(25)
            
            # Check for Humidity
            humid_risk = ee.Image.constant(0)
            if available_bands.contains('HUMIDITY').getInfo():
                humidity = fused_image.select('HUMIDITY')
                humid_risk = humidity.subtract(65).divide(35).clamp(0, 1).multiply(25)
            
            # Check for Rainfall (7D or Mean)
            rain_risk = ee.Image.constant(0)
            if available_bands.contains('RAINFALL_7D').getInfo():
                rain_risk = fused_image.select('RAINFALL_7D').divide(60).clamp(0, 1).multiply(15)
            elif available_bands.contains('RAINFALL_MEAN').getInfo():
                rain_risk = fused_image.select('RAINFALL_MEAN').multiply(7).divide(60).clamp(0, 1).multiply(15)
            
            risk = risk.add(temp_risk).add(humid_risk).add(rain_risk)
        except Exception as e:
            print(f"    ⚠ Weather-based risk skipped: {e}")
        
        # --- Spectral Stress Component (NDVI + NDRE) ---
        try:
            ndvi = fused_image.select('NDVI')
            ndre = fused_image.select('NDRE')
            
            # Low NDVI → up to 15 points (inverted: low NDVI = high risk)
            ndvi_risk = ee.Image.constant(1).subtract(ndvi).clamp(0, 1).multiply(15)
            
            # Low NDRE → up to 10 points
            ndre_risk = ee.Image.constant(1).subtract(ndre.multiply(2)).clamp(0, 1).multiply(10)
            
            # NDVI-NDRE divergence → up to 10 points
            divergence_risk = ndvi.subtract(ndre).clamp(0, 0.5).divide(0.5).multiply(10)
            
            risk = risk.add(ndvi_risk).add(ndre_risk).add(divergence_risk)
        except Exception:
            pass
        
        # Clamp to 0-100
        risk = risk.clamp(0, 100)
        
        return risk.rename('DISEASE_RISK')
