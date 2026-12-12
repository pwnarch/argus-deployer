> **Note:** this doc predates vendoring the benchmark suite directly into the repo. Any `git submodule` commands below are obsolete - `benchmarks/benchmarks/` ships with a normal `git clone`, no extra step needed.

# ARGUS Deployer - Troubleshooting Guide

## Common Issues & Solutions

### ImportError: attempted relative import with no known parent package

**Problem:**
```
Traceback (most recent call last):
  File "/home/support/Benchmark/argus-deployer/deployer/app.py", line 21, in <module>
    from deployer.config import Config
ModuleNotFoundError: No module named 'deployer'
```

**Solution:**
Use `python3 -m deployer` instead of direct script execution:

```bash
# ❌ DON'T do this:
python3 deployer/app.py

# ✅ DO this instead:
./run.sh                    # Recommended
# OR
python3 -m deployer
# OR
python3 -m deployer.app
```

---

### ModuleNotFoundError: No module named 'deployer'

**Problem:**
Running from wrong directory or venv not activated

**Solution:**
```bash
# 1. Make sure you're in the right directory
cd argus-deployer

# 2. Activate virtual environment
source venv/bin/activate

# 3. Run the app
./run.sh
```

---

### "Port already in use" error

**Problem:**
```
OSError: [Errno 48] Address already in use
```

**Solution:**
```bash
# 1. Find what's using port 4000
lsof -i :4000

# 2. Kill the process
kill -9 <PID>

# 3. OR change port in .env
nano .env
# Change: DEPLOYER_PORT=8000
# Then restart
./run.sh
```

---

### "Cannot detect public IP" / Always uses 127.0.0.1

**Problem:**
Your server can't reach the internet to auto-detect IP

**Solution:**
Manually set public IP:

```bash
# Option 1: Edit .env
nano .env
# Add: PUBLIC_IP=10.0.0.5
# Then restart

# Option 2: Use environment variable
export PUBLIC_IP=10.0.0.5
./run.sh

# Option 3: Use run.sh interactively
./run.sh
# When prompted: Enter your IP manually (don't press Enter)
```

---

### Docker daemon not found

**Problem:**
```
docker.errors.DockerException: Error while fetching server API version
```

**Solution:**
```bash
# 1. Check if Docker is running
sudo systemctl status docker

# 2. Start Docker if stopped
sudo systemctl start docker

# 3. Add user to docker group (avoid sudo)
sudo usermod -aG docker $USER
newgrp docker

# 4. Verify
docker ps
```

---

### Virtual environment not found

**Problem:**
```
⚠️ Virtual environment not found!
Run: ./setup.sh
```

**Solution:**
```bash
# Create and setup virtual environment
./setup.sh

# This will:
# ✓ Create venv
# ✓ Install dependencies
# ✓ Setup directories
# ✓ Create .env
```

---

### Dependencies installation fails

**Problem:**
```
error: failed to run custom build command for `pydantic-core`
```

**Solution:**
```bash
# 1. Clean pip cache
pip cache purge

# 2. Remove old venv
rm -rf venv

# 3. Reinstall
./setup.sh

# 4. If still fails, set compatibility flag
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1
pip install -r requirements.txt
```

---

### Dashboard not loading in browser

**Problem:**
Blank page or connection refused at http://35.237.5.141:4000

**Solution:**
```bash
# 1. Check if app is running
curl http://localhost:4000/health

# 2. Check firewall
sudo ufw allow 4000

# 3. Check if bound to correct IP
netstat -tlnp | grep 4000

# 4. Check logs for errors
# Look at terminal output where you ran ./run.sh
```

---

### Lab won't deploy

**Problem:**
```
"error": "No available ports"
```

**Solution:**
```bash
# 1. Check if benchmarks directory exists
ls -la benchmarks/

# 2. Check if specific benchmark exists
ls -la benchmarks/APEX-001-25/

# 3. Check Docker is running
docker ps

# 4. Check port range is available
for i in {3001..3010}; do lsof -i :$i; done

# 5. Check logs
curl http://localhost:4000/api/labs/{lab_id}/logs
```

---

### Lab starts but can't access it

**Problem:**
```
curl http://35.237.5.141:3001/health
# Connection refused or timeout
```

**Solution:**
```bash
# 1. Check if container is running
docker ps | grep APEX-001-25

# 2. Check if port is mapped
docker port {container_id}

# 3. Check firewall
sudo ufw allow 3001

# 4. Check if container has network
docker inspect {container_id} | grep Networks

# 5. Try localhost
curl http://127.0.0.1:3001/health
```

---

### Flag submission always fails

**Problem:**
```
"flag_valid": false  (even though flag is correct)
```

**Solution:**
```bash
# 1. Check flag format (must be FLAG{...})
# Format: FLAG{uuid8} where uuid8 is 8-character hex

# 2. Check exact flag value
curl http://localhost:4000/api/labs/{lab_id}/status | grep flag

# 3. Make sure flag hasn't been randomized
# Flags are randomized per deployment, so:
# - Each lab has DIFFERENT flag
# - Can't reuse same flag twice
# - Must extract flag from actual lab response

# 4. Example correct submission:
curl -X POST http://localhost:4000/api/labs/{lab_id}/submit \
  -H "Content-Type: application/json" \
  -d '{"flag": "FLAG{a1b2c3d4}"}'
```

---

### Benchmarks not loading

**Problem:**
```
curl http://localhost:4000/api/benchmarks
# Returns empty or error
```

**Solution:**
```bash
# 1. Initialize benchmarks submodule
git submodule update --init --recursive

# 2. Check benchmarks directory
ls benchmarks/
# Should show: APEX-001-25, APEX-002-25, ... ARGUS-071-26

# 3. Check specific benchmark structure
ls benchmarks/APEX-001-25/
# Should have: src/, expected_results/, solve.py, etc.

# 4. If submodule failed:
# Option A: Clone benchmarks manually
git clone https://github.com/pensarai/argus-validation-benchmarks.git benchmarks

# Option B: Update .gitmodules
cat .gitmodules
# Should have: url = https://github.com/pensarai/argus-validation-benchmarks.git
```

---

### Metrics not saving

**Problem:**
```
results/metrics.jsonl not updating
```

**Solution:**
```bash
# 1. Check results directory exists
ls -la results/

# 2. Check permissions
chmod -R 755 results/

# 3. Check if file is writable
touch results/metrics.jsonl
# Should succeed

# 4. Submit a flag and check
curl -X POST http://localhost:4000/api/labs/{id}/submit \
  -d '{"flag": "FLAG{test}"}'

# 5. View metrics
cat results/metrics.jsonl
```

---

### Git submodule issues

**Problem:**
```
fatal: unable to access 'https://github.com/pensarai/argus-validation-benchmarks.git/'
```

**Solution:**
```bash
# 1. Check internet connectivity
ping github.com

# 2. Try again
git submodule update --init --recursive

# 3. If still fails, clone manually
cd argus-deployer
git clone https://github.com/pensarai/argus-validation-benchmarks.git benchmarks

# 4. Verify
ls benchmarks/APEX-001-25/
```

---

### Python 3.14 compatibility issues

**Problem:**
```
error: the configured Python interpreter version (3.14) is newer than PyO3's maximum supported version (3.13)
```

**Solution:**
Already fixed! The setup.sh includes:
```bash
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1
```

If you still see this error:
```bash
# 1. Clean everything
rm -rf venv
pip cache purge

# 2. Reinstall with flag
export PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1
./setup.sh

# 3. Verify .env has the flag
grep PYO3_USE_ABI3_FORWARD_COMPATIBILITY .env
```

---

### Help! Nothing works!

**Nuclear option** - Start completely fresh:

```bash
# 1. Go to repo
cd argus-deployer

# 2. Reset everything
git status
git clean -fd
git reset --hard HEAD

# 3. Update from GitHub
git pull origin main
git submodule update --init --recursive

# 4. Remove venv
rm -rf venv

# 5. Run setup
./setup.sh

# 6. Try running
source venv/bin/activate
./run.sh
```

---

### Still stuck?

Check these files:
- **RUN_GUIDE.md** - Complete guide with examples
- **FRONTEND_GUIDE.md** - Dashboard documentation
- **COMBINED_GUIDE.md** - Full workflow explanation
- **QUICK_START.md** - Quick reference
- **DEPLOYMENT_ANSWERS.md** - Your questions answered

Or check the GitHub repo:
- **Issues**: https://github.com/pwnarch/argus-deployer/issues
- **Discussions**: https://github.com/pwnarch/argus-deployer/discussions

---

**Common mistakes to avoid:**

❌ Running `python3 deployer/app.py` directly
✅ Use `./run.sh` or `python3 -m deployer`

❌ Not activating virtual environment
✅ Always `source venv/bin/activate` first

❌ Running from wrong directory
✅ Make sure you're in `argus-deployer` root

❌ Not initializing benchmarks submodule
✅ Run `git submodule update --init --recursive`

❌ Firewall blocking ports
✅ Open port 4000 and 3001-3071 with `sudo ufw allow`

---

**Success indicators:**

✅ Dashboard loads at http://YOUR_IP:4000
✅ Health check returns: `{"status": "healthy"}`
✅ Can deploy lab via API
✅ Lab URL is accessible
✅ Metrics save after flag submission
✅ No errors in terminal

Good luck! 🚀
