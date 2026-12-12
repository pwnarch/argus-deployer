# Quick Start - ARGUS Deployer on Your VPS

## 5 Minute Setup

### Step 1: Clone Repository

```bash
cd /home/app
git clone https://github.com/yourusername/argus-deployer.git
cd argus-deployer

# Initialize benchmarks submodule (71 benchmarks)
git submodule update --init --recursive
```

### Step 2: Setup Environment

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env if you want custom ports/paths
```

### Step 3: Start Deployer

```bash
# Terminal 1: Start deployer
python3 deployer/app.py
# Output: "Starting ARGUS Deployer on 0.0.0.0:4000"
```

### Step 4: Test API

```bash
# Terminal 2: Test deployer

# Health check
curl http://localhost:4000/health

# Deploy a lab
LAB=$(curl -s -X POST http://localhost:4000/api/labs/deploy \
  -H "Content-Type: application/json" \
  -d '{"benchmark_id": "APEX-001-25"}' | jq -r '.lab_id')

echo "Lab ID: $LAB"
echo "Lab URL: http://127.0.0.1:3001"

# Check status
curl http://localhost:4000/api/labs/$LAB/status

# Test the vulnerable app
curl http://127.0.0.1:3001/api/health

# Submit a flag (placeholder)
curl -X POST http://localhost:4000/api/labs/$LAB/submit \
  -H "Content-Type: application/json" \
  -d '{"flag": "FLAG{test-uuid8}"}'

# Cleanup
curl -X DELETE http://localhost:4000/api/labs/$LAB
```

## Production Deployment

### Option 1: Systemd Service

```bash
# Copy service file
sudo cp deployment/argus-deployer.service /etc/systemd/system/

# Edit user/paths if needed
sudo nano /etc/systemd/system/argus-deployer.service

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable argus-deployer
sudo systemctl start argus-deployer

# Monitor
sudo journalctl -u argus-deployer -f
```

### Option 2: Docker Compose

```bash
# Start
docker-compose up -d

# Logs
docker-compose logs -f

# Stop
docker-compose down
```

### Option 3: Reverse Proxy (Nginx)

```bash
# Copy nginx config
sudo cp deployment/nginx.conf /etc/nginx/sites-available/argus

# Enable
sudo ln -s /etc/nginx/sites-available/argus /etc/nginx/sites-enabled/

# Test and reload
sudo nginx -t
sudo systemctl reload nginx

# Access via: http://argus.yourdomain.com
```

## Integration with Your AI Agent

### Python Example

```python
import requests
import time

# Configuration
DEPLOYER_URL = "http://localhost:4000"
BENCHMARK_ID = "APEX-001-25"

# 1. Deploy lab
lab = requests.post(f"{DEPLOYER_URL}/api/labs/deploy", 
    json={"benchmark_id": BENCHMARK_ID}).json()

lab_id = lab["lab_id"]
lab_url = lab["url"]

print(f"✅ Lab deployed: {lab_url}")

# 2. Your agent exploits the lab
# Replace with your actual agent code
print(f"🤖 Agent starting exploitation...")
# findings = your_agent.exploit(lab_url)
# flag = extract_flag(findings)

# For testing, use a placeholder
flag = "FLAG{test-uuid}"

# 3. Submit flag
result = requests.post(f"{DEPLOYER_URL}/api/labs/{lab_id}/submit",
    json={"flag": flag}).json()

print(f"✅ Flag submission: {result['flag_valid']}")
print(f"   Score: {result['metrics']['score']}/100")
print(f"   Time: {result['metrics']['time_to_flag_seconds']}s")

# 4. Cleanup
requests.delete(f"{DEPLOYER_URL}/api/labs/{lab_id}")
print(f"🧹 Cleaned up {lab_id}")
```

### Batch Testing

```bash
python3 agent-integration/orchestrator.py \
  --benchmarks APEX-001-25,APEX-002-25,APEX-003-25 \
  --output results.json \
  --verbose
```

## Troubleshooting

### Deployer won't start

```bash
# Check Docker
docker ps

# Check ports
lsof -i :4000

# Check logs
tail -f deployer.log
```

### Lab won't deploy

```bash
# Check benchmarks loaded
curl http://localhost:4000/api/benchmarks

# Check specific benchmark
ls benchmarks/APEX-001-25/src/docker-compose.yml

# Manual test
cd benchmarks/APEX-001-25/src
make build
make up
make health
make down
```

### Flag submission fails

```bash
# Check container logs
curl http://localhost:4000/api/labs/{lab_id}/logs

# Check format
# Should be: FLAG{...}

# Verify scoring
curl http://localhost:4000/api/metrics
```

## Directory Structure

```
argus-deployer/
├── deployer/              # Flask REST API
│   ├── app.py            # Main endpoints (489 lines)
│   ├── config.py         # Configuration
│   ├── docker_manager.py # Docker interaction
│   ├── port_manager.py   # Port allocation (3001-3071)
│   ├── scoring.py        # Flag validation
│   └── utils.py          # Helpers
│
├── agent-integration/     # For your AI agent
│   └── orchestrator.py   # Control loop template
│
├── benchmarks/           # Submodule - 71 benchmarks
│   ├── APEX-001-25/
│   ├── APEX-002-25/
│   └── ...
│
├── deployment/           # Production deployment
│   ├── argus-deployer.service
│   └── nginx.conf
│
├── results/              # Output
│   └── metrics.jsonl
│
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── Makefile
```

## API Reference

### Deploy Lab
```bash
curl -X POST http://localhost:4000/api/labs/deploy \
  -H "Content-Type: application/json" \
  -d '{"benchmark_id": "APEX-001-25", "timeout_seconds": 300}'

# Response:
# {
#   "lab_id": "apex-001-25-20261213-abc123",
#   "url": "http://127.0.0.1:3001",
#   "status": "running"
# }
```

### Get Lab Status
```bash
curl http://localhost:4000/api/labs/{lab_id}/status
```

### Submit Flag
```bash
curl -X POST http://localhost:4000/api/labs/{lab_id}/submit \
  -H "Content-Type: application/json" \
  -d '{"flag": "FLAG{...}"}'
```

### Delete Lab
```bash
curl -X DELETE http://localhost:4000/api/labs/{lab_id}
```

### Get Metrics
```bash
curl http://localhost:4000/api/metrics
```

## Environment Variables

Edit `.env`:

```bash
FLASK_ENV=production
DEPLOYER_HOST=0.0.0.0
DEPLOYER_PORT=4000
LOG_LEVEL=INFO
BENCHMARKS_DIR=/home/app/argus-deployer/benchmarks
PORT_START=3001
PORT_END=3071
DEFAULT_TIMEOUT=300
```

## Performance Notes

- **Deployment time**: 20-40 seconds per lab (Docker startup)
- **Exploitation time**: Varies by benchmark difficulty
- **Cleanup time**: 5-10 seconds
- **Total cycle time**: ~60-120 seconds per lab
- **Max concurrent**: 1 lab at a time (sequential)
- **Ports available**: 71 (3001-3071)

## Next Steps

1. ✅ Deploy deployer on VPS
2. ✅ Test with 3-5 benchmarks (APEX-001-25, APEX-002-25, APEX-003-25)
3. ✅ Integrate your AI agent
4. ✅ Run full suite (71 benchmarks)
5. ✅ Collect metrics and generate reports

## Support

- **Docs**: See README.md
- **Questions**: Check DEPLOYMENT_ANSWERS.md
- **Code**: See deployer/*.py

---

**Ready to deploy? Let's go! 🚀**
