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
    [81.646300, 21.206850], # NW
    [81.654400, 21.209700], # North
    [81.662700, 21.206900], # NE
    [81.666400, 21.199300], # East
    [81.662800, 21.191700], # SE
    [81.654600, 21.188900], # South
    [81.646200, 21.191500], # SW
    [81.642800, 21.198900], # West
    [81.646300, 21.206850]  # Close the polygon (NW again)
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

# SMS Configuration (optional)
SMS_API_KEY = "your-twilio-api-key"
SMS_PHONE_NUMBER = "+91-your-number"
