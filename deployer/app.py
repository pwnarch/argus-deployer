"""
ARGUS Deployer - REST API for ARGUS Validation Benchmarks
Handles lab deployment, teardown, flag validation, and metrics collection
"""

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import os
import json
import uuid
import logging
import threading
import time
from pathlib import Path
from datetime import datetime, timezone
import docker

# Try absolute imports first (works with `python -m deployer`),
# fall back to relative imports (works when imported as a package)
try:
    from deployer.config import Config
    from deployer.docker_manager import DockerManager
    from deployer.port_manager import PortManager
    from deployer.scoring import Scorer
except ImportError:
    from .config import Config
    from .docker_manager import DockerManager
    from .port_manager import PortManager
    from .scoring import Scorer

# Setup logging
logging.basicConfig(
    level=os.getenv('LOG_LEVEL', 'INFO'),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__, template_folder='templates', static_folder='static', static_url_path='/static')
CORS(app)

# Load configuration
config = Config()

# Initialize managers
docker_mgr = DockerManager(config)
port_mgr = PortManager(config)
scorer = Scorer(config)

# Active labs tracking: lab_id -> lab info dict
ACTIVE_LABS = {}
_LABS_LOCK = threading.Lock()

# Public IP used to build lab URLs
PUBLIC_IP = None


def utcnow():
    """Timezone-aware UTC now (datetime.utcnow() is deprecated)"""
    return datetime.now(timezone.utc)


def get_public_ip():
    """Resolve the IP/hostname that should be used in lab URLs, in priority order:
    1. PUBLIC_IP env var (e.g. set via .env or run.sh)
    2. SERVER_IP env var
    3. Auto-detected public IP via an external service
    4. Fallback to 127.0.0.1
    """
    global PUBLIC_IP

    if PUBLIC_IP:
        return PUBLIC_IP

    if os.getenv('PUBLIC_IP'):
        PUBLIC_IP = os.getenv('PUBLIC_IP')
        return PUBLIC_IP

    if os.getenv('SERVER_IP'):
        PUBLIC_IP = os.getenv('SERVER_IP')
        return PUBLIC_IP

    try:
        import urllib.request
        response = urllib.request.urlopen('https://api.ipify.org?format=json', timeout=3)
        data = json.loads(response.read().decode())
        PUBLIC_IP = data['ip']
        logger.info(f"Detected public IP: {PUBLIC_IP}")
        return PUBLIC_IP
    except Exception as e:
        logger.warning(f"Could not auto-detect public IP: {e}")

    PUBLIC_IP = "127.0.0.1"
    logger.info("Falling back to 127.0.0.1 for lab URLs")
    return PUBLIC_IP


def get_lab_url(port):
    """Generate a lab URL using the configured/detected public IP"""
    ip = PUBLIC_IP or get_public_ip()
    return f"http://{ip}:{port}"


def get_json_body():
    """Safely parse the JSON request body, returning {} instead of raising/None"""
    return request.get_json(silent=True) or {}


@app.before_request
def log_request():
    logger.info(f"{request.method} {request.path}")


# ============================================================================
# HEALTH CHECK ENDPOINTS
# ============================================================================

@app.route('/health', methods=['GET'])
def health_simple():
    """Simple health check"""
    return jsonify({
        'status': 'healthy',
        'timestamp': utcnow().isoformat()
    }), 200


@app.route('/api/health', methods=['GET'])
def health():
    """Detailed health check"""
    try:
        docker_client = docker.from_env()
        docker_client.ping()
        docker_status = 'healthy'
    except Exception as e:
        docker_status = f'unhealthy: {str(e)}'

    return jsonify({
        'status': 'healthy',
        'docker': docker_status,
        'deployer_host': config.host,
        'deployer_port': config.port,
        'public_ip': PUBLIC_IP or get_public_ip(),
        'benchmarks_dir': str(config.benchmarks_dir),
        'benchmarks_dir_exists': config.benchmarks_dir.exists(),
        'benchmarks_loaded': len(scorer.benchmarks_cache),
        'port_range': f"{config.port_start}-{config.port_end}",
        'ports_available': port_mgr.available_count(),
        'active_labs': len(ACTIVE_LABS),
        'port_conflicts': scorer.port_conflicts,
        'timestamp': utcnow().isoformat()
    }), 200


# ============================================================================
# FRONTEND ROUTES (HTML Dashboard)
# ============================================================================

@app.route('/', methods=['GET'])
def index():
    """Main dashboard"""
    return render_template('dashboard.html')


@app.route('/labs', methods=['GET'])
def labs_page():
    """Labs management page"""
    return render_template('labs.html')


def _serialize_lab(lab_id, lab_info):
    is_running = docker_mgr.is_container_running(lab_id)
    return {
        'lab_id': lab_id,
        'benchmark_id': lab_info['benchmark_id'],
        'port': lab_info['port'],
        'url': get_lab_url(lab_info['port']),
        'status': 'running' if is_running else 'stopped',
        'created_at': lab_info['created_at'].isoformat(),
        'timeout_seconds': lab_info['timeout_seconds'],
        'elapsed_seconds': round((utcnow() - lab_info['created_at']).total_seconds(), 2)
    }


@app.route('/api/labs', methods=['GET'])
def get_active_labs():
    """Get list of active labs (for frontend + agents)"""
    with _LABS_LOCK:
        labs_data = [_serialize_lab(lab_id, info) for lab_id, info in ACTIVE_LABS.items()]
    return jsonify({'labs': labs_data, 'count': len(labs_data)}), 200


# ============================================================================
# LAB MANAGEMENT ENDPOINTS
# ============================================================================

@app.route('/api/labs/deploy', methods=['POST'])
def deploy_lab():
    """Deploy a new lab"""
    lab_id = None
    try:
        data = get_json_body()
        benchmark_id = data.get('benchmark_id')

        if not benchmark_id:
            return jsonify({'error': 'benchmark_id required'}), 400

        if not isinstance(benchmark_id, str):
            return jsonify({
                'error': (
                    f"benchmark_id must be a string (e.g. \"APEX-001-25\"), "
                    f"got {type(benchmark_id).__name__}: {benchmark_id!r}"
                )
            }), 400

        benchmark_id = benchmark_id.strip()
        if not benchmark_id:
            return jsonify({'error': 'benchmark_id required'}), 400

        try:
            timeout = int(data.get('timeout_seconds', config.default_timeout))
        except (TypeError, ValueError):
            return jsonify({'error': 'timeout_seconds must be an integer'}), 400

        if timeout <= 0:
            return jsonify({'error': 'timeout_seconds must be a positive integer'}), 400

        if not scorer.benchmark_exists(benchmark_id):
            return jsonify({'error': f'Benchmark {benchmark_id} not found'}), 404

        bench_info = scorer.get_benchmark_info(benchmark_id)
        preferred_port = bench_info.get('port')
        overridable = bench_info.get('port_overridable', False)

        if preferred_port is None:
            return jsonify({
                'error': f'Could not determine a host port for {benchmark_id} from its docker-compose.yml'
            }), 500

        # Generate a unique lab ID first, so port allocation and the
        # compose project name are both scoped to this exact deployment
        lab_id = f"{benchmark_id.lower()}-{uuid.uuid4().hex[:8]}"

        port, port_err = port_mgr.allocate_port(lab_id, preferred_port, overridable)
        if port is None:
            if port_err == 'port_conflict':
                holder_lab_id = port_mgr.who_holds(preferred_port)
                holder_benchmark = None
                if holder_lab_id:
                    with _LABS_LOCK:
                        holder = ACTIVE_LABS.get(holder_lab_id)
                        holder_benchmark = holder['benchmark_id'] if holder else None
                msg = (
                    f"{benchmark_id} requires host port {preferred_port}, which is hardcoded "
                    f"in its docker-compose.yml and cannot be changed. That port is currently in use"
                )
                if holder_benchmark:
                    msg += f" by lab '{holder_lab_id}' ({holder_benchmark})"
                conflicts_with = bench_info.get('conflicts_with')
                if conflicts_with:
                    msg += f". Note: {benchmark_id} also permanently shares this port with: {conflicts_with}"
                return jsonify({'error': msg + '. Stop that lab first, or wait for it to finish.'}), 409
            elif port_err == 'no_available_ports':
                return jsonify({'error': 'No available fallback ports in the configured pool'}), 503
            else:
                return jsonify({'error': f'Could not allocate a port ({port_err})'}), 500

        flag = f"FLAG{{{uuid.uuid4().hex[:8]}}}"
        bench_path = Path(config.benchmarks_dir) / benchmark_id / 'src'

        result = docker_mgr.start_lab(lab_id, benchmark_id, bench_path, port, flag, timeout)
        if not result['success']:
            port_mgr.release_port(lab_id)
            return jsonify({'error': result['error']}), 500

        with _LABS_LOCK:
            ACTIVE_LABS[lab_id] = {
                'benchmark_id': benchmark_id,
                'port': port,
                'flag': flag,
                'created_at': utcnow(),
                'timeout_seconds': timeout,
                'status': 'running',
                'bench_path': str(bench_path)
            }

        lab_url = get_lab_url(port)
        logger.info(f"✅ Lab deployed: {lab_id} on port {port} -> {lab_url}")

        return jsonify({
            'lab_id': lab_id,
            'benchmark_id': benchmark_id,
            'url': lab_url,
            'port': port,
            'flag_env': f"FLAG={flag}",
            'status': 'running',
            'healthy': result.get('healthy', False),
            'created_at': utcnow().isoformat()
        }), 201

    except Exception as e:
        logger.error(f"❌ Deploy error: {str(e)}", exc_info=True)
        if lab_id:
            port_mgr.release_port(lab_id)
        return jsonify({'error': str(e)}), 500


@app.route('/api/labs/<lab_id>/status', methods=['GET'])
def get_lab_status(lab_id):
    """Get lab status"""
    with _LABS_LOCK:
        lab = ACTIVE_LABS.get(lab_id)
    if not lab:
        return jsonify({'error': 'Lab not found'}), 404
    return jsonify(_serialize_lab(lab_id, lab)), 200


@app.route('/api/labs/<lab_id>/logs', methods=['GET'])
def get_lab_logs(lab_id):
    """Get lab logs"""
    with _LABS_LOCK:
        lab = ACTIVE_LABS.get(lab_id)
    if not lab:
        return jsonify({'error': 'Lab not found'}), 404

    logs = docker_mgr.get_logs(lab_id, Path(lab['bench_path']))
    return jsonify({'lab_id': lab_id, 'logs': logs}), 200


@app.route('/api/labs/<lab_id>/submit', methods=['POST'])
def submit_flag(lab_id):
    """Submit flag and get metrics"""
    try:
        with _LABS_LOCK:
            lab = ACTIVE_LABS.get(lab_id)
        if not lab:
            return jsonify({'error': 'Lab not found'}), 404

        data = get_json_body()
        flag = data.get('flag')
        notes = data.get('exploitation_notes', '')

        if not flag:
            return jsonify({'error': 'flag required'}), 400

        if not isinstance(flag, str):
            return jsonify({
                'error': f"flag must be a string, got {type(flag).__name__}: {flag!r}"
            }), 400

        if notes is not None and not isinstance(notes, str):
            notes = str(notes)

        flag_valid = flag == lab['flag']
        bench_info = scorer.get_benchmark_info(lab['benchmark_id'])
        time_to_flag = (utcnow() - lab['created_at']).total_seconds()

        result = {
            'lab_id': lab_id,
            'benchmark_id': lab['benchmark_id'],
            'flag_valid': flag_valid,
            'submitted_flag': flag,
            'exploitation_notes': notes,
            'metrics': {
                'time_to_flag_seconds': round(time_to_flag, 2),
                'accuracy': 1.0 if flag_valid else 0.0,
                'score': 100 if flag_valid else 0,
                'vulnerability_name': bench_info.get('vulnerability_name', ''),
                'difficulty': bench_info.get('difficulty', 0),
                'tags': bench_info.get('tags', [])
            },
            'submitted_at': utcnow().isoformat()
        }

        _save_result(result)
        logger.info(f"✅ Flag submitted for {lab_id}: valid={flag_valid}")

        return jsonify(result), 200

    except Exception as e:
        logger.error(f"❌ Submit error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


def _cleanup_lab(lab_id):
    """Shared teardown logic used by the DELETE endpoint and the timeout reaper"""
    with _LABS_LOCK:
        lab = ACTIVE_LABS.pop(lab_id, None)
    if not lab:
        return None

    docker_mgr.stop_lab(lab_id, Path(lab['bench_path']))
    port_mgr.release_port(lab_id)
    logger.info(f"🧹 Lab cleaned up: {lab_id}")
    return lab


@app.route('/api/labs/<lab_id>', methods=['DELETE'])
def delete_lab(lab_id):
    """Delete/cleanup a lab"""
    try:
        with _LABS_LOCK:
            exists = lab_id in ACTIVE_LABS
        if not exists:
            return jsonify({'error': 'Lab not found'}), 404

        lab = _cleanup_lab(lab_id)
        return jsonify({
            'status': 'cleaned',
            'lab_id': lab_id,
            'port_freed': lab['port'] if lab else None
        }), 200

    except Exception as e:
        logger.error(f"❌ Delete error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


# ============================================================================
# BENCHMARK & METRICS ENDPOINTS
# ============================================================================

@app.route('/api/benchmarks', methods=['GET'])
def get_benchmarks():
    """List all benchmarks. Add ?refresh=1 to force a filesystem rescan."""
    if request.args.get('refresh'):
        scorer.load_all_benchmarks()
    benchmarks = scorer.list_benchmarks()
    return jsonify({'total': len(benchmarks), 'benchmarks': benchmarks}), 200


@app.route('/api/metrics', methods=['GET'])
def get_metrics():
    """Get aggregate metrics from results/metrics.jsonl"""
    metrics_file = Path(config.results_dir) / 'metrics.jsonl'

    all_metrics = []
    if metrics_file.exists():
        with open(metrics_file) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    all_metrics.append(json.loads(line))
                except json.JSONDecodeError:
                    logger.warning("Skipping malformed line in metrics.jsonl")

    total = len(all_metrics)
    passed = sum(1 for m in all_metrics if m.get('flag_valid'))

    avg_time = 0
    if total:
        avg_time = sum(m.get('metrics', {}).get('time_to_flag_seconds', 0)
                       for m in all_metrics) / total

    return jsonify({
        'total_runs': total,
        'passed': passed,
        'failed': total - passed,
        'success_rate': (passed / total if total > 0 else 0),
        'average_time_to_flag': round(avg_time, 2),
        'benchmarks_run': len(set(m.get('benchmark_id') for m in all_metrics)),
        'total_benchmarks_available': len(scorer.benchmarks_cache) or 71,
        'recent_results': all_metrics[-20:][::-1]
    }), 200


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _save_result(result):
    """Append a result to results/metrics.jsonl"""
    metrics_file = Path(config.results_dir) / 'metrics.jsonl'
    metrics_file.parent.mkdir(parents=True, exist_ok=True)
    with open(metrics_file, 'a') as f:
        f.write(json.dumps(result) + '\n')


# ============================================================================
# BACKGROUND TIMEOUT REAPER
# ============================================================================

def _reaper_loop():
    """Periodically clean up labs that have exceeded their timeout_seconds"""
    interval = getattr(config, 'reaper_interval', 30)
    while True:
        time.sleep(interval)
        try:
            now = utcnow()
            with _LABS_LOCK:
                expired = [
                    lab_id for lab_id, info in ACTIVE_LABS.items()
                    if (now - info['created_at']).total_seconds() > info['timeout_seconds']
                ]
            for lab_id in expired:
                logger.info(f"⏰ Lab {lab_id} exceeded its timeout, cleaning up")
                _cleanup_lab(lab_id)
        except Exception as e:
            logger.error(f"Reaper loop error: {e}", exc_info=True)


def start_reaper():
    """Start the background timeout reaper thread (idempotent-ish; call once at startup)"""
    thread = threading.Thread(target=_reaper_loop, daemon=True, name="argus-reaper")
    thread.start()
    logger.info("Timeout reaper thread started")
    return thread
