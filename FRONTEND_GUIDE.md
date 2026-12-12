# ARGUS Deployer - Frontend Dashboard Guide

## Overview

The deployer now includes a **complete HTML dashboard** that works alongside the REST API.

```
┌─────────────────────────────────────────┐
│   Browser Dashboard (HTML/CSS/JS)       │
│   • Visual lab management               │
│   • Real-time metrics                   │
│   • Beautiful UI                        │
└──────────────┬──────────────────────────┘
               │ Uses
               ▼
┌─────────────────────────────────────────┐
│   REST API (Flask Backend)              │
│   • /api/labs/deploy                    │
│   • /api/labs/{id}/submit               │
│   • Also available for AI agents        │
└─────────────────────────────────────────┘
```

## ✨ Features

### Dashboard Page (/)
- **Real-time stats**: Active labs, total benchmarks, success rate, avg time
- **Active labs list**: View all running labs with direct URLs
- **Recent metrics**: Table of latest results
- **Deploy button**: Quick lab deployment modal
- **Auto-refresh**: Updates every 30 seconds

### Labs Page (/labs)
- **Lab cards**: Visual representation of each active lab
- **Copy URL button**: One-click copy lab URL to clipboard
- **Delete button**: Remove/cleanup labs
- **Real-time updates**: Auto-refreshes every 10 seconds

### Health Indicator
- **Navbar status**: Shows deployer health (green = healthy)
- **Auto-checks**: Every 30 seconds

## 🎨 UI Components

### Navigation Bar
- Logo and branding
- Menu links (Dashboard, Labs, Benchmarks, Metrics, API Docs)
- Health indicator

### Dashboard Stats
- Active labs count
- Total benchmarks (71)
- Success rate percentage
- Average exploitation time

### Deploy Modal
- Benchmark selector (dropdown of all 71)
- Timeout input (default 300s)
- One-click deploy

### Lab Cards
- Benchmark ID and name
- Lab ID
- Lab URL (copy button)
- Port number
- Status badge (running/stopped)
- Created timestamp
- Delete button

### Metrics Table
- Benchmark name
- Status (success/failed)
- Time to flag (seconds)
- Score (0-100)
- Accuracy percentage

## 🚀 Usage

### Access Dashboard

```bash
# After starting deployer
python3 deployer/app.py

# Open in browser
http://localhost:4000
```

### Deploy Lab via UI
1. Click "🚀 Deploy Lab" button
2. Select benchmark from dropdown
3. Set timeout (optional, default 300s)
4. Click "Deploy"
5. Modal shows lab URL and ID
6. Copy URL and give to your agent

### Monitor Labs
1. Go to "/labs" page
2. See all active labs
3. Copy URL to clipboard
4. Delete labs when done

## 🔗 API Endpoints (Also for AI Agents)

**While the dashboard is for humans, all these endpoints are available for your agent:**

```
GET    /                              Dashboard HTML
GET    /labs                          Labs page HTML
GET    /api/labs                      List active labs (JSON)
POST   /api/labs/deploy               Deploy new lab (JSON)
GET    /api/labs/{id}/status          Lab status (JSON)
POST   /api/labs/{id}/submit          Submit flag (JSON)
DELETE /api/labs/{id}                 Delete lab (JSON)
GET    /api/metrics                   Metrics (JSON)
GET    /api/benchmarks                List benchmarks (JSON)
GET    /health                        Health check
```

## 📱 Frontend Architecture

### Templates (Jinja2)
```
deployer/templates/
├── base.html          Base template with navbar/footer
├── dashboard.html     Main dashboard
└── labs.html         Labs management page
```

### Static Files
```
deployer/static/
├── css/style.css     Complete styling
└── js/api.js         Helper functions for API calls
```

## 🎯 For AI Agents

**Your agent can still use the REST API:**

```python
import requests

# Deploy lab
response = requests.post('http://localhost:4000/api/labs/deploy',
    json={'benchmark_id': 'APEX-001-25'})
lab = response.json()

# Get URL
lab_url = lab['url']

# Submit flag
requests.post(f'http://localhost:4000/api/labs/{lab["lab_id"]}/submit',
    json={'flag': 'FLAG{...}'})

# Delete lab
requests.delete(f'http://localhost:4000/api/labs/{lab["lab_id"]}')
```

## 🛠️ Customization

### Change Colors
Edit `deployer/static/css/style.css`:

```css
:root {
    --primary: #2563eb;    /* Blue - main color */
    --success: #16a34a;    /* Green - success */
    --danger: #dc2626;     /* Red - danger */
}
```

### Modify Dashboard
Edit `deployer/templates/dashboard.html`:
- Add sections
- Change layout
- Modify stats cards

### Add More Pages
Create new template in `deployer/templates/` and add route in `app.py`:

```python
@app.route('/mypage', methods=['GET'])
def my_page():
    return render_template('mypage.html')
```

## 📊 Real-Time Updates

Dashboard auto-refreshes:
- **Every 30 seconds**: Main stats and metrics
- **Every 10 seconds**: Labs list

Modify intervals in HTML:
```javascript
// Change 30000 to different milliseconds
setInterval(loadDashboard, 30000);
```

## 🔐 Security Notes

- Dashboard is open (no auth) - add Flask-Login if needed
- API endpoints are also open - add API key auth if needed
- CORS is enabled for all origins - restrict if needed

## 🐛 Troubleshooting

### Dashboard not loading
```bash
# Check Flask is serving static files
curl http://localhost:4000/static/css/style.css
# Should return CSS content
```

### API calls failing
```bash
# Check CORS headers
curl -v http://localhost:4000/api/health
# Should have Access-Control-Allow-Origin
```

### Modal not showing
```javascript
// In browser console
document.getElementById('deployModal').style.display = 'block'
```

## 🎯 Next Steps

1. ✅ Start deployer: `python3 deployer/app.py`
2. ✅ Open browser: `http://localhost:4000`
3. ✅ Deploy lab: Click "🚀 Deploy Lab"
4. ✅ Share URL with agent: Copy from card or modal
5. ✅ Monitor: Check dashoard for metrics

---

**Dashboard + REST API = Perfect for humans AND agents!**
