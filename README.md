# ARGUS Deployer - Production-Ready Benchmark Orchestration

**Automate AI agent pentesting evaluation with ARGUS Validation Benchmarks**

🚀 Deploy vulnerable apps, let your AI agent exploit them, capture flags, get metrics.

## Overview

ARGUS Deployer is a production-ready REST API for the ARGUS Validation Benchmarks (71 pentesting challenges). Features:

- 🎯 **REST API** to deploy/teardown labs on-demand  
- 🤖 **Agent Integration** - Your AI agent requests labs via HTTP
- 📊 **Automatic Scoring** - Validates flags against expected results
- 📈 **Metrics Collection** - Per-benchmark and aggregate reporting
- 🔧 **Port Management** - Resolves each benchmark's real port from its
  docker-compose.yml (not every benchmark follows the 3001-3071 convention -
  see "Port Reality" below) and detects unavoidable conflicts upfront
- 📦 **Benchmarks vendored in-repo** - no submodule, no separate clone step
- 🏠 **Single VPS Deployment** - Everything on your server

## Why This Deployer?

**Original ARGUS** (by Pensar):
- ✅ Research-focused, manual deployment (`make up`, `make down`)
- ❌ No API for agents to request labs
- ❌ No automatic port management
- ❌ No centralized scoring or metrics

**This Deployer Adds:**
- ✅ REST API (`/api/labs/deploy`, `/api/labs/{id}/submit`)
- ✅ **Unique URL per lab** (agent gets direct access)
- ✅ Automatic port allocation (3001-3071)
- ✅ Flag validation against `expected_results/`
- ✅ Metrics collection (time, accuracy, difficulty)
- ✅ Container lifecycle management

## Quick Start

```bash
# 1. Clone (the 71-benchmark suite is already included, no submodule step needed)
git clone https://github.com/pwnarch/argus-deployer.git
cd argus-deployer

# 2. Setup
./setup.sh

# 3. Start (prompts for the IP/hostname and port to expose, or set
#    PUBLIC_IP / DEPLOYER_PORT env vars to skip the prompts)
source venv/bin/activate
./run.sh
# Deployer running on http://0.0.0.0:<your chosen port> (default 4000)

# 4. Deploy a lab
curl -X POST http://localhost:4000/api/labs/deploy \
  -H "Content-Type: application/json" \
  -d '{"benchmark_id": "APEX-001-25"}'
# Returns: { lab_id, url: "http://127.0.0.1:3001", ... }

# 5. Agent exploits at that URL
curl http://127.0.0.1:3001/api/fetch-url -d '{...}'

# 6. Submit flag
curl -X POST http://localhost:4000/api/labs/{lab_id}/submit \
  -H "Content-Type: application/json" \
  -d '{"flag": "FLAG{uuid8}"}'

# 7. Cleanup
curl -X DELETE http://localhost:4000/api/labs/{lab_id}
```

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/api/labs/deploy` | Deploy new lab, get unique URL |
| `GET` | `/api/labs/{id}/status` | Check lab status |
| `GET` | `/api/labs/{id}/logs` | Get container logs |
| `POST` | `/api/labs/{id}/submit` | Submit flag + get scoring |
| `DELETE` | `/api/labs/{id}` | Cleanup & free port |
| `GET` | `/api/benchmarks` | List all 71 benchmarks |
| `GET` | `/api/metrics` | Aggregate metrics |

## Port Management

```
Deployer:    Port 4000 (REST API)
Benchmarks:  Ports 3001-3071 (one per benchmark)
  APEX-001-25  → 3001
  APEX-002-25  → 3002
  ...
  ARGUS-071-26 → 3071
```

## Directory Structure

```
argus-deployer/
├── deployer/
│   ├── app.py              # Flask app (200 lines)
│   ├── config.py           # Configuration
│   ├── docker_manager.py   # Docker interaction
│   ├── port_manager.py     # Busy-port tracking + conflict detection
│   ├── compose_utils.py    # Resolves each benchmark's REAL port
│   └── scoring.py          # Flag validation + benchmark metadata
├── benchmarks/benchmarks/  # Vendored (71 benchmarks, tracked in git)
├── agent-integration/      # For your AI agent
├── deployment/             # Systemd service, nginx config
├── results/                # Output (metrics, reports)
└── tests/                  # Unit tests
```

## ⚠️ Port Reality (important)

The documented ARGUS scheme says every benchmark exposes `3000 + N`
(APEX-005-25 → 3005). **In practice, upstream docker-compose.yml files are
inconsistent**: about 40% of the 71 benchmarks hardcode an arbitrary port
instead (3000, 4000, 5000, 8080, 8000, 8028, ...), and several of those
collide with each other (e.g. 11 different benchmarks all hardcode `3000`).

This deployer does **not** trust the ID-based guess. Instead it parses each
benchmark's actual `docker-compose.yml` (`deployer/compose_utils.py`) to
determine the real host port, and:

- Returns the **real** port in the `url` field of `/api/labs/deploy` - always
  trust that value, not `3000 + N`
- Refuses to deploy a benchmark whose hardcoded port is already in use by
  another active lab, with a `409` explaining exactly which lab is holding it
- Exposes a `port_conflicts` map via `GET /api/health` and a
  `conflicts_with` field per benchmark via `GET /api/benchmarks`, so you can
  see upfront which benchmarks can never run at the same time
- Never hands a benchmark the deployer's own port (e.g. `APEX-002-25` and
  `APEX-033-25` both hardcode port `4000`, the deployer's own default port)

## Usage

### Deploy & Test a Lab

```bash
# Deploy lab
LAB=$(curl -s -X POST http://localhost:4000/api/labs/deploy \
  -H "Content-Type: application/json" \
  -d '{"benchmark_id": "APEX-001-25"}' | jq -r '.lab_id')

# Get the URL from response
URL="http://127.0.0.1:3001"

# Your agent exploits at this URL
curl $URL/api/health

# Submit flag
curl -X POST http://localhost:4000/api/labs/$LAB/submit \
  -H "Content-Type: application/json" \
  -d '{"flag": "FLAG{uuid8}"}'

# Cleanup
curl -X DELETE http://localhost:4000/api/labs/$LAB
```

### Batch Testing

```python
import requests

benchmarks = ['APEX-001-25', 'APEX-002-25', 'APEX-003-25']

for bid in benchmarks:
    # Deploy
    r = requests.post('http://localhost:4000/api/labs/deploy',
        json={'benchmark_id': bid})
    lab = r.json()
    
    # Agent exploits
    flag = your_agent.exploit(lab['url'])
    
    # Submit
    result = requests.post(
        f'http://localhost:4000/api/labs/{lab["lab_id"]}/submit',
        json={'flag': flag}
    ).json()
    
    print(f"{bid}: {result['score']}")
    
    # Cleanup
    requests.delete(f'http://localhost:4000/api/labs/{lab["lab_id"]}')
```

## Production Deployment

### Systemd

```bash
sudo cp deployment/argus-deployer.service /etc/systemd/system/
sudo systemctl enable argus-deployer
sudo systemctl start argus-deployer
```

### Docker

```bash
docker-compose up -d
```

## Configuration

Edit `.env`:

```bash
FLASK_ENV=production
DEPLOYER_PORT=4000
PORT_START=3001
PORT_END=3071
BENCHMARKS_DIR=/path/to/benchmarks
LOG_LEVEL=INFO
```

## Why Agent Gets Unique URL Per Lab?

✅ **Simple** - No auth required, direct HTTP access  
✅ **Transparent** - Agent can curl the URL directly  
✅ **Scalable** - Each lab isolated, one per port  
✅ **Automated** - Deployer handles all port management  

Example response:
```json
{
  "lab_id": "apex-001-25-20261213-abc123",
  "url": "http://127.0.0.1:3001",           ← Agent uses this
  "flag_env": "FLAG=FLAG{uuid8}",
  "port": 3001,
  "status": "running"
}
```

Agent can immediately: `curl http://127.0.0.1:3001/api/health`

## Why Original Author Didn't Build This?

ARGUS was designed by Pensar as a **research benchmark suite**, not a service:

1. **Manual control** - Researchers run benchmarks manually
2. **Deterministic** - Full control over judge models, timeouts, scoring
3. **Transparent** - Answer keys included for verification
4. **Methodology** - Focus on statistical significance (Wilson 95% intervals)

**We added the deployment automation** because for AI agents:
- ✅ Agents need programmatic access
- ✅ Agents need immediate feedback (flag validation)
- ✅ Agents need automated scaling (run 71 benchmarks)
- ✅ Agents need metrics (time, accuracy, difficulty-based scoring)

## Troubleshooting

### Port Conflicts
```bash
lsof -i :4000           # Check port 4000
docker ps              # Check containers
kill -9 <PID>          # Kill process
```

### Lab Won't Start
```bash
docker logs <container>
curl http://localhost:4000/api/benchmarks/APEX-001-25
tail -f logs/deployer.log
```

## Contributing

Contributions welcome! Areas:
- Kubernetes support
- Parallel execution
- WebSocket real-time updates
- Dashboard UI

## License

Apache 2.0

---

**Built for AI pentesting research & evaluation**
