# Configuration file for Crop Stress Detection System

# Google Earth Engine Configuration
GCP_PROJECT_ID = "ee-akshatsonias005"
EE_CREDENTIALS_PATH = "~/.config/earthengine/credentials"

# Default ROI (Region of Interest)
DEFAULT_DISTRICT = "Raipur"
DEFAULT_STATE = "Chhattisgarh"

# Custom Polygon (Longitude, Latitude) for real analysis
# Kamal Vihar Area
CUSTOM_FARM_POLYGON = [
    [81.685363, 21.184551],
    [81.684505, 21.180311],
    [81.687809, 21.177911],
    [81.688582, 21.176871],
    [81.690856, 21.17423],
    [81.691585, 21.17003],
    [81.692873, 21.16859],
    [81.692444, 21.166069],
    [81.689054, 21.164989],
    [81.681415, 21.164869],
    [81.676566, 21.165429],
    [81.666696, 21.165509],
    [81.660517, 21.17283],
    [81.657384, 21.17455],
    [81.659401, 21.180951],
    [81.657556, 21.186271],
    [81.662448, 21.189431],
    [81.670172, 21.192311],
    [81.685363, 21.184551]
]


# Sentinel-2 Configuration
S2_COLLECTION = "COPERNICUS/S2_SR_HARMONIZED"
MAX_CLOUD_COVER = 10  # Percentage
S2_SCALE = 10  # meters (10m resolution)

# Index Configuration
SPECTRAL_INDICES = {
    'NDVI': {'bands': ['B8', 'B4'], 'name': 'NDVI'},
    'NDRE': {'bands': ['B8A', 'B5'], 'name': 'NDRE'},
    'NDWI': {'bands': ['B3', 'B8'], 'name': 'NDWI'},
}

# Classification Labels
STRESS_LABELS = {
    0: 'Healthy',
    1: 'Mild Stress',
    2: 'Critical Stress'
}

# ML Model Configuration
RANDOM_FOREST_PARAMS = {
    'n_estimators': 100,
    'max_depth': 20,
    'min_samples_split': 5,
    'min_samples_leaf': 2,
    'random_state': 42,
    'n_jobs': -1,
}

TRAIN_TEST_SPLIT = 0.2

# Visualization Parameters
VIS_PARAMS = {
    'min': 0.0,
    'max': 1.0,
    'palette': ['red', 'yellow', 'green']
}

# Backend Configuration
BACKEND_HOST = "0.0.0.0"
BACKEND_PORT = 8000
DEBUG_MODE = True

# Alert Configuration
ALERT_THRESHOLD = 0.3  # NDRE threshold for critical stress
ALERT_EMAIL_ENABLED = True
ALERT_SMS_ENABLED = False

# Email Configuration (for alerts)
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "your-email@gmail.com"
SENDER_PASSWORD = "your-app-password"

# Analysis Configuration
HISTORICAL_YEARS = 5
ANOMALY_THRESHOLD = -1.5  # Z-score threshold for identifying significant stress
WATER_STRESS_THRESHOLD = 0.2  # NDWI threshold for irrigation alerts

# ============================================================================
# MULTI-SATELLITE DATA SOURCES (All free via Google Earth Engine)
# ============================================================================

# Sentinel-1 SAR (Synthetic Aperture Radar) — Cloud-penetrating radar
S1_COLLECTION = "COPERNICUS/S1_GRD"
S1_INSTRUMENT_MODE = "IW"          # Interferometric Wide Swath
S1_ORBIT_PASS = "DESCENDING"       # Consistent geometry
S1_POLARIZATION = ["VV", "VH"]     # Dual polarization
S1_SPECKLE_KERNEL = 100            # Focal median kernel size in meters

# Landsat 8/9 — Thermal infrared for Land Surface Temperature
LANDSAT8_COLLECTION = "LANDSAT/LC08/C02/T1_L2"
LANDSAT9_COLLECTION = "LANDSAT/LC09/C02/T1_L2"
LANDSAT_SCALE = 30                 # 30m native resolution

# MODIS — Regional phenology and long-term vegetation baseline
MODIS_NDVI_COLLECTION = "MODIS/061/MOD13Q1"   # 250m, 16-day NDVI
MODIS_SCALE = 250

# ERA5-Land — Temperature, humidity, soil temperature (daily)
ERA5_COLLECTION = "ECMWF/ERA5_LAND/DAILY_AGGR"
ERA5_BANDS = {
    "temperature": "temperature_2m",        # Kelvin → convert to Celsius
    "dewpoint": "dewpoint_temperature_2m",  # For humidity calculation
    "soil_temp": "soil_temperature_level_1",
}

# CHIRPS — Daily precipitation (rainfall)
CHIRPS_COLLECTION = "UCSB-CHG/CHIRPS/DAILY"

# ============================================================================
# DISEASE RISK THRESHOLDS (based on agricultural pathology research)
# ============================================================================

DISEASE_RISK_THRESHOLDS = {
    # Fungal diseases (blight, rust, powdery mildew)
    "fungal": {
        "humidity_min": 80,           # % — conducive for spore germination
        "temp_min": 18,               # °C — minimum for fungal growth
        "temp_max": 30,               # °C — maximum for fungal growth
        "consecutive_wet_days": 3,    # Days of >5mm rainfall
        "cire_drop_pct": 15,          # % drop from baseline = chlorophyll loss
    },
    # Root rot / waterlogging
    "root_rot": {
        "rainfall_7d_mm": 50,         # mm cumulative in 7 days
        "soil_moisture_high": 0.35,   # VV backscatter threshold (saturated soil)
        "ndwi_waterlog": 0.4,         # High water presence
    },
    # Heat/drought stress
    "heat_stress": {
        "temp_critical": 35,          # °C — heat stress onset
        "soil_moisture_low": -15,     # dB — very dry soil (VV backscatter)
        "ndwi_drought": 0.1,          # Low moisture content
    },
    # Pest/nutrient deficiency
    "pest_nutrient": {
        "ndre_drop_pct": 20,          # % drop = chlorophyll degradation
        "ndvi_ndre_divergence": 0.15, # NDVI stable but NDRE dropping
        "sar_vvvh_change": 0.1,       # Canopy structural damage
    },
}

# Risk score zone classification
RISK_ZONES = {
    "low": (0, 25),
    "moderate": (25, 50),
    "high": (50, 75),
    "critical": (75, 100),
}

# ============================================================================

# SMS Configuration (optional)
SMS_API_KEY = "your-twilio-api-key"
SMS_PHONE_NUMBER = "+91-your-number"
