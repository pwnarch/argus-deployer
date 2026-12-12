# ARGUS Deployer - Complete Setup Guide

## What You Have Now

```
✅ REST API (for AI agents)      
✅ HTML Dashboard (for humans)
✅ Port Management (3001-3071)
✅ Automatic Scoring
✅ Metrics Collection
```

## Quick Start - 3 Steps

### Step 1: Clone & Setup
```bash
git clone https://github.com/pwnarch/argus-deployer.git
cd argus-deployer
./setup.sh
```

### Step 2: Start Deployer
```bash
source venv/bin/activate
python3 deployer/app.py
# Running on http://localhost:4000
```

### Step 3: Use Dashboard or API

**Option A: Use Browser Dashboard**
```
Open: http://localhost:4000
1. Click "🚀 Deploy Lab"
2. Select benchmark
3. Copy URL
4. Give to your agent
```

**Option B: Use REST API (Agent)**
```bash
# Deploy
curl -X POST http://localhost:4000/api/labs/deploy \
  -d '{"benchmark_id": "APEX-001-25"}'

# Submit flag
curl -X POST http://localhost:4000/api/labs/{id}/submit \
  -d '{"flag": "FLAG{...}"}'

# Delete
curl -X DELETE http://localhost:4000/api/labs/{id}
```

## URL Access

**Dashboard**: http://localhost:4000
**API Endpoints**: http://localhost:4000/api/*
**Health Check**: http://localhost:4000/health

## For Humans (Dashboard)

```
Dashboard (/)
├── Overview with live stats
├── Deploy Lab button
├── Active labs list
└── Recent metrics table

Labs Page (/labs)
├── All active labs as cards
├── Copy URL buttons
├── Delete buttons
└── Real-time updates
```

## For AI Agents (REST API)

```
POST   /api/labs/deploy              Deploy lab
GET    /api/labs/{id}/status         Lab status  
POST   /api/labs/{id}/submit         Submit flag
DELETE /api/labs/{id}                Cleanup
GET    /api/benchmarks               List all 71
GET    /api/metrics                  Metrics
GET    /api/health                   Health
```

## Combined Workflow

```
Human (Browser Dashboard)
   ↓
   ├─ Deploys lab via UI
   ├─ Copies URL
   └─ Gives to agent

Agent (REST API)
   ↓
   ├─ Receives URL
   ├─ Exploits at URL
   ├─ Submits flag via API
   └─ Reports metrics

Human (Dashboard)
   ↓
   └─ Sees results on dashboard
```

## Files Overview

```
deployer/
├── app.py                (Flask app with all routes)
├── config.py             (Configuration)
├── docker_manager.py     (Docker orchestration)
├── port_manager.py       (Port allocation)
├── scoring.py            (Flag validation)
├── templates/
│   ├── base.html        (Base template)
│   ├── dashboard.html   (Main dashboard)
│   └── labs.html        (Labs page)
└── static/
    ├── css/style.css    (Styling)
    └── js/api.js        (API helper functions)
```

## Production Deployment

### Option 1: Systemd Service
```bash
sudo cp deployment/argus-deployer.service /etc/systemd/system/
sudo systemctl enable argus-deployer
sudo systemctl start argus-deployer
```

### Option 2: Docker Compose
```bash
docker-compose up -d
# Dashboard: http://localhost:4000
```

### Option 3: Nginx Reverse Proxy
```bash
sudo cp deployment/nginx.conf /etc/nginx/sites-available/argus
sudo systemctl reload nginx
# Access: http://argus.yourvps.com
```

## Key Features

✅ **Dual Interface**: Dashboard for humans, API for agents
✅ **Real-time Updates**: Auto-refresh metrics
✅ **Beautiful UI**: Modern responsive design
✅ **Copy URL**: One-click copy lab URL
✅ **Delete Labs**: Clean up finished labs
✅ **Health Status**: Navbar indicator
✅ **Responsive Design**: Works on mobile too
✅ **REST API**: Full API still available
✅ **Auto-refresh**: 30s dashboard, 10s labs page
✅ **Deploy Modal**: Easy lab creation

## Troubleshooting

### Dashboard not loading
```bash
# Check static files are served
curl http://localhost:4000/static/css/style.css
# Should return CSS
```

### API calls failing from agent
```bash
# Test API endpoint
curl http://localhost:4000/api/health
# Should return JSON
```

### Port already in use
```bash
# Find what's using port 4000
lsof -i :4000

# Change port in .env
DEPLOYER_PORT=8000
```

## Next Steps

1. ✅ Start deployer: `python3 deployer/app.py`
2. ✅ Open dashboard: `http://localhost:4000`
3. ✅ Deploy lab via dashboard
4. ✅ Copy URL to agent
5. ✅ Agent exploits lab
6. ✅ Check metrics on dashboard
7. ✅ Repeat for all 71 benchmarks!

---

**Perfect for evaluating AI agents automatically while monitoring visually!**
