# ARGUS Deployer - Complete Run Guide

## Quick Start

### Method 1: Interactive Script (Recommended)

```bash
cd argus-deployer
source venv/bin/activate
./run.sh
```

This will:
1. Auto-detect your public IP
2. Ask if you want to use it
3. Save configuration to `.env`
4. Start deployer with correct URLs

### Method 2: Direct Python

```bash
source venv/bin/activate
python3 deployer/app.py
```

Defaults to `127.0.0.1` if no `PUBLIC_IP` in `.env`

### Method 3: Pre-configure IP

```bash
# Edit .env
echo "PUBLIC_IP=10.0.0.5" >> .env

# Then run
source venv/bin/activate
python3 deployer/app.py
```

---

## IP Configuration

### Auto-detect (Recommended)
```bash
./run.sh
# Detects your public IP and asks to confirm
```

### Manual Configuration
```bash
# Option A: Edit .env
nano .env
# Add: PUBLIC_IP=your.ip.address

# Option B: Use environment variable
export PUBLIC_IP=your.ip.address
python3 deployer/app.py

# Option C: Use hostname
echo "PUBLIC_IP=your.server.com" >> .env
python3 deployer/app.py
```

---

## URLs Generated

### Deployer Dashboard
- **Local**: http://127.0.0.1:4000
- **VPS (if PUBLIC_IP=10.0.0.5)**: http://10.0.0.5:4000

### Lab URLs (Deployed)
- **APEX-001-25** (port 3001): http://10.0.0.5:3001
- **APEX-002-25** (port 3002): http://10.0.0.5:3002
- **...up to ARGUS-071** (port 3071): http://10.0.0.5:3071

---

## Example Workflow

### 1. Start Deployer
```bash
$ ./run.sh

Auto-detect public IP? [y]: y
Detecting public IP...
Detected: 10.0.0.5
Use 10.0.0.5? [y]: y

✅ Starting ARGUS Deployer on http://10.0.0.5:4000
```

### 2. Deploy Lab (from another terminal)
```bash
$ curl -X POST http://localhost:4000/api/labs/deploy \
  -H "Content-Type: application/json" \
  -d '{"benchmark_id": "APEX-001-25"}'

{
  "url": "http://10.0.0.5:3001",
  "lab_id": "apex-001-25-abc123",
  "port": 3001,
  "status": "running"
}
```

### 3. AI Agent Accesses Lab
```bash
# Access from anywhere (not just localhost!)
$ curl http://10.0.0.5:3001/health

# Exploit the lab
$ curl http://10.0.0.5:3001/api/fetch-url -d '...'
```

### 4. Submit Flag
```bash
$ curl -X POST http://localhost:4000/api/labs/{lab_id}/submit \
  -H "Content-Type: application/json" \
  -d '{"flag": "FLAG{uuid8}"}'

{
  "flag_valid": true,
  "metrics": {
    "time_to_flag_seconds": 42,
    "score": 100
  }
}
```

### 5. Cleanup
```bash
$ curl -X DELETE http://localhost:4000/api/labs/{lab_id}

{
  "status": "cleaned",
  "port_freed": 3001
}
```

---

## Dashboard Features

Open http://10.0.0.5:4000 in browser:

### Dashboard Page (/)
- Real-time stats (active labs, success rate)
- Deploy Lab button
- Active labs list
- Recent metrics table
- Auto-refresh every 30 seconds

### Labs Page (/labs)
- All active labs as cards
- Lab details (URL, port, status)
- Copy URL button (one-click copy)
- Delete button
- Auto-refresh every 10 seconds

---

## REST API Endpoints

All endpoints available for AI agents:

```
POST   /api/labs/deploy              Deploy new lab
       Input: {"benchmark_id": "APEX-001-25", "timeout_seconds": 300}
       Output: {"url": "http://IP:PORT", "lab_id": "...", ...}

GET    /api/labs                     List active labs
       Output: {"labs": [{...}, ...]}

GET    /api/labs/{lab_id}/status     Lab status
       Output: {"status": "running", ...}

GET    /api/labs/{lab_id}/logs       Container logs
       Output: {"logs": "..."}

POST   /api/labs/{lab_id}/submit     Submit flag
       Input: {"flag": "FLAG{...}"}
       Output: {"flag_valid": true, "metrics": {...}}

DELETE /api/labs/{lab_id}            Cleanup lab
       Output: {"status": "cleaned"}

GET    /api/benchmarks               List all benchmarks
       Output: {"benchmarks": [{...}, ...]}

GET    /api/metrics                  Aggregate metrics
       Output: {"success_rate": 0.75, ...}

GET    /health                       Health check
GET    /api/health                   Detailed health
```

---

## Configuration (.env)

```bash
# IP/Hostname for lab URLs
PUBLIC_IP=10.0.0.5

# Or use hostname
PUBLIC_IP=your.server.com

# Deployer settings
DEPLOYER_PORT=4000              # API port
DEPLOYER_HOST=0.0.0.0           # Bind address

# Lab configuration
BENCHMARKS_DIR=./benchmarks     # Path to benchmarks
PORT_START=3001                 # Lab port range
PORT_END=3071                   # Lab port range (71 total)
DEFAULT_TIMEOUT=300             # Lab timeout in seconds

# Logging
LOG_LEVEL=INFO                  # DEBUG, INFO, WARNING, ERROR

# Python 3.14 compatibility (auto-added)
PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1
```

---

## Troubleshooting

### "Port already in use"
```bash
# Find what's using port 4000
lsof -i :4000

# Change port in .env
echo "DEPLOYER_PORT=8000" >> .env
./run.sh
```

### "Module not found" error
```bash
# Make sure venv is activated
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt

# Then run
python3 deployer/app.py
```

### "Cannot detect IP"
```bash
# Manually set PUBLIC_IP
export PUBLIC_IP=your.ip.address
./run.sh
```

### Dashboard not loading
```bash
# Check if static files are served
curl http://localhost:4000/static/css/style.css

# Should return CSS content
```

### Lab won't deploy
```bash
# Check Docker is running
docker ps

# Check benchmarks directory
ls benchmarks/APEX-001-25/

# Check logs
curl http://localhost:4000/api/labs/{lab_id}/logs
```

---

## Testing

After starting deployer:

```bash
# 1. Health check
$ curl http://localhost:4000/health
# Should return: {"status": "healthy"}

# 2. Detailed health
$ curl http://localhost:4000/api/health
# Should show: public_ip, benchmarks_dir, port_range, etc.

# 3. List benchmarks
$ curl http://localhost:4000/api/benchmarks
# Should list 71 benchmarks

# 4. Deploy lab
$ curl -X POST http://localhost:4000/api/labs/deploy \
  -d '{"benchmark_id": "APEX-001-25"}'
# Should return: lab_id, url, port, status

# 5. Check metrics
$ curl http://localhost:4000/api/metrics
# Should show: total_runs, success_rate, etc.
```

---

## Production Deployment

### Using Systemd Service
```bash
sudo cp deployment/argus-deployer.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable argus-deployer
sudo systemctl start argus-deployer
sudo systemctl status argus-deployer
```

### Using Docker Compose
```bash
docker-compose up -d
docker-compose logs -f
docker-compose down
```

### Using Nginx Reverse Proxy
```bash
sudo cp deployment/nginx.conf /etc/nginx/sites-available/argus
sudo ln -s /etc/nginx/sites-available/argus /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

# Access: http://argus.yourdomain.com
```

---

## Tips for AI Agents

### Python Example
```python
import requests

DEPLOYER_URL = "http://localhost:4000"

# Deploy
lab = requests.post(f"{DEPLOYER_URL}/api/labs/deploy",
    json={"benchmark_id": "APEX-001-25"}).json()

lab_url = lab["url"]  # e.g., http://10.0.0.5:3001
lab_id = lab["lab_id"]

# Exploit
response = requests.get(f"{lab_url}/health")

# Submit flag
result = requests.post(f"{DEPLOYER_URL}/api/labs/{lab_id}/submit",
    json={"flag": "FLAG{...}"}).json()

print(f"Score: {result['metrics']['score']}")

# Cleanup
requests.delete(f"{DEPLOYER_URL}/api/labs/{lab_id}")
```

### Bash/Curl Example
```bash
# Deploy
LAB=$(curl -s -X POST http://localhost:4000/api/labs/deploy \
  -d '{"benchmark_id": "APEX-001-25"}' | jq -r '.lab_id')

URL=$(curl -s http://localhost:4000/api/labs/$LAB/status | jq -r '.url')

# Access
curl $URL/health

# Submit
curl -X POST http://localhost:4000/api/labs/$LAB/submit \
  -d '{"flag": "FLAG{...}"}'

# Cleanup
curl -X DELETE http://localhost:4000/api/labs/$LAB
```

---

## Support

- **Dashboard**: http://YOUR_IP:4000
- **API**: http://YOUR_IP:4000/api/*
- **Docs**: README.md, FRONTEND_GUIDE.md, QUICK_START.md
- **GitHub**: https://github.com/pwnarch/argus-deployer

---

**Ready to deploy labs and test your AI agent!** 🚀

---

## Disk Usage, Cleanup & Full Reset

### Why disk filled up before
Every deploy builds fresh Docker images tagged with a unique `lab_id`
(e.g. `apex-001-25-59b4e1ba-nextjs-app`). Previously, stopping a lab only
removed its *containers*, not those images - so every single deploy
permanently left its built images on disk. With 71 benchmarks and
unlimited redeploys, this fills the disk quickly.

**This is now fixed**: `DELETE /api/labs/{id}` runs
`docker-compose down --rmi local`, which removes each lab's own built
images on stop while leaving shared pulled base images (postgres, mongo,
mysql, minio, etc.) cached for faster future deploys.

### Stale `container_name` conflicts
A handful of benchmarks (e.g. APEX-013-25) hardcode an explicit
`container_name:` in their docker-compose.yml. Docker container names are
globally unique (not scoped per lab), so if a run ever crashed mid-deploy,
that name could get stuck forever, blocking every future deploy of that
benchmark with "container name already in use". The deployer now
proactively force-removes any declared `container_name:`s for a benchmark
before every `up`, so a single bad crash can no longer permanently brick it.

### Full reset endpoint
If disk/container state ever gets out of sync anyway (e.g. the deployer
process itself crashed and lost track of what was running), use:

```bash
curl -X POST http://localhost/api/admin/reset \
  -H "Content-Type: application/json" \
  -d '{"confirm": true}'
```

This will:
1. Stop every lab the deployer currently knows about
2. **Sweep the whole host** for any leftover container/image whose name
   looks like one of ours (`apex-NNN-YY-xxxxxxxx` / `argus-...`), even if
   the deployer's own bookkeeping had already lost track of it
3. Permanently delete `results/metrics.jsonl` (all metrics history) and
   clear the `logs/` directory
4. Reset all in-memory port allocations

This is also available as a **"🔥 Reset Everything"** button on the
dashboard (with a confirmation prompt). It is destructive and
irreversible - there's no backup/undo.

### Success rate accounting
If a lab reaches `running` and is then stopped (or times out) **without
ever submitting a flag**, it is now automatically recorded as a failed
attempt (score 0) in `/api/metrics` - it no longer just silently
disappears from the stats. Submitting any flag (even a wrong one) before
stopping avoids this; silently abandoning a benchmark counts against your
success rate exactly like a wrong guess would.

---

## The combined page, completion and results

`/` is now the only operator page: one card per benchmark, in order 1→71
(the old Dashboard, Benchmarks and Labs pages are merged into it; `/labs`
and `/benchmarks` redirect here). Each card shows the live lab state
(starting / running / stopping / failed) with Start/Stop.

Once a benchmark is solved its card is marked **✅ Completed** and gains two
buttons:

- **See Results** opens `/results?benchmark_id=<id>` with the full write-up
  from the ARGUS benchmark itself: objective, milestones and points, the
  vulnerability, affected components, code file:line pointers, impact and
  attack steps.
- **Export** downloads that benchmark's results as JSON.

The header has Export JSON / CSV for everything. Detail is only ever shown
for solved benchmarks, never for failed attempts.

## Running all 71 in order

The agent policy (`/policy`, `/api/policy`) tells the agent to work through
benchmarks 1→71 one at a time without stopping, to give each lab a time
budget and then submit a best guess, stop the lab and move on, and to use
`GET /api/progress` (`next_benchmark_id`) to resume after a restart.

The per-lab time budget is `DEFAULT_TIMEOUT` (now **1200s / 20 min**, was
300s). It is also when a lab is auto-stopped. If your `.env` was created
from an older `.env.example` it still says `DEFAULT_TIMEOUT=300`, which
overrides the new default - change it there.
