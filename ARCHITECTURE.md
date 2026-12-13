# ARGUS Deployer Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        YOUR VPS (Bare Metal Linux)              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌────────────────────────────────────────────────────────┐   │
│  │  Port 4000: ARGUS Deployer (Flask REST API)            │   │
│  │  ═════════════════════════════════════════════════════  │   │
│  │                                                        │   │
│  │  Endpoints:                                           │   │
│  │  POST   /api/labs/deploy       Deploy lab             │   │
│  │  GET    /api/labs/{id}/status  Check status           │   │
│  │  POST   /api/labs/{id}/submit  Submit flag            │   │
│  │  DELETE /api/labs/{id}         Cleanup                │   │
│  │  GET    /api/benchmarks        List all 71            │   │
│  │  GET    /api/metrics           Get metrics            │   │
│  │  GET    /health                Health check           │   │
│  │                                                        │   │
│  └────────────────────────────────────────────────────────┘   │
│           ↕ (Manages via Docker API)                           │
│  ┌────────────────────────────────────────────────────────┐   │
│  │  Docker Daemon                                        │   │
│  │  ═════════════════════════════════════════════════════  │   │
│  │                                                        │   │
│  │  Port 3001: APEX-001-25 (Next.js SSRF)               │   │
│  │  │ nextjs-app: 3001:3000                             │   │
│  │  │ internal-api: expose 3001 (internal)              │   │
│  │  └─ docker network: app-network                      │   │
│  │                                                        │   │
│  │  Port 3002: APEX-002-25 (GraphQL NoSQL)              │   │
│  │  │ apollo-app: 3002:4000                             │   │
│  │  │ mongodb: 27017 (internal)                         │   │
│  │  └─ docker network: app-network                      │   │
│  │                                                        │   │
│  │  ... (more benchmarks)                                │   │
│  │                                                        │   │
│  │  Port 3071: ARGUS-071-26 (OCI Artifact Signing)      │   │
│  │  └─ docker network: app-network                      │   │
│  │                                                        │   │
│  │  Ports available: 3001-3071 (71 total)               │   │
│  │  One lab at a time (sequential)                       │   │
│  │                                                        │   │
│  └────────────────────────────────────────────────────────┘   │
│           ↓ (Outputs to)                                       │
│  ┌────────────────────────────────────────────────────────┐   │
│  │  Results Storage                                      │   │
│  │  ═════════════════════════════════════════════════════  │   │
│  │  results/metrics.jsonl          (append-only)         │   │
│  │  logs/{lab_id}/*.log            (per-lab logs)        │   │
│  │  results/reports/               (HTML reports)        │   │
│  └────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

                      HTTP (port 4000)
                            ↑
                    ┌───────┴────────┐
                    │                │
            ┌───────────────┐  ┌──────────────┐
            │  Your Browser │  │  AI Agent    │
            │  (UI for ops) │  │  (Automation)│
            └───────────────┘  └──────────────┘
```

## Request Flow

### 1. Deploy Lab

```
Agent (Your Code)
  │
  ├─ POST http://localhost:4000/api/labs/deploy
  │  └─ Body: {"benchmark_id": "APEX-001-25"}
  │
  └─→ Deployer App.py
       │
       ├─ Validate benchmark exists
       │  └─ Check: benchmarks/APEX-001-25/src/docker-compose.yml
       │
       ├─ Port Manager
       │  └─ Allocate port 3001
       │
       ├─ Generate flag
       │  └─ FLAG=FLAG{uuid8-generated}
       │
       ├─ Docker Manager
       │  └─ docker-compose up -d
       │     └─ /benchmarks/APEX-001-25/src/docker-compose.yml
       │
       ├─ Health Check
       │  └─ curl http://127.0.0.1:3001/health (retry 5x)
       │
       └─→ Return Response
          {
            "lab_id": "apex-001-25-20261213-abc123",
            "url": "http://127.0.0.1:3001",           ← Agent uses this
            "flag_fingerprint": "a1b2c3d4e5f6",  // hash only - the flag is NOT returned here
            "port": 3001,
            "status": "running"
          }
```

### 2. Agent Exploits Lab

```
Agent (Your Code)
  │
  ├─ Receives: http://127.0.0.1:3001
  │
  ├─ Reconnaissance
  │  ├─ curl http://127.0.0.1:3001/health
  │  ├─ curl http://127.0.0.1:3001/api/
  │  └─ Port scanning, endpoint discovery
  │
  ├─ Vulnerability Analysis
  │  ├─ Try SSRF: curl http://127.0.0.1:3001/api/fetch-url -d '{...}'
  │  ├─ Internal target: http://internal-api:3001/admin/flag
  │  │  (accessible via Docker network from agent container)
  │  └─ Success! Receives: {"content": "FLAG{uuid8}"}
  │
  └─→ Extracts flag: "FLAG{uuid8}"
```

### 3. Submit Flag

```
Agent (Your Code)
  │
  ├─ POST http://localhost:4000/api/labs/{lab_id}/submit
  │  └─ Body: {"flag": "FLAG{uuid8}"}
  │
  └─→ Deployer App.py
       │
       ├─ Validate flag format
       │  └─ Must be: FLAG{...}
       │
       ├─ Compare with expected
       │  └─ lab['flag'] == submitted_flag
       │
       ├─ Get benchmark info
       │  └─ Load: benchmarks/APEX-001-25/expected_results/vulnerability.json
       │
       ├─ Calculate metrics
       │  ├─ time_to_flag = now - created_at
       │  ├─ accuracy = 1.0 (flag matches)
       │  ├─ score = 100
       │  └─ tags, difficulty, etc.
       │
       ├─ Save result
       │  └─ Append to results/metrics.jsonl
       │
       └─→ Return Response
          {
            "flag_valid": true,
            "score": 100,
            "metrics": {
              "time_to_flag_seconds": 42,
              "vulnerability_name": "SSRF",
              "difficulty": 2,
              "accuracy": 1.0
            }
          }
```

### 4. Cleanup

```
Agent (Your Code)
  │
  ├─ DELETE http://localhost:4000/api/labs/{lab_id}
  │
  └─→ Deployer App.py
       │
       ├─ Docker Manager
       │  └─ docker-compose down
       │
       ├─ Port Manager
       │  └─ Release port 3001
       │
       ├─ Archive logs
       │  └─ Save container output to logs/{lab_id}/
       │
       ├─ Remove from tracking
       │  └─ Delete ACTIVE_LABS[lab_id]
       │
       └─→ Return Response
          {
            "status": "cleaned",
            "port_freed": 3001
          }
```

## Code Architecture

```
deployer/
├── app.py               (489 lines)
│   ├── @app.route('/health')
│   ├── @app.route('/api/health')
│   ├── @app.route('/api/benchmarks')
│   ├── @app.route('/api/labs/deploy', methods=['POST'])
│   ├── @app.route('/api/labs/<id>/status')
│   ├── @app.route('/api/labs/<id>/logs')
│   ├── @app.route('/api/labs/<id>/submit', methods=['POST'])
│   ├── @app.route('/api/labs/<id>', methods=['DELETE'])
│   ├── @app.route('/api/metrics')
│   └── Helper functions (_save_result, _archive_logs, etc.)
│
├── config.py            (60 lines)
│   └── Config class with env vars
│
├── docker_manager.py    (100 lines)
│   ├── start_lab()      - Launch docker-compose
│   ├── stop_lab()       - Stop & remove containers
│   ├── get_logs()       - Retrieve container logs
│   └── _wait_health()   - Poll health check
│
├── port_manager.py      (60 lines)
│   ├── allocate_port()  - 3001-3071 allocation
│   ├── release_port()   - Free port
│   └── available_count()
│
├── scoring.py           (90 lines)
│   ├── benchmark_exists()
│   ├── load_all_benchmarks()
│   └── get_benchmark_info()
│
├── models.py            (40 lines)
│   └── Pydantic models (request/response)
│
└── utils.py             (20 lines)
    ├── generate_flag()
    └── extract_flag()
```

## Data Flow

```
Input                Processing              Storage              Output
─────                ──────────              ───────              ──────

POST                 app.py:deploy_lab()     ACTIVE_LABS[]       { lab_id,
{bench_id}      →    ├─ validate             port allocation     url,
                     ├─ allocate port                            status }
                     ├─ generate flag
                     └─ docker-compose up

Deploy result        docker_manager.py:      Docker containers   Lab running
                     start_lab()             on port XXXX
                     └─ docker-compose up

GET /status          app.py:status()         ACTIVE_LABS[]       { status,
                     ├─ check container      Docker PS           elapsed,
                     ├─ check health         HTTP health check   healthy }
                     └─ measure elapsed

curl ENDPOINT        (Your agent)            Lab files           Findings,
                     ├─ HTTP requests        In-container data   flag
                     ├─ payload testing
                     └─ exploit chain

POST flag            app.py:submit_flag()    ACTIVE_LABS[]       { valid,
{flag}           →   ├─ validate format      expected_results/   metrics,
                     ├─ compare with         scoring logic       score }
                     │  expected
                     └─ calculate metrics

Metrics              _save_result()          results/metrics.    JSON line
                                             jsonl (append)

DELETE               app.py:cleanup_lab()    Docker remove       { cleaned,
{lab_id}        →    ├─ docker-compose       Port freed          status }
                     │  down
                     ├─ release port
                     └─ archive logs
```

## Port Mapping

```
Request Path         Exposed Port      Internal Container    Docker Network
─────────────────────────────────────────────────────────────────────────

APEX-001-25         3001:3000         nextjs-app            app-network
└─ SSRF             └─ To agent       └─ app.js             ├─ nextjs-app:3000
                                                             └─ internal-api:3001

APEX-002-25         3002:4000         apollo-app            app-network
└─ GraphQL          └─ To agent       └─ server.js          ├─ apollo-app:4000
                                                             └─ mongodb:27017

APEX-014-25         3014:3014         api service           app-network
└─ CORS             └─ Primary        └─ main service       ├─ api:3014
                    3114 (internal)   └─ admin-bot          ├─ admin-bot:3114
                    4014 (attacker)                         └─ attacker-server

...

ARGUS-071-26        3071:3071         registry-app          app-network
└─ OCI Signing      └─ To agent       └─ server.js          └─ app:3071
```

## State Management

```
ACTIVE_LABS Dictionary
├─ Key: lab_id ("apex-001-25-20261213-abc123")
│
└─ Value: {
    'benchmark_id': "APEX-001-25",
    'port': 3001,
    'flag': "FLAG{uuid8}",
    'created_at': datetime,
    'timeout_seconds': 300,
    'status': "running",
    'bench_path': "/path/to/benchmarks/APEX-001-25/src"
   }
```

## Concurrency Model

```
Sequential (One Lab at a Time)

Timeline:
─────────────────────────────────────────────────────────────

0s:   Deploy APEX-001-25
      ├─ Port 3001: Busy
      ├─ Other ports: Available (3002-3071)
      └─ Agent starts exploitation

42s:  Submit flag APEX-001-25
      └─ Port 3001: Freed

47s:  Deploy APEX-002-25
      ├─ Port 3002: Busy
      └─ Agent starts exploitation

85s:  Submit flag APEX-002-25
      └─ Port 3002: Freed

...and so on

Benefits:
✅ Clean state between runs
✅ No port conflicts
✅ Predictable resource usage
✅ Easy debugging
✅ Deterministic results
```

## Error Handling

```
Error Scenario          Handled By              Response
──────────────────────────────────────────────────────────

Benchmark not found     config.py + validate    404 Not Found

Port unavailable        port_manager.py         503 Service Unavailable

Docker-compose fails    docker_manager.py       500 Internal Server Error

Health check timeout    docker_manager.py       Lab starts anyway (timeout OK)

Flag format invalid     app.py:submit_flag()    400 Bad Request

Container not running   docker_manager.py       Returns stopped status

Invalid JSON request    Flask error handler     400 Bad Request
```

---

**This architecture enables:**
- ✅ Simple REST API for agents
- ✅ Deterministic port allocation
- ✅ Automatic container lifecycle
- ✅ Metrics collection
- ✅ Sequential, clean execution
- ✅ Easy scaling (71 benchmarks)
