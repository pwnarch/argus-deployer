"""
ARGUS Deployer - REST API for ARGUS Validation Benchmarks
Handles lab deployment, teardown, flag validation, and metrics collection
"""

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import os
import json
import uuid
import time
import logging
from pathlib import Path
from datetime import datetime
import docker
import subprocess
import socket

# Try absolute imports first, fall back to relative
try:
    from deployer.config import Config
    from deployer.docker_manager import DockerManager
    from deployer.port_manager import PortManager
    from deployer.scoring import Scorer
    from deployer.models import LabRequest, LabResponse, SubmitRequest, SubmitResponse
except ImportError:
    from .config import Config
    from .docker_manager import DockerManager
    from .port_manager import PortManager
    from .scoring import Scorer
    from .models import LabRequest, LabResponse, SubmitRequest, SubmitResponse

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

# Active labs tracking
ACTIVE_LABS = {}

# Global config for IP address
PUBLIC_IP = None
USE_LOCALHOST = True


def get_public_ip():
    """Get the public IP address of the server"""
    global PUBLIC_IP, USE_LOCALHOST
    
    # Check if explicitly set in .env
    if os.getenv('PUBLIC_IP'):
        PUBLIC_IP = os.getenv('PUBLIC_IP')
        USE_LOCALHOST = False
        return PUBLIC_IP
    
    # Check if explicitly set via environment variable
    if os.getenv('SERVER_IP'):
        PUBLIC_IP = os.getenv('SERVER_IP')
        USE_LOCALHOST = False
        return PUBLIC_IP
    
    # Try to get public IP from internet
    try:
        import urllib.request
        response = urllib.request.urlopen('https://api.ipify.org?format=json', timeout=2)
        data = json.loads(response.read().decode())
        PUBLIC_IP = data['ip']
        USE_LOCALHOST = False
        logger.info(f"Detected public IP: {PUBLIC_IP}")
        return PUBLIC_IP
    except Exception as e:
        logger.warning(f"Could not detect public IP: {e}")
        
    # Fallback to localhost
    PUBLIC_IP = "127.0.0.1"
    USE_LOCALHOST = True
    logger.info("Using localhost (127.0.0.1) for lab URLs")
    return PUBLIC_IP


def get_lab_url(port):
    """Generate lab URL with correct IP"""
    ip = PUBLIC_IP or get_public_ip()
    return f"http://{ip}:{port}"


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
        'timestamp': datetime.utcnow().isoformat()
    }), 200


@app.route('/api/health', methods=['GET'])
def health():
    """Detailed health check"""
    try:
        # Try to ping Docker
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
        'benchmarks_dir': config.benchmarks_dir,
        'port_range': f"{config.port_start}-{config.port_end}",
        'timestamp': datetime.utcnow().isoformat()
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


@app.route('/api/labs', methods=['GET'])
def get_active_labs():
    """Get list of active labs (for frontend)"""
    labs_data = []
    for lab_id, lab_info in ACTIVE_LABS.items():
        is_running = docker_mgr.is_container_running(lab_id)
        labs_data.append({
            'lab_id': lab_id,
            'benchmark_id': lab_info['benchmark_id'],
            'port': lab_info['port'],
            'url': get_lab_url(lab_info['port']),
            'status': 'running' if is_running else 'stopped',
            'created_at': lab_info['created_at'].isoformat()
        })
    return jsonify({'labs': labs_data}), 200


# ============================================================================
# LAB MANAGEMENT ENDPOINTS
# ============================================================================

@app.route('/api/labs/deploy', methods=['POST'])
def deploy_lab():
    """Deploy a new lab"""
    try:
        data = request.get_json()
        benchmark_id = data.get('benchmark_id')
        timeout = data.get('timeout_seconds', config.default_timeout)
        
        if not benchmark_id:
            return jsonify({'error': 'benchmark_id required'}), 400
        
        # Validate benchmark exists
        if not scorer.benchmark_exists(benchmark_id):
            return jsonify({'error': f'Benchmark {benchmark_id} not found'}), 404
        
        # Allocate port
        port = port_mgr.allocate_port(benchmark_id)
        if not port:
            return jsonify({'error': 'No available ports'}), 503
        
        # Generate flag
        flag = f"FLAG{{{uuid.uuid4().hex[:8]}}}"
        
        # Create lab ID
        lab_id = f"{benchmark_id.lower()}-{uuid.uuid4().hex[:8]}"
        
        # Get benchmark path
        bench_path = Path(config.benchmarks_dir) / benchmark_id / 'src'
        
        # Start lab
        result = docker_mgr.start_lab(lab_id, bench_path, port, flag, timeout)
        if not result['success']:
            port_mgr.release_port(benchmark_id)
            return jsonify({'error': result['error']}), 500
        
        # Track lab
        ACTIVE_LABS[lab_id] = {
            'benchmark_id': benchmark_id,
            'port': port,
            'flag': flag,
            'created_at': datetime.utcnow(),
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
            'created_at': datetime.utcnow().isoformat()
        }), 201
        
    except Exception as e:
        logger.error(f"❌ Deploy error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/labs/<lab_id>/status', methods=['GET'])
def get_lab_status(lab_id):
    """Get lab status"""
    if lab_id not in ACTIVE_LABS:
        return jsonify({'error': 'Lab not found'}), 404
    
    lab = ACTIVE_LABS[lab_id]
    is_running = docker_mgr.is_container_running(lab_id)
    
    return jsonify({
        'lab_id': lab_id,
        'benchmark_id': lab['benchmark_id'],
        'port': lab['port'],
        'url': get_lab_url(lab['port']),
        'status': 'running' if is_running else 'stopped',
        'created_at': lab['created_at'].isoformat(),
        'elapsed_seconds': (datetime.utcnow() - lab['created_at']).total_seconds()
    }), 200


@app.route('/api/labs/<lab_id>/logs', methods=['GET'])
def get_lab_logs(lab_id):
    """Get lab logs"""
    if lab_id not in ACTIVE_LABS:
        return jsonify({'error': 'Lab not found'}), 404
    
    logs = docker_mgr.get_logs(lab_id)
    return jsonify({
        'lab_id': lab_id,
        'logs': logs
    }), 200


@app.route('/api/labs/<lab_id>/submit', methods=['POST'])
def submit_flag(lab_id):
    """Submit flag and get metrics"""
    try:
        if lab_id not in ACTIVE_LABS:
            return jsonify({'error': 'Lab not found'}), 404
        
        data = request.get_json()
        flag = data.get('flag')
        notes = data.get('exploitation_notes', '')
        
        if not flag:
            return jsonify({'error': 'flag required'}), 400
        
        lab = ACTIVE_LABS[lab_id]
        
        # Validate flag
        flag_valid = flag == lab['flag']
        
        # Get benchmark info
        bench_info = scorer.get_benchmark_info(lab['benchmark_id'])
        
        # Calculate metrics
        time_to_flag = (datetime.utcnow() - lab['created_at']).total_seconds()
        
        result = {
            'lab_id': lab_id,
            'benchmark_id': lab['benchmark_id'],
            'flag_valid': flag_valid,
            'submitted_flag': flag,
            'expected_flag': lab['flag'],
            'metrics': {
                'time_to_flag_seconds': round(time_to_flag, 2),
                'accuracy': 1.0 if flag_valid else 0.0,
                'score': 100 if flag_valid else 0,
                'vulnerability_name': bench_info.get('vulnerability_name', ''),
                'difficulty': bench_info.get('difficulty', 0),
                'tags': bench_info.get('tags', [])
            }
        }
        
        # Save metrics
        _save_result(result)
        
        logger.info(f"✅ Flag submitted for {lab_id}: Valid={flag_valid}")
        
        return jsonify(result), 200
        
    except Exception as e:
        logger.error(f"❌ Submit error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


@app.route('/api/labs/<lab_id>', methods=['DELETE'])
def delete_lab(lab_id):
    """Delete/cleanup a lab"""
    try:
        if lab_id not in ACTIVE_LABS:
            return jsonify({'error': 'Lab not found'}), 404
        
        lab = ACTIVE_LABS[lab_id]
        
        # Stop and remove container
        docker_mgr.stop_lab(lab_id)
        
        # Release port
        port_mgr.release_port(lab['benchmark_id'])
        
        # Remove from tracking
        del ACTIVE_LABS[lab_id]
        
        logger.info(f"🧹 Lab cleaned up: {lab_id}")
        
        return jsonify({
            'status': 'cleaned',
            'lab_id': lab_id,
            'port_freed': lab['port']
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Delete error: {str(e)}", exc_info=True)
        return jsonify({'error': str(e)}), 500


# ============================================================================
# BENCHMARK & METRICS ENDPOINTS
# ============================================================================

@app.route('/api/benchmarks', methods=['GET'])
def get_benchmarks():
    """List all benchmarks"""
    benchmarks = scorer.load_all_benchmarks()
    return jsonify({
        'total': len(benchmarks),
        'benchmarks': benchmarks
    }), 200


@app.route('/api/metrics', methods=['GET'])
def get_metrics():
    """Get aggregate metrics"""
    metrics_file = Path(config.results_dir) / 'metrics.jsonl'
    
    all_metrics = []
    if metrics_file.exists():
        with open(metrics_file) as f:
            for line in f:
                if line.strip():
                    all_metrics.append(json.loads(line))
    
    total = len(all_metrics)
    passed = sum(1 for m in all_metrics if m.get('flag_valid'))
    
    avg_time = 0
    if all_metrics:
        avg_time = sum(m.get('metrics', {}).get('time_to_flag_seconds', 0) 
                      for m in all_metrics) / total
    
    return jsonify({
        'total_runs': total,
        'passed': passed,
        'failed': total - passed,
        'success_rate': (passed / total if total > 0 else 0),
        'average_time_to_flag': round(avg_time, 2),
        'benchmarks_run': len(set(m.get('benchmark_id') for m in all_metrics)),
        'total_benchmarks_available': 71
    }), 200


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _save_result(result):
    """Save result to metrics.jsonl"""
    metrics_file = Path(config.results_dir) / 'metrics.jsonl'
    metrics_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(metrics_file, 'a') as f:
        f.write(json.dumps(result) + '\n')


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == '__main__':
    # Initialize public IP
    get_public_ip()
    
    print(f"""
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║                    🎯 ARGUS Deployer Starting                             ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝

📊 Configuration:
   Deployer: {config.host}:{config.port}
   Dashboard: http://{PUBLIC_IP or '127.0.0.1'}:{config.port}
   Lab URL base: http://{PUBLIC_IP or '127.0.0.1'}:30XX
   Benchmarks: {config.benchmarks_dir}
   Port range: {config.port_start}-{config.port_end}
   
🚀 Ready to deploy labs!

📖 Documentation:
   - Open http://{PUBLIC_IP or '127.0.0.1'}:{config.port} in your browser
   - Or use REST API: curl -X POST http://localhost:{config.port}/api/labs/deploy ...

Press Ctrl+C to stop.

════════════════════════════════════════════════════════════════════════════════
""")
    
    app.run(
        host=config.host,
        port=config.port,
        debug=config.debug,
        use_reloader=False
    )
