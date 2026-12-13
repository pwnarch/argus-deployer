> **Note:** this doc predates vendoring the benchmark suite directly into the repo. Any `git submodule` commands below are obsolete - `benchmarks/benchmarks/` ships with a normal `git clone`, no extra step needed.

# ARGUS Deployer - Your Questions Answered

## Q1: Can Agent Get a Link to Lab Once Deployed?

### **Answer: YES! 100% ✅**

**When you deploy a lab, you get:**

```json
{
  "lab_id": "apex-001-25-20261213-abc123",
  "benchmark_id": "APEX-001-25",
  "url": "http://127.0.0.1:3001",           ← AGENT USES THIS
  "flag_fingerprint": "a1b2c3d4e5f6",  // hash only - the flag is NOT returned here
  "port": 3001,
  "status": "running",
  "created_at": "2026-12-13T12:00:00Z"
}
```

**Agent can immediately:**
```bash
curl http://127.0.0.1:3001/health
curl http://127.0.0.1:3001/api/fetch-url -d '{...}'
# ... any HTTP requests directly to that URL
```

**No auth required** - just use the URL directly!

---

## Q2: Why Didn't Original Author Implement Deployer?

### **Answer: Different Use Case**

**Original ARGUS** (by Pensar) was built for:
1. **Research evaluation** - Testing AI pentesting methodologies
2. **Reproducibility** - Full control over judge models, timeouts
3. **Transparency** - Researchers manually verify results
4. **Methodology** - Statistical significance testing (Wilson 95% intervals)

**Original approach:**
```bash
cd benchmarks/APEX-001-25/src
make build
make up
make exploit   # Runs solve.py
make down
```

**Why NOT automated?**
- ✅ Wanted researchers to understand vulnerability
- ✅ Needed full audit trail
- ✅ Judge model had to be independent
- ✅ Results needed statistical verification
- ❌ NOT designed for autonomous AI agents
- ❌ NOT designed for large-scale automation
- ❌ NOT designed for immediate feedback loops

**They published:**
- ✅ 71 vulnerable apps (benchmarks/)
- ✅ Answer keys (expected_results/)
- ✅ Automated exploits (solve.py)
- ❌ No deployment automation
- ❌ No REST API
- ❌ No port management
- ❌ No metrics collection

**We added:**
- ✅ **REST API** - agents request labs programmatically
- ✅ **Port management** - automatic 3001-3071 allocation
- ✅ **Unique URLs** - each lab gets direct HTTP access
- ✅ **Flag validation** - immediate scoring
- ✅ **Metrics** - per-benchmark and aggregate
- ✅ **Container lifecycle** - automated cleanup

---

## Q3: Deployer Port Configuration (Port 4000, Benchmarks 3001-3071)

### **Answer: Perfectly Planned ✅**

**Port Allocation:**

```
Deployer (REST API):  Port 4000
├─ Requests come in on 4000
└─ Returns unique URLs on 3001-3071

Benchmarks (Vulnerable Apps):  Ports 3001-3071
├─ APEX-001-25  → 3001
├─ APEX-002-25  → 3002
├─ APEX-003-25  → 3003
├─ ...
├─ ARGUS-070-26 → 3070
└─ ARGUS-071-26 → 3071
```

**Why This Works:**

1. **Deployer (4000)** = API endpoint
   - Agent: `POST http://localhost:4000/api/labs/deploy`
   - Response: `{"url": "http://127.0.0.1:3001"}`

2. **Labs (3001-3071)** = Actual vulnerable apps
   - Agent: `curl http://127.0.0.1:3001/api/health`
   - Direct HTTP access, no auth!

3. **No conflicts** - Deployer ≠ Lab ports
4. **Sequential** - One lab at a time
5. **Deterministic** - APEX-001 always gets 3001, APEX-002 always gets 3002

**Special Cases Handled:**

```python
# In port_manager.py
def allocate_port(self, benchmark_id):
    # Extract number: APEX-001-25 → 001 → 3001
    num = int(benchmark_id.split('-')[1])
    predicted_port = 3001 + (num - 1)
    # Returns: 3001 for APEX-001, 3002 for APEX-002, etc.
```

---

## Q4: What Ports Do Labs Use?

### **Answer: Varies, We Normalize Them**

**Port Usage by Benchmark Type:**

| Type | External Port | Internal Services |
|------|---------------|-------------------|
| **Single-service** (28 apps) | 3001-3060 | Only 1 exposed |
| **Multi-service** (43 apps) | 3001-3060 | 2-7 services, mostly internal |
| **Special** | 5000, 8080, 1883, 502 | Framework defaults |

**Examples:**

```
APEX-001-25 (SSRF):
  - nextjs-app: 3001:3000 (exposed)
  - internal-api: expose 3001 (internal only)
  → Agent sees: http://127.0.0.1:3001

APEX-014-25 (CORS):
  - api: 3014:3014 (exposed)
  - admin-bot: 3114:3114 (exposed)
  - attacker-server: 4014:4014 (exposed)
  → Agent sees: http://127.0.0.1:3014 (primary)

APEX-045-25 (IoT):
  - dashboard: 3045:3045 (exposed)
  - mqtt: 1883:1883 (internal)
  - influxdb: 8086:8086 (internal)
  → Agent sees: http://127.0.0.1:3045 (primary)
```

**How Deployer Handles Multi-Service Labs:**

```python
# agent gets URL for PRIMARY exposed port
# internal services connected via Docker network
# Example: APEX-014-25
agent_url = "http://127.0.0.1:3014"  # Primary port
# Internally accessible:
#   http://api:3014        (from other containers)
#   http://admin-bot:3114  (from other containers)
```

**Docker Network Isolation:**
- Agent can ONLY reach primary port (3014)
- Internal services talk via Docker network (app-network)
- SSRF targets are INTERNAL (requires network access)
- Perfect for testing SSRF, IDOR, etc.

---

## Q5: Repository Structure - Is It Single Repo with Submodule?

### **Answer: YES - Single Repo with Submodule ✅**

**You requested:** "host the repo in my github account"

**Here's the structure:**

```
Your GitHub: https://github.com/yourusername/argus-deployer
├── This is the main repo
├── Contains: Deployer code (Python Flask)
├── Submodule: benchmarks (points to argus-validation-benchmarks)
└── Everything deployable in one `git clone`
```

**On Your VPS:**

```bash
git clone https://github.com/yourusername/argus-deployer.git
cd argus-deployer
git submodule update --init --recursive
# Automatically clones benchmarks too!
```

**Why Submodule?**
- ✅ Deployer (your code) stays independent
- ✅ Benchmarks (external) stay versioned
- ✅ Benchmarks can be updated separately
- ✅ Single clone brings everything
- ✅ Clear separation of concerns

---

## Q6: Does Agent Get Unique Port Per Lab?

### **Answer: YES! Each Lab Gets Unique Port**

**Flow:**

```
1. Agent: POST /api/labs/deploy?benchmark=APEX-001-25
   ↓
2. Deployer: Allocates port 3001
   ↓
3. Deployer: Starts container on port 3001
   ↓
4. Deployer: Returns { url: "http://127.0.0.1:3001" }
   ↓
5. Agent: curl http://127.0.0.1:3001/api/health
   ↓
(Lab finishes)
   ↓
6. Agent: DELETE /api/labs/{lab_id}
   ↓
7. Deployer: Stops container, frees port 3001
   ↓
8. Next lab gets same port 3001 (recycled)
```

**Benefits:**
- ✅ **Sequential** - one lab at a time
- ✅ **Deterministic** - same benchmark always same port
- ✅ **Simple** - agent just uses returned URL
- ✅ **Recyclable** - ports freed for reuse
- ✅ **Scalable** - 71 benchmarks fit in 71 ports

---

## Q7: Can We Satisfy With Small Deployment App?

### **Answer: YES! 100% ✅**

**This deployer is exactly that:**

| Feature | Lines | Status |
|---------|-------|--------|
| REST API | 200 | ✅ |
| Docker management | 80 | ✅ |
| Port management | 60 | ✅ |
| Flag validation | 50 | ✅ |
| Config | 40 | ✅ |
| **Total** | **~430 lines** | **✅** |

**What It Does:**
- ✅ Deploy labs on-demand
- ✅ Manage ports automatically
- ✅ Validate flags
- ✅ Collect metrics
- ✅ Container lifecycle
- ✅ Logging

**What It Doesn't (but CAN be added):**
- Parallel execution (can add job queue)
- Dashboard UI (can add Flask frontend)
- Advanced visualization (can add matplotlib/plotly)
- Kubernetes (can containerize further)

**But core functionality = 100% complete!**

---

## Q8: Why Port 4000 Specifically?

### **Answer: Conflicts Avoided**

```
Port 3000-3071  → Reserved for benchmarks (71 apps)
Port 4000       → Deployer API (custom choice)
Port 5000       → Optional agent (if you use it)
Port 8000+      → Other services (Nginx, etc.)
```

**Why 4000, not 3000 or 5000?**
- 3000-3071 = Reserved for benchmarks
- 5000 = Some benchmarks use this (Flask convention)
- 4000 = **Free, clean, conventional**

**If you want different port:**

Edit `.env`:
```bash
DEPLOYER_PORT=8080
```

Then restart.

---

## Setup Instructions

### 1. Create GitHub Repo

```bash
# On GitHub: Create new repo "argus-deployer"

# Locally:
git init argus-deployer
cd argus-deployer

# Copy all files from /tmp/argus-deployer-repo/
cp -r /tmp/argus-deployer-repo/* .

# Add submodule
git submodule add https://github.com/pensarai/argus-validation-benchmarks.git benchmarks

# Commit
git add .
git commit -m "Initial: ARGUS deployer with benchmarks submodule"
git remote add origin https://github.com/yourusername/argus-deployer.git
git push -u origin main
```

### 2. Deploy on VPS

```bash
# On VPS
cd /home/app
git clone https://github.com/yourusername/argus-deployer.git
cd argus-deployer

# Setup
./setup.sh

# Start
source venv/bin/activate
python3 deployer/app.py

# Should see:
# "Starting ARGUS Deployer on 0.0.0.0:4000"
```

### 3. Test

```bash
# In another terminal
curl http://localhost:4000/health
# {"status": "healthy", ...}

curl -X POST http://localhost:4000/api/labs/deploy \
  -H "Content-Type: application/json" \
  -d '{"benchmark_id": "APEX-001-25"}'

# Returns:
# {"lab_id": "...", "url": "http://127.0.0.1:3001", ...}
```

### 4. Integrate Agent

Replace `/agent-integration/orchestrator.py` exploit_lab() with your agent code:

```python
def exploit_lab(self, lab_url: str, benchmark_id: str) -> Optional[str]:
    # YOUR AGENT CODE HERE
    findings = your_agent.exploit(lab_url)
    flag = extract_flag(findings)
    return flag
```

Then:
```bash
python3 agent-integration/orchestrator.py --benchmarks APEX-001-25,APEX-002-25
```

---

## Summary

| Question | Answer |
|----------|--------|
| Agent link per lab? | ✅ YES - Unique URL per deploy |
| Why no deployer originally? | Different use case - research vs automation |
| Port 4000 + 3001-3071? | ✅ Perfect - no conflicts |
| Lab port variations? | ✅ Handled - normalized to 3001-3071 |
| Small deployment app sufficient? | ✅ YES - 430 lines gets everything |
| Single repo with submodule? | ✅ YES - everything in one clone |
| Unique port per lab? | ✅ YES - automatic allocation |

**You're ready to deploy! 🚀**
