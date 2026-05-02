"""
FastAPI Backend Service for Crop Stress Detection System
Provides RESTful API for stress map generation and visualization
"""

from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import ee
import sys
import os
from datetime import datetime, timedelta
from typing import Optional
import asyncio
import joblib
import pandas as pd
import numpy as np
from pydantic import BaseModel
# Add project root to path for imports
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(BASE_DIR, '../config')))
sys.path.insert(0, os.path.abspath(os.path.join(BASE_DIR, '../src')))

from config import GCP_PROJECT_ID, BACKEND_HOST, BACKEND_PORT, DEBUG_MODE
from earth_engine_manager import EarthEngineManager, generate_stress_map
from ml_classifier import CropStressClassifier
from alert_system import AlertSystem
from stress_analysis import StressIntelligenceEngine
from super_resolution import SuperResolutionEngine
from report_generator_v2 import AgriGuardReportGenerator
from data_fusion import DataFusionEngine
from disease_engine import DiseaseDetectionEngine


# ============================================================================
# Pydantic Models
# ============================================================================

class StressMapRequest(BaseModel):
    """Request model for stress map generation"""
    district: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    max_cloud_cover: Optional[int] = 10
    polygon: Optional[list] = None  # List of [lon, lat] coordinates


class AlertRequest(BaseModel):
    """Request model for sending alerts"""
    farm_name: str
    district: str
    email: Optional[str] = None
    phone: Optional[str] = None
    ndvi_value: float
    ndre_value: float
    ndwi_value: Optional[float] = None


class PredictionRequest(BaseModel):
    """Request model for ML prediction"""
    ndvi: float
    ndre: float
    ndwi: float
    ndmi: float


# ============================================================================
# FastAPI Application Setup
# ============================================================================

app = FastAPI(
    title="Crop Stress Detection API",
    description="API for monitoring and predicting crop stress using satellite imagery",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
earth_engine_manager = None
classifier = None
alert_system = AlertSystem()
request_cache = {}

# Serve static files (Frontend)
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, '../frontend'))
OUTPUTS_DIR = os.path.abspath(os.path.join(BASE_DIR, '../outputs'))

app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
app.mount("/outputs", StaticFiles(directory=OUTPUTS_DIR), name="outputs")

@app.get("/")
async def get_index():
    """Serve the main landing page at root"""
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

@app.get("/dashboard")
async def get_dashboard():
    """Redirect or serve dashboard"""
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


# ============================================================================
# Initialization and Health Checks
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global earth_engine_manager, classifier
    
    try:
        # Initialize Earth Engine
        earth_engine_manager = EarthEngineManager(GCP_PROJECT_ID)
        print("✓ Earth Engine initialized")
    except Exception as e:
        print(f"✗ Failed to initialize Earth Engine: {e}")
        print("Note: Some endpoints will not work without GCP authentication")
    
    try:
        # Load pre-trained model
        model_path = os.path.abspath(os.path.join(BASE_DIR, '../models/stress_classifier.pkl'))
        if os.path.exists(model_path):
            classifier = CropStressClassifier(model_path)
            print("✓ ML model loaded")
        else:
            print("⚠ ML model not found, will generate on-the-fly predictions")
    except Exception as e:
        print(f"✗ Failed to load ML model: {e}")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "services": {
            "earth_engine": "ready" if earth_engine_manager else "not_initialized",
            "ml_model": "ready" if classifier else "not_ready",
            "alert_system": "ready"
        }
    }


# ============================================================================
# Earth Engine and Stress Map Endpoints
# ============================================================================

@app.get("/api/v1/stress-map/{district}")
async def get_stress_map(
    district: str,
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    max_cloud_cover: Optional[int] = Query(10)
):
    """
    Generate stress map for a district
    
    Args:
        district: District name (e.g., "Raipur")
        start_date: Start date (YYYY-MM-DD), default: 30 days ago
        end_date: End date (YYYY-MM-DD), default: today
        max_cloud_cover: Maximum cloud cover percentage (0-100)
        
    Returns:
        JSON with tile URL and metadata
    """
    if earth_engine_manager is None:
        raise HTTPException(
            status_code=503,
            detail="Earth Engine not initialized. Ensure GCP credentials are configured."
        )
    
    try:
        # Set default dates if not provided
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        
        # Check cache
        cache_key = f"{district}_{start_date}_{end_date}"
        if cache_key in request_cache:
            return request_cache[cache_key]
        
        # Generate stress map
        result = generate_stress_map(district, start_date, end_date)
        
        if result is None:
            raise HTTPException(
                status_code=404,
                detail=f"No data found for district: {district}"
            )
        
        # Get visualization
        map_id_dict = earth_engine_manager.get_map_id(result['image'])
        
        response = {
            "status": "success",
            "district": district,
            "start_date": start_date,
            "end_date": end_date,
            "tile_url": map_id_dict['tile_fetcher'].url_format,
            "map_id": map_id_dict.get('mapid', ''),
            "token": map_id_dict.get('token', ''),
            "timestamp": datetime.now().isoformat()
        }
        
        # Cache the result
        request_cache[cache_key] = response
        
        return response
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error generating stress map: {str(e)}"
        )

@app.post("/api/v1/analyze-plot")
async def analyze_plot(request: StressMapRequest):
    """
    Advanced analysis for a specific plot/polygon.
    Triggers SR Engine, Temporal Intelligence, and PDF Generation.
    """
    if earth_engine_manager is None:
        raise HTTPException(status_code=503, detail="Earth Engine not available")
    
    try:
        # 1. Setup ROI
        roi = earth_engine_manager.get_polygon_roi(request.polygon) if request.polygon else None
        if not roi:
            raise HTTPException(status_code=400, detail="Valid polygon required for plot analysis")
        
        # 2. Generate Base Data
        end_date = request.end_date or datetime.now().strftime("%Y-%m-%d")
        start_date = request.start_date or (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        
        result = generate_stress_map(roi, request.district, start_date, end_date)
        
        # 3. Super-Resolution (Async/Optional for API response speed, but here we do it for the report)
        high_res_path = SuperResolutionEngine.generate_high_res_ndvi(result['image'], roi)
        
        # 4. Temporal Intelligence
        intelligence = StressIntelligenceEngine.detect_anomalies(result['image'].select('NDVI'), roi, end_date)
        # Reduce to region to get mean values (simplified for API)
        stats = intelligence[0].reduceRegion(reducer=ee.Reducer.mean(), geometry=roi, scale=10).getInfo()
        
        # 5. Generate PDF Certificate
        report_data = {
            "name": request.district,
            "location": f"Custom Plot, {request.district}",
            "lat": request.polygon[0][1],
            "lon": request.polygon[0][0],
            "start_date": start_date,
            "end_date": end_date,
            "ndvi": result['stats'].get('NDVI', 0),
            "z_score": stats.get('z_score', 0),
            "ndwi": result['stats'].get('NDWI', 0),
            "status": "Critical" if stats.get('z_score', 0) < -1.5 else "Stable",
            "recommendation": "Localized stress detected. Verification recommended."
        }
        
        generator = AgriGuardReportGenerator(output_dir=os.path.abspath(os.path.join(BASE_DIR, '../outputs/reports')))
        pdf_path = generator.generate_certificate(report_data, os.path.abspath(os.path.join(BASE_DIR, f"../{high_res_path}")))
        
        return {
            "status": "success",
            "analysis": report_data,
            "pdf_report": f"/api/v1/download-report/{os.path.basename(pdf_path)}",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/download-report/{filename}")
async def download_report(filename: str):
    """Download a generated PDF report"""
    file_path = os.path.abspath(os.path.join(BASE_DIR, f"../outputs/reports/{filename}"))
    if os.path.exists(file_path):
        return FileResponse(file_path, media_type='application/pdf', filename=filename)
    raise HTTPException(status_code=404, detail="Report not found")


@app.get("/api/v1/districts")
async def get_supported_districts():
    """Get list of supported districts"""
    # This would typically query the GAUL database
    # For now, returning common Indian agricultural districts
    districts = [
        "Raipur", "Durg", "Bilaspur",  # Chhattisgarh
        "Nagpur", "Yavatmal", "Amravati",  # Maharashtra
        "Indore", "Ujjain", "Gwalior",  # Madhya Pradesh
        "Jaipur", "Alwar", "Bhilwara",  # Rajasthan
    ]
    
    return {
        "status": "success",
        "districts": districts,
        "total_districts": len(districts)
    }


# ============================================================================
# Machine Learning Prediction Endpoints
# ============================================================================

@app.post("/api/v1/predict")
async def predict_stress(request: PredictionRequest):
    """
    Predict crop stress from spectral indices
    
    Args:
        request: Prediction request with spectral indices
        
    Returns:
        Prediction results with confidence
    """
    try:
        # Prepare features
        features = np.array([[
            request.ndvi,
            request.ndre,
            request.ndwi,
            request.ndmi
        ]])
        
        if classifier is None:
            # Use threshold-based prediction if model not available
            stress_level = alert_system.evaluate_stress_level(
                request.ndre, request.ndvi
            )
            confidence = max(request.ndvi, request.ndre) / 2
        else:
            # Use ML model
            prediction = classifier.predict(features)[0]
            probabilities = classifier.predict_proba(features)[0]
            confidence = np.max(probabilities)
            stress_level = list(classifier.model.classes_)[prediction]
        
        return {
            "status": "success",
            "prediction": {
                "stress_level": stress_level,
                "confidence": float(confidence),
                "ndvi": request.ndvi,
                "ndre": request.ndre,
                "ndwi": request.ndwi,
                "ndmi": request.ndmi
            },
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Prediction error: {str(e)}"
        )


@app.post("/api/v1/batch-predict")
async def batch_predict(predictions: list[PredictionRequest]):
    """
    Batch prediction for multiple samples
    
    Args:
        predictions: List of prediction requests
        
    Returns:
        Batch prediction results
    """
    try:
        results = []
        for pred_request in predictions:
            features = np.array([[
                pred_request.ndvi,
                pred_request.ndre,
                pred_request.ndwi,
                pred_request.ndmi
            ]])
            
            if classifier:
                prediction = classifier.predict(features)[0]
                probabilities = classifier.predict_proba(features)[0]
                confidence = np.max(probabilities)
                stress_level = list(classifier.model.classes_)[prediction]
            else:
                stress_level = alert_system.evaluate_stress_level(
                    pred_request.ndre, pred_request.ndvi
                )
                confidence = max(pred_request.ndvi, pred_request.ndre) / 2
            
            results.append({
                "stress_level": stress_level,
                "confidence": float(confidence)
            })
        
        return {
            "status": "success",
            "total_predictions": len(results),
            "predictions": results,
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Batch prediction error: {str(e)}"
        )


# ============================================================================
# Alert Endpoints
# ============================================================================

@app.post("/api/v1/alert")
async def send_alert(request: AlertRequest, background_tasks: BackgroundTasks):
    """
    Send crop stress alert
    
    Args:
        request: Alert request with farm and contact details
        background_tasks: For async alert sending
        
    Returns:
        Alert status
    """
    try:
        # Evaluate stress
        stress_level = alert_system.evaluate_stress_level(
            request.ndre_value, request.ndvi_value
        )
        
        indices = {
            'NDVI': request.ndvi_value,
            'NDRE': request.ndre_value,
            'NDWI': request.ndwi_value or 0
        }
        
        # Send alerts
        results = {"email": None, "sms": None}
        
        if request.email:
            results["email"] = alert_system.send_email_alert(
                request.email, request.farm_name, request.district,
                stress_level, indices
            )
        
        if request.phone:
            results["sms"] = alert_system.send_sms_alert(
                request.phone, request.farm_name, request.district,
                stress_level, indices
            )
        
        return {
            "status": "success",
            "stress_level": stress_level,
            "alerts_sent": results,
            "should_trigger": alert_system.should_trigger_alert(stress_level),
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Alert error: {str(e)}"
        )


@app.get("/api/v1/alerts/history")
async def get_alert_history():
    """Get history of sent alerts"""
    return {
        "status": "success",
        "alert_count": len(alert_system.alert_history),
        "alerts": alert_system.alert_history,
        "report": alert_system.generate_alert_report()
    }


# ============================================================================
# Analysis Endpoints
# ============================================================================

@app.get("/api/v1/analyze/{district}")
async def analyze_district(
    district: str,
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None)
):
    """
    Comprehensive analysis of district crop health
    
    Args:
        district: District name
        start_date: Start date for analysis
        end_date: End date for analysis
        
    Returns:
        Detailed analysis report
    """
    try:
        if earth_engine_manager is None:
            raise HTTPException(status_code=503, detail="Earth Engine not available")
        
        # Set default dates
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
        
        # Generate stress map
        result = generate_stress_map(district, start_date, end_date)
        
        if result is None:
            raise HTTPException(status_code=404, detail=f"No data for {district}")
        
        return {
            "status": "success",
            "district": district,
            "analysis_period": {
                "start": start_date,
                "end": end_date
            },
            "recommendation": "Monitor closely for stress indicators",
            "timestamp": datetime.now().isoformat()
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Multi-Satellite Fusion & Disease Risk Endpoints
# ============================================================================

@app.post("/api/v1/fusion-analyze")
async def fusion_analyze(request: StressMapRequest):
    """
    Full 6-source fusion analysis with predictive disease risk.
    Returns fused statistics, risk scores, recommendations.
    """
    if earth_engine_manager is None:
        raise HTTPException(status_code=503, detail="Earth Engine not available")
    try:
        roi = earth_engine_manager.get_polygon_roi(request.polygon) if request.polygon else None
        if not roi:
            raise HTTPException(status_code=400, detail="Valid polygon required")
        end_date = request.end_date or datetime.now().strftime("%Y-%m-%d")
        start_date = request.start_date or (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        
        # Step 1: Base Sentinel-2 composite
        result = generate_stress_map(roi, request.district, start_date, end_date)
        if not result:
            raise HTTPException(status_code=404, detail="No satellite data found")
        
        # Step 2: Multi-satellite fusion
        fusion = DataFusionEngine.create_fused_composite(roi, start_date, end_date, result['image'])
        if not fusion:
            raise HTTPException(status_code=500, detail="Fusion failed")
        
        fused_stats = DataFusionEngine.get_fused_statistics(fusion['fused_image'], roi)
        
        # Step 3: Disease risk prediction
        risk = DiseaseDetectionEngine.compute_composite_risk(fused_stats)
        
        # Step 4: Weather-correlated classification
        classification = StressIntelligenceEngine.classify_stress_with_weather(fused_stats, fused_stats)
        
        return {
            "status": "success",
            "sources_loaded": fusion['available_sources'],
            "fused_statistics": fused_stats,
            "disease_risk": {
                "composite_score": risk['composite_risk_score'],
                "risk_zone": risk['risk_zone'],
                "dominant_threat": risk['dominant_risk_type'],
                "breakdown": risk['risk_breakdown'],
                "risk_factors": risk['risk_factors'],
                "recommendations": risk['recommendations'],
            },
            "stress_classification": classification['primary_diagnosis'],
            "environmental": risk.get('environmental_data', {}),
            "timestamp": datetime.now().isoformat()
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Documentation Endpoint
# ============================================================================

@app.get("/api/v1")
async def root():
    """Root endpoint with API documentation"""
    return {
        "name": "Crop Stress Detection System API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "docs": "/docs",
            "stress_map": "/api/v1/stress-map/{district}",
            "predict": "/api/v1/predict",
            "alert": "/api/v1/alert",
            "analyze": "/api/v1/analyze/{district}"
        },
        "documentation": "Visit /docs for interactive API documentation"
    }


# ============================================================================
# Error Handlers
# ============================================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "detail": exc.detail,
            "timestamp": datetime.now().isoformat()
        }
    )


if __name__ == "__main__":
    import uvicorn
    
    print("="*60)
    print("Crop Stress Detection System - FastAPI Backend")
    print("="*60)
    print(f"Starting server on http://{BACKEND_HOST}:{BACKEND_PORT}")
    print("Visit http://localhost:8000/docs for API documentation")
    print("="*60)
    
    uvicorn.run(
        app,
        host=BACKEND_HOST,
        port=BACKEND_PORT,
        reload=False  # Disable reload for direct execution stability
    )
