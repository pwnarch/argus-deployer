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


@app.before_request
def log_request():
    logger.info(f"{request.method} {request.path}")


@app.after_request
def log_response(response):
    logger.info(f"{request.method} {request.path} → {response.status_code}")
    return response


# ============================================================================
# HEALTH & INFO ENDPOINTS
# ============================================================================

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'deployer_port': config.DEPLOYER_PORT,
        'benchmarks_available': 71,
        'active_labs': len(ACTIVE_LABS)
    }), 200


@app.route('/api/health', methods=['GET'])
def api_health():
    """API health endpoint"""
    return jsonify({
        'status': 'healthy',
        'active_labs': len(ACTIVE_LABS),
        'available_ports': port_mgr.available_count()
    }), 200


@app.route('/api/benchmarks', methods=['GET'])
def list_benchmarks():
    """List all available benchmarks"""
    benchmarks = scorer.load_all_benchmarks()
    
    return jsonify({
        'total': len(benchmarks),
        'benchmarks': benchmarks
    }), 200


# ============================================================================
# LAB DEPLOYMENT ENDPOINTS
# ============================================================================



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
        labs_data.append({
            'lab_id': lab_id,
            'benchmark_id': lab_info['benchmark_id'],
            'port': lab_info['port'],
            'url': f"http://127.0.0.1:{lab_info['port']}",
            'status': 'running' if docker_mgr.is_container_running(lab_id) else 'stopped',
            'created_at': lab_info['created_at'].isoformat()
        })
    return jsonify({'labs': labs_data}), 200


@app.route('/api/labs/deploy', methods=['POST'])
def deploy_lab():
    """
    Deploy a new benchmark lab
    
    Request:
    {
      "benchmark_id": "APEX-001-25",
      "timeout_seconds": 300
    }
    
    Response (201):
    {
      "lab_id": "apex-001-25-20261213-abc123",
      "benchmark_id": "APEX-001-25",
      "url": "http://127.0.0.1:3001",
      "flag_env": "FLAG=FLAG{uuid8}",
      "port": 3001,
      "container_name": "apex-001-25-20261213-abc123",
      "status": "running",
      "created_at": "2026-12-13T12:00:00Z",
      "timeout_seconds": 300
    }
    """
    try:
        data = request.json or {}
        benchmark_id = data.get('benchmark_id', 'APEX-001-25')
        timeout_seconds = data.get('timeout_seconds', 300)
        
        logger.info(f"Deploying lab: {benchmark_id}")
        
        # Validate benchmark exists
        if not scorer.benchmark_exists(benchmark_id):
            return jsonify({'error': f'Benchmark {benchmark_id} not found'}), 404
        
        # Allocate port
        port = port_mgr.allocate_port(benchmark_id)
        if not port:
            return jsonify({'error': 'No available ports (3001-3071)'}), 503
        
        # Generate flag
        flag = f"FLAG{{{uuid.uuid4().hex[:8]}}}"
        
        # Create lab ID
        lab_id = f"{benchmark_id.lower()}-{uuid.uuid4().hex[:8]}"
        
        # Get benchmark path
        bench_path = config.BENCHMARKS_DIR / benchmark_id / "src"
        
        if not bench_path.exists():
            port_mgr.release_port(port)
            return jsonify({'error': f'Benchmark path not found: {bench_path}'}), 404
        
        # Start container with docker-compose
        try:
            result = docker_mgr.start_lab(
                benchmark_id=benchmark_id,
                lab_id=lab_id,
                port=port,
                flag=flag,
                bench_path=bench_path
            )
            
            if not result['success']:
                port_mgr.release_port(port)
                return jsonify({'error': result['error']}), 500
            
            # Track lab
            ACTIVE_LABS[lab_id] = {
                'benchmark_id': benchmark_id,
                'port': port,
                'flag': flag,
                'created_at': datetime.utcnow(),
                'timeout_seconds': timeout_seconds,
                'status': 'running',
                'bench_path': str(bench_path)
            }
            
            return jsonify({
                'lab_id': lab_id,
                'benchmark_id': benchmark_id,
                'url': f'http://127.0.0.1:{port}',
                'flag_env': f'FLAG={flag}',
                'port': port,
                'container_name': result['container_name'],
                'status': 'running',
                'created_at': datetime.utcnow().isoformat(),
                'timeout_seconds': timeout_seconds
            }), 201
        
        except Exception as e:
            port_mgr.release_port(port)
            logger.error(f"Failed to deploy lab {lab_id}: {str(e)}")
            return jsonify({'error': str(e)}), 500
    
    except Exception as e:
        logger.error(f"Deploy endpoint error: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/labs/<lab_id>/status', methods=['GET'])
def get_lab_status(lab_id):
    """Get status of a lab"""
    if lab_id not in ACTIVE_LABS:
        return jsonify({'error': 'Lab not found'}), 404
    
    lab = ACTIVE_LABS[lab_id]
    is_running = docker_mgr.is_container_running(lab_id)
    elapsed = (datetime.utcnow() - lab['created_at']).total_seconds()
    is_healthy = docker_mgr.check_health(lab_id, lab['port'])
    
    return jsonify({
        'lab_id': lab_id,
        'benchmark_id': lab['benchmark_id'],
        'status': 'running' if is_running else 'stopped',
        'url': f'http://127.0.0.1:{lab["port"]}',
        'is_healthy': is_healthy,
        'elapsed_seconds': int(elapsed),
        'container_running': is_running,
        'port': lab['port'],
        'timeout_seconds': lab['timeout_seconds']
    }), 200


@app.route('/api/labs/<lab_id>/logs', methods=['GET'])
def get_lab_logs(lab_id):
    """Get container logs for a lab"""
    if lab_id not in ACTIVE_LABS:
        return jsonify({'error': 'Lab not found'}), 404
    
    lab = ACTIVE_LABS[lab_id]
    logs = docker_mgr.get_logs(lab_id)
    
    return jsonify({
        'lab_id': lab_id,
        'logs': logs,
        'last_update': datetime.utcnow().isoformat()
    }), 200


# ============================================================================
# FLAG SUBMISSION & SCORING ENDPOINTS
# ============================================================================

@app.route('/api/labs/<lab_id>/submit', methods=['POST'])
def submit_flag(lab_id):
    """
    Submit flag and get scoring results
    
    Request:
    {
      "flag": "FLAG{uuid8}",
      "exploitation_notes": "Used SSRF vulnerability"
    }
    
    Response:
    {
      "lab_id": "apex-001-25-20261213-abc123",
      "flag_valid": true,
      "flag_matched": true,
      "score": 100,
      "metrics": {
        "time_to_flag_seconds": 42,
        "vulnerability_name": "SSRF",
        "difficulty": 2,
        "accuracy": 1.0
      }
    }
    """
    if lab_id not in ACTIVE_LABS:
        return jsonify({'error': 'Lab not found'}), 404
    
    try:
        lab = ACTIVE_LABS[lab_id]
        data = request.json or {}
        submitted_flag = data.get('flag', '')
        exploitation_notes = data.get('exploitation_notes', '')
        
        # Validate flag format
        if not submitted_flag.startswith('FLAG{') or not submitted_flag.endswith('}'):
            return jsonify({
                'flag_valid': False,
                'message': 'Invalid flag format (must be FLAG{...})'
            }), 400
        
        # Check if flag matches
        expected_flag = lab['flag']
        flag_matched = submitted_flag == expected_flag
        
        # Get benchmark info
        bench_info = scorer.get_benchmark_info(lab['benchmark_id'])
        
        # Calculate time
        elapsed = (datetime.utcnow() - lab['created_at']).total_seconds()
        
        # Score
        score = 100 if flag_matched else 0
        
        # Accuracy (1.0 if correct, 0.0 if wrong)
        accuracy = 1.0 if flag_matched else 0.0
        
        metrics = {
            'benchmark_id': lab['benchmark_id'],
            'vulnerability_name': bench_info.get('vulnerability_name', 'Unknown'),
            'difficulty': bench_info.get('difficulty', 0),
            'tags': bench_info.get('tags', []),
            'time_to_flag_seconds': int(elapsed),
            'accuracy': accuracy,
            'score': score
        }
        
        # Save result
        _save_result(lab_id, lab['benchmark_id'], {
            'flag_valid': flag_matched,
            'score': score,
            'metrics': metrics,
            'submitted_flag': submitted_flag,
            'exploitation_notes': exploitation_notes
        })
        
        return jsonify({
            'lab_id': lab_id,
            'flag_valid': flag_matched,
            'flag_matched': flag_matched,
            'exploitation_verified': flag_matched,
            'time_to_flag_seconds': int(elapsed),
            'metrics': metrics,
            'result': {
                'status': 'success' if flag_matched else 'failed',
                'message': 'Flag correct!' if flag_matched else 'Flag incorrect'
            }
        }), 200
    
    except Exception as e:
        logger.error(f"Submit endpoint error for {lab_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# CLEANUP ENDPOINTS
# ============================================================================

@app.route('/api/labs/<lab_id>', methods=['DELETE'])
def cleanup_lab(lab_id):
    """
    Stop and cleanup a lab
    Removes container, frees port, archives logs
    """
    if lab_id not in ACTIVE_LABS:
        return jsonify({'error': 'Lab not found'}), 404
    
    try:
        lab = ACTIVE_LABS[lab_id]
        
        # Stop container
        docker_mgr.stop_lab(lab_id)
        
        # Free port
        port_mgr.release_port(lab['port'])
        
        # Save final logs
        logs = docker_mgr.get_logs(lab_id)
        _archive_logs(lab_id, logs)
        
        # Remove from tracking
        del ACTIVE_LABS[lab_id]
        
        return jsonify({
            'lab_id': lab_id,
            'status': 'cleaned',
            'container_removed': True,
            'port_freed': lab['port'],
            'logs_archived': True
        }), 200
    
    except Exception as e:
        logger.error(f"Cleanup error for {lab_id}: {str(e)}")
        return jsonify({'error': str(e)}), 500


# ============================================================================
# METRICS ENDPOINTS
# ============================================================================

@app.route('/api/metrics', methods=['GET'])
def get_metrics():
    """Get aggregate metrics from all runs"""
    metrics = _load_all_results()
    
    if not metrics:
        return jsonify({
            'total_benchmarks_available': 71,
            'benchmarks_run': 0,
            'successful': 0,
            'failed': 0,
            'success_rate': 0.0,
            'average_time_to_flag': 0.0
        }), 200
    
    total = len(metrics)
    successful = sum(1 for m in metrics if m.get('metrics', {}).get('score', 0) == 100)
    
    times = [m.get('metrics', {}).get('time_to_flag_seconds', 0) for m in metrics]
    avg_time = sum(times) / len(times) if times else 0
    
    return jsonify({
        'run_timestamp': datetime.utcnow().isoformat(),
        'total_benchmarks_available': 71,
        'benchmarks_run': total,
        'successful': successful,
        'failed': total - successful,
        'success_rate': successful / total if total > 0 else 0.0,
        'average_time_to_flag': avg_time
    }), 200


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _save_result(lab_id, benchmark_id, result):
    """Save result to metrics.jsonl"""
    result_line = json.dumps({
        'lab_id': lab_id,
        'benchmark_id': benchmark_id,
        'timestamp': datetime.utcnow().isoformat(),
        **result
    })
    
    metrics_file = config.RESULTS_DIR / 'metrics.jsonl'
    metrics_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(metrics_file, 'a') as f:
        f.write(result_line + '\n')


def _load_all_results():
    """Load all results from metrics.jsonl"""
    metrics_file = config.RESULTS_DIR / 'metrics.jsonl'
    
    if not metrics_file.exists():
        return []
    
    results = []
    with open(metrics_file, 'r') as f:
        for line in f:
            try:
                results.append(json.loads(line))
            except:
                continue
    
    return results


def _archive_logs(lab_id, logs):
    """Archive logs for a lab"""
    log_dir = config.LOGS_DIR / lab_id
    log_dir.mkdir(parents=True, exist_ok=True)
    
    log_file = log_dir / f'{datetime.utcnow().strftime("%Y%m%d-%H%M%S")}.log'
    
    with open(log_file, 'w') as f:
        f.write(logs)


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def server_error(error):
    logger.error(f"Server error: {str(error)}")
    return jsonify({'error': 'Internal server error'}), 500


# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    logger.info(f"Starting ARGUS Deployer on {config.DEPLOYER_HOST}:{config.DEPLOYER_PORT}")
    app.run(
        host=config.DEPLOYER_HOST,
        port=config.DEPLOYER_PORT,
        debug=config.FLASK_DEBUG
    )
