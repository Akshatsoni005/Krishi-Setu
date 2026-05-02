# API SPECIFICATION
## Crop Stress Detection System

---

## Base URL
```
http://localhost:8000
```

Production:
```
https://api.agri-stress.com
```

---

## Authentication
Currently: No authentication (add before production)

Future: Bearer token authentication
```
Authorization: Bearer <token>
```

---

## API Endpoints

### Health & Status

#### GET /health
Check system health status

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-04-28T10:30:00",
  "services": {
    "earth_engine": "ready",
    "ml_model": "ready",
    "alert_system": "ready"
  }
}
```

**Status Codes:**
- 200: System healthy
- 503: Service unavailable

---

#### GET /
API documentation and root endpoint

**Response:**
```json
{
  "name": "Crop Stress Detection System API",
  "version": "1.0.0",
  "endpoints": {
    "health": "/health",
    "docs": "/docs",
    "stress_map": "/api/v1/stress-map/{district}"
  },
  "documentation": "Visit /docs for interactive API documentation"
}
```

---

### Stress Map Endpoints

#### GET /api/v1/stress-map/{district}
Generate stress map for a district

**Parameters:**
- `district` (string, required): District name (e.g., "Raipur")
- `start_date` (string, optional): Start date YYYY-MM-DD (default: 30 days ago)
- `end_date` (string, optional): End date YYYY-MM-DD (default: today)
- `max_cloud_cover` (integer, optional): Max cloud cover % 0-100 (default: 10)

**Example Request:**
```bash
GET /api/v1/stress-map/Raipur?start_date=2023-10-01&end_date=2023-10-31&max_cloud_cover=10
```

**Response:**
```json
{
  "status": "success",
  "district": "Raipur",
  "start_date": "2023-10-01",
  "end_date": "2023-10-31",
  "tile_url": "https://earthengine.googleapis.com/map_tiles/...",
  "map_id": "xxxxxxxx",
  "token": "yyyyyyyy",
  "timestamp": "2024-04-28T10:30:00"
}
```

**Status Codes:**
- 200: Success
- 404: District not found
- 503: Earth Engine not initialized
- 500: Error generating map

---

#### GET /api/v1/districts
Get list of supported districts

**Example Request:**
```bash
GET /api/v1/districts
```

**Response:**
```json
{
  "status": "success",
  "districts": [
    "Raipur", "Durg", "Bilaspur",
    "Nagpur", "Yavatmal", "Amravati",
    "Indore", "Ujjain", "Gwalior"
  ],
  "total_districts": 9
}
```

---

#### GET /api/v1/analyze/{district}
Comprehensive analysis of district crop health

**Parameters:**
- `district` (string, required): District name
- `start_date` (string, optional): Analysis start date
- `end_date` (string, optional): Analysis end date

**Example Request:**
```bash
GET /api/v1/analyze/Raipur?start_date=2023-08-01&end_date=2023-10-31
```

**Response:**
```json
{
  "status": "success",
  "district": "Raipur",
  "analysis_period": {
    "start": "2023-08-01",
    "end": "2023-10-31"
  },
  "recommendation": "Monitor closely for stress indicators",
  "timestamp": "2024-04-28T10:30:00"
}
```

---

### Prediction Endpoints

#### POST /api/v1/predict
Single prediction for crop stress

**Request Body:**
```json
{
  "ndvi": 0.75,
  "ndre": 0.55,
  "ndwi": 0.35,
  "ndmi": 0.40
}
```

**Response:**
```json
{
  "status": "success",
  "prediction": {
    "stress_level": "Healthy",
    "confidence": 0.92,
    "ndvi": 0.75,
    "ndre": 0.55,
    "ndwi": 0.35,
    "ndmi": 0.40
  },
  "timestamp": "2024-04-28T10:30:00"
}
```

**Status Codes:**
- 200: Success
- 400: Invalid input
- 500: Prediction error

---

#### POST /api/v1/batch-predict
Batch predictions for multiple samples

**Request Body:**
```json
[
  {"ndvi": 0.75, "ndre": 0.55, "ndwi": 0.35, "ndmi": 0.40},
  {"ndvi": 0.55, "ndre": 0.35, "ndwi": 0.15, "ndmi": 0.20},
  {"ndvi": 0.35, "ndre": 0.25, "ndwi": -0.05, "ndmi": 0.10}
]
```

**Response:**
```json
{
  "status": "success",
  "total_predictions": 3,
  "predictions": [
    {
      "stress_level": "Healthy",
      "confidence": 0.92
    },
    {
      "stress_level": "Mild Stress",
      "confidence": 0.85
    },
    {
      "stress_level": "Critical Stress",
      "confidence": 0.88
    }
  ],
  "timestamp": "2024-04-28T10:30:00"
}
```

---

### Alert Endpoints

#### POST /api/v1/alert
Send crop stress alert

**Request Body:**
```json
{
  "farm_name": "Farm Alpha",
  "district": "Raipur",
  "email": "farmer@email.com",
  "phone": "+91-9876543210",
  "ndvi_value": 0.55,
  "ndre_value": 0.35,
  "ndwi_value": 0.15
}
```

**Response:**
```json
{
  "status": "success",
  "stress_level": "Mild Stress",
  "alerts_sent": {
    "email": true,
    "sms": false
  },
  "should_trigger": true,
  "timestamp": "2024-04-28T10:30:00"
}
```

**Status Codes:**
- 200: Alert processed
- 400: Invalid input
- 500: Error sending alert

---

#### GET /api/v1/alerts/history
Get history of sent alerts

**Example Request:**
```bash
GET /api/v1/alerts/history
```

**Response:**
```json
{
  "status": "success",
  "alert_count": 3,
  "alerts": [
    {
      "timestamp": "2024-04-28T09:15:00",
      "type": "email",
      "recipient": "farmer1@email.com",
      "farm": "Farm Alpha",
      "status": "Mild Stress"
    },
    {
      "timestamp": "2024-04-28T08:30:00",
      "type": "sms",
      "recipient": "+91-9876543210",
      "farm": "Farm Beta",
      "status": "Critical Stress"
    }
  ],
  "report": "Alert Report - Total Alerts: 3\n..."
}
```

---

## Request/Response Format

### Common Fields

**Response Status:**
```json
{
  "status": "success|error"
}
```

**Error Response:**
```json
{
  "status": "error",
  "detail": "Error description",
  "timestamp": "2024-04-28T10:30:00"
}
```

---

## Data Types

### Stress Level
```
"Healthy" | "Mild Stress" | "Critical Stress"
```

### Spectral Indices
- NDVI: -1 to 1 (Normalized Difference Vegetation Index)
- NDRE: -1 to 1 (Normalized Difference Red Edge)
- NDWI: -1 to 1 (Normalized Difference Water Index)
- NDMI: -1 to 1 (Normalized Difference Moisture Index)

### Confidence
0.0 to 1.0 (prediction confidence)

### Date Format
YYYY-MM-DD (ISO 8601)

---

## Rate Limiting

Coming in v2.0:
- 100 requests per minute (per IP)
- 10,000 requests per day (per user)

---

## Pagination

Coming in v2.0:
```
GET /api/v1/alerts/history?page=1&limit=20
```

---

## Error Codes

| Code | Message | Meaning |
|------|---------|---------|
| 200 | OK | Request successful |
| 400 | Bad Request | Invalid input parameters |
| 404 | Not Found | Resource not found |
| 429 | Too Many Requests | Rate limit exceeded |
| 500 | Internal Server Error | Server error |
| 503 | Service Unavailable | External service down |

---

## Examples

### JavaScript/Node.js
```javascript
// Single Prediction
const response = await fetch('http://localhost:8000/api/v1/predict', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    ndvi: 0.75,
    ndre: 0.55,
    ndwi: 0.35,
    ndmi: 0.40
  })
});
const result = await response.json();
console.log(result.prediction.stress_level);
```

### Python
```python
import requests

# Batch Prediction
data = [
    {"ndvi": 0.75, "ndre": 0.55, "ndwi": 0.35, "ndmi": 0.40},
    {"ndvi": 0.55, "ndre": 0.35, "ndwi": 0.15, "ndmi": 0.20}
]

response = requests.post(
    'http://localhost:8000/api/v1/batch-predict',
    json=data
)

results = response.json()
for pred in results['predictions']:
    print(f"Stress: {pred['stress_level']}, "
          f"Confidence: {pred['confidence']:.2%}")
```

### cURL
```bash
# Get Stress Map
curl -X GET \
  'http://localhost:8000/api/v1/stress-map/Raipur?start_date=2023-10-01' \
  -H 'Accept: application/json'

# Send Alert
curl -X POST \
  'http://localhost:8000/api/v1/alert' \
  -H 'Content-Type: application/json' \
  -d '{
    "farm_name": "Farm Alpha",
    "district": "Raipur",
    "email": "farmer@email.com",
    "ndvi_value": 0.55,
    "ndre_value": 0.35,
    "ndwi_value": 0.15
  }'
```

---

## Webhooks (Planned for v2.0)

```json
POST /webhooks/alert-triggered
{
  "event": "alert_triggered",
  "data": {
    "farm_name": "Farm Alpha",
    "stress_level": "Critical Stress",
    "timestamp": "2024-04-28T10:30:00"
  }
}
```

---

## API Documentation

### Interactive Documentation
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Postman Collection
Download from: [Link]

### OpenAPI Specification
Get at: `http://localhost:8000/openapi.json`

---

## Versioning

Current version: `1.0.0`

Version pattern: `v{major}.{minor}.{patch}`

- Major: Breaking changes
- Minor: New features, backwards compatible
- Patch: Bug fixes

URL pattern: `/api/v1/...` for v1.0.x

---

## Support

- **Issues**: GitHub Issues
- **Email**: api-support@agri-stress.com
- **Docs**: https://docs.agri-stress.com
- **Status**: https://status.agri-stress.com

---

**Last Updated:** April 28, 2026  
**Version:** 1.0.0  
**Status:** Production Ready
