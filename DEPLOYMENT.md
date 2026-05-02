# DEPLOYMENT GUIDE
# Crop Stress Detection System

## 🎯 Deployment Options

### Option 1: Local Development (Recommended for Learning)

```bash
# Setup
conda env create -f environment.yml
conda activate agri_env

# Run system
python main.py

# Start backend (in separate terminal)
cd backend
python -m uvicorn main:app --reload

# Access
- Dashboard: outputs/maps/stress_map.html
- API Docs: http://localhost:8000/docs
```

**Pros:** Easy to test, full control, good for development  
**Cons:** Requires local resources, not scalable

---

### Option 2: Docker Containerization (Recommended for Deployment)

#### Prerequisites
- Docker installed
- Docker Compose installed

#### Quick Deploy

```bash
# Build and run with Docker Compose
docker-compose up -d

# Access
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs

# View logs
docker-compose logs -f api

# Stop
docker-compose down
```

#### Custom Docker Deployment

```bash
# Build image
docker build -t agri-stress:latest .

# Run container
docker run -d \
  -p 8000:8000 \
  -e GCP_PROJECT_ID=your-project \
  -v $(pwd)/outputs:/app/outputs \
  --name agri-api \
  agri-stress:latest

# View logs
docker logs -f agri-api
```

**Pros:** Consistent across environments, easy scaling, isolated dependencies  
**Cons:** Requires Docker knowledge, slightly more setup

---

### Option 3: Google Cloud Run (Serverless)

#### Setup

```bash
# 1. Create GCP project
gcloud projects create agri-stress-prod

# 2. Enable required APIs
gcloud services enable \
  run.googleapis.com \
  compute.googleapis.com \
  container.googleapis.com

# 3. Build and push to Container Registry
gcloud builds submit --tag gcr.io/agri-stress-prod/api

# 4. Deploy to Cloud Run
gcloud run deploy agri-stress-api \
  --image gcr.io/agri-stress-prod/api \
  --platform managed \
  --region us-central1 \
  --memory 2Gi \
  --cpu 1 \
  --set-env-vars GCP_PROJECT_ID=agri-stress-prod \
  --allow-unauthenticated
```

#### Configuration

```bash
# Set environment variables
gcloud run services update agri-stress-api \
  --region us-central1 \
  --update-env-vars ALERT_EMAIL_ENABLED=true

# Set up Cloud Storage for outputs
gsutil mb gs://agri-stress-outputs
gsutil iam ch serviceAccount:agri-stress-api@appspot.gserviceaccount.com:objectAdmin gs://agri-stress-outputs
```

**Pros:** Fully managed, scales automatically, integrates with GCP  
**Cons:** GCP costs, requires GCP account, learning curve

---

### Option 4: AWS Lambda + API Gateway

#### Setup

```bash
# 1. Install AWS CLI and configure credentials
aws configure

# 2. Create Lambda function
zip -r lambda_function.zip . -x "*.git*" "outputs/*" "models/*"

aws lambda create-function \
  --function-name agri-stress-lambda \
  --runtime python3.9 \
  --role arn:aws:iam::ACCOUNT_ID:role/lambda-role \
  --handler backend.main.app \
  --zip-file fileb://lambda_function.zip

# 3. Create API Gateway
aws apigateway create-rest-api \
  --name agri-stress-api \
  --description "Crop Stress Detection API"

# 4. Create deployment
aws apigateway create-deployment \
  --rest-api-id <API_ID> \
  --stage-name prod
```

**Pros:** Pay-per-use, integrates with AWS ecosystem  
**Cons:** Requires AWS knowledge, complex setup

---

### Option 5: Self-Hosted on VPS (DigitalOcean, Linode, Vultr)

#### Setup on DigitalOcean

```bash
# 1. Create Droplet (Ubuntu 22.04)
# - Size: 2GB RAM minimum
# - Region: Your choice

# 2. SSH into server
ssh root@your-droplet-ip

# 3. Install dependencies
apt update && apt upgrade -y
apt install -y python3.9 python3-pip docker.io docker-compose nginx

# 4. Clone repository
git clone https://github.com/your-repo.git agri-stress
cd agri-stress

# 5. Configure environment
cp .env.example .env
nano .env  # Edit with your settings

# 6. Deploy with Docker Compose
docker-compose up -d

# 7. Configure Nginx (reverse proxy)
sudo tee /etc/nginx/sites-available/agri-stress << EOF
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }
}
EOF

# 8. Enable SSL with Let's Encrypt
certbot certonly --standalone -d your-domain.com

# 9. Restart services
systemctl restart nginx
docker-compose restart api
```

**Pros:** Full control, affordable, good performance  
**Cons:** Requires server management, manual scaling

---

## 📊 Deployment Comparison

| Aspect | Local | Docker | Cloud Run | Lambda | VPS |
|--------|-------|--------|-----------|--------|-----|
| Cost | $0 | $0 | ~$5/mo | Pay-per-use | $5-20/mo |
| Setup Difficulty | Easy | Medium | Medium | Hard | Medium |
| Scalability | Limited | Manual | Automatic | Automatic | Manual |
| Maintenance | None | Low | Minimal | Minimal | Medium |
| Performance | Excellent | Good | Good | Fair | Excellent |
| Best For | Development | Small prod | Prod (GCP) | Prod (AWS) | Production |

---

## 🔐 Security Checklist

- [ ] Environment variables configured (not hardcoded)
- [ ] Earth Engine credentials stored securely
- [ ] HTTPS/SSL enabled for production
- [ ] API authentication implemented
- [ ] Database credentials encrypted
- [ ] Rate limiting enabled
- [ ] CORS properly configured
- [ ] Input validation implemented
- [ ] Regular backups scheduled
- [ ] Monitoring/alerting configured

---

## 📈 Performance Optimization

### Caching Layer

```python
# Add Redis caching to FastAPI
from fastapi_cache2 import FastAPICache2
from fastapi_cache2.backends.redis import RedisBackend

@app.get("/api/v1/stress-map/{district}")
@cached(expire=3600)  # Cache for 1 hour
async def get_stress_map(district: str):
    # ...
```

### Database Optimization

```python
# Use connection pooling
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    'postgresql://user:password@localhost/db',
    poolclass=QueuePool,
    pool_size=20,
    max_overflow=0
)
```

### Image Optimization

- Reduce resolution for non-critical operations
- Use compression for GeoTIFF outputs
- Implement lazy loading for maps
- Cache computed indices

---

## 🚨 Monitoring & Logging

### Application Monitoring

```bash
# Install monitoring tools
pip install prometheus-client datadog

# Configure logging
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)
```

### Health Checks

```bash
# Implement health endpoints
curl http://localhost:8000/health
curl http://localhost:8000/health/deep  # Detailed check
```

### Alerts

Set up alerts for:
- High API latency (>5s)
- High error rate (>1%)
- Low model accuracy (<70%)
- Storage full
- Memory usage >80%

---

## 📋 Pre-Launch Checklist

### Development
- [ ] All tests pass (`python tests.py`)
- [ ] Code reviewed
- [ ] Documentation complete
- [ ] Git repository clean

### Production
- [ ] Environment variables configured
- [ ] Credentials secured
- [ ] HTTPS/SSL enabled
- [ ] Database backups tested
- [ ] Monitoring active
- [ ] Logging configured
- [ ] Rate limiting enabled
- [ ] API documentation published

### Deployment
- [ ] Staging environment tested
- [ ] Rollback plan prepared
- [ ] Team trained
- [ ] On-call support configured
- [ ] Post-deployment tests passed

---

## 🆘 Troubleshooting

### Common Deployment Issues

**Issue: Container won't start**
```bash
# Check logs
docker logs agri-stress-api

# Rebuild image
docker build --no-cache -t agri-stress:latest .
```

**Issue: Out of memory**
```bash
# Increase Docker memory limit
docker update --memory 4g agri-stress-api

# Or increase in docker-compose.yml
services:
  api:
    mem_limit: 4g
```

**Issue: API timeout on large requests**
```python
# Increase FastAPI timeout
@app.post("/api/v1/batch-predict")
async def batch_predict(predictions: list[PredictionRequest]):
    # Add request timeout
    return await asyncio.wait_for(process_predictions(predictions), timeout=300)
```

---

## 📞 Support & Maintenance

### Weekly Tasks
- [ ] Monitor error logs
- [ ] Check API response times
- [ ] Verify backups
- [ ] Review resource usage

### Monthly Tasks
- [ ] Update dependencies
- [ ] Review security logs
- [ ] Performance analysis
- [ ] Model retraining

### Quarterly Tasks
- [ ] Security audit
- [ ] Capacity planning
- [ ] Team training
- [ ] Documentation review

---

**Last Updated:** 2024-04-28  
**Version:** 1.0.0
