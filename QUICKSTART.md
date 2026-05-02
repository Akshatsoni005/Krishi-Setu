"""
Quick Start and Installation Guide
Crop Stress Detection System
"""

# QUICK START GUIDE

## 🎯 5-Minute Setup

### Prerequisites Check
- [ ] Python 3.9+ installed
- [ ] Conda/Miniconda installed
- [ ] Google account (for Earth Engine)
- [ ] ~5GB disk space
- [ ] Internet connection

### Step 1: Environment Setup (2 minutes)

```bash
# Navigate to project

cd "agro project"

# Create conda environment
conda env create -f environment.yml

# Activate environment
conda activate agri_env
```

### Step 2: Earth Engine Authentication (1 minute)

```bash
# Authenticate with Google
python -c "import ee; ee.Authenticate(); ee.Initialize(project='ee-akshatsonias005')"
```

### Step 3: Run System (1 minute)

```bash
# Run complete pipeline
python main.py
```

### Step 4: Access Dashboard (1 minute)

After running main.py:
1. Open `outputs/maps/stress_map.html` in your browser
2. Visit `outputs/reports/farm_report.html` for analysis

---

## 🔧 Detailed Installation

### Windows 10/11

```powershell
# Install Miniconda from: https://docs.conda.io/projects/miniconda/en/latest/

# Create environment
conda env create -f environment.yml
conda activate agri_env

# Verify installation
python -c "import ee; import folium; print('✓ All packages installed')"
```

### macOS

```bash
# Install Miniconda
brew install miniconda

# Create environment
conda env create -f environment.yml
conda activate agri_env
```

### Linux (Ubuntu/Debian)

```bash
# Install dependencies
sudo apt-get install python3.9 python3.9-venv python3-pip

# Create environment
conda env create -f environment.yml
conda activate agri_env
```

---

## 📊 Project Outputs

After running the system, you'll find:

```
outputs/
├── maps/
│   └── stress_map.html              # 🗺️ Interactive map
├── reports/
│   └── farm_report.html             # 📋 Analysis report
└── data/
    ├── training_data.csv            # 📊 Training data
    ├── model_metrics.json           # 📈 Model performance
    └── predictions.csv              # 🤖 Predictions
```

---

## 🚀 Next Steps

### 1. Backend API (Optional but Recommended)

```bash
cd backend
python -m uvicorn main:app --reload
```

Access API docs: http://localhost:8000/docs

### 2. Configure Alerts

Edit `config/config.py`:
```python
ALERT_EMAIL_ENABLED = True
SENDER_EMAIL = "akshatsoni.as005@gmail.com"
SENDER_PASSWORD = "your-app-password"
```

### 3. Deploy to Cloud

**Google Cloud Run:**
```bash
gcloud run deploy agri-stress --source . --platform managed
```

**Docker:**
```bash
docker build -t agri-stress .
docker run -p 8000:8000 agri-stress
```

---

## 🐛 Common Issues & Solutions

| Issue | Solution |
|-------|----------|
| Earth Engine auth fails | Ensure GCP project has Earth Engine API enabled |
| No data found | Check date range and cloud cover settings |
| Import errors | Run `pip install -r requirements.txt` again |
| Memory error | Reduce image resolution or region size |
| Map won't load | Check internet connection and browser compatibility |

---

## 📞 Quick Support

- **GitHub Issues:** Report bugs and request features
- **Email:** support@agritech-platform.com
- **Docs:** Full documentation in README.md

---

**Version:** 1.0.0 | **Last Updated:** 2024-04-28
