"""Docker management for deploying and managing labs via docker-compose"""
import os
import shutil
import socket
import subprocess
import logging
import time

logger = logging.getLogger(__name__)


def _detect_compose_command():
    """
    Detect whether to use the modern `docker compose` (v2 plugin) or the
    legacy standalone `docker-compose` (v1) binary. Prefers v2 since v1 is
    deprecated and increasingly not installed on fresh systems.
    """
    if shutil.which('docker-compose'):
        return ['docker-compose']
    return ['docker', 'compose']


class DockerManager:
    """Manages Docker container lifecycle, one docker-compose project per lab"""

    def __init__(self, config):
        self.config = config
        self.compose_cmd = _detect_compose_command()
        logger.info(f"Using compose command: {' '.join(self.compose_cmd)}")

    def _compose(self, lab_id, *args):
        """Build a docker-compose/docker compose invocation scoped to this lab's project"""
        return self.compose_cmd + ['-p', lab_id] + list(args)

    def start_lab(self, lab_id, benchmark_id, bench_path, port, flag, timeout_seconds=300):
        """Start a lab container using docker-compose, scoped to its own project name"""
        try:
            if not bench_path.exists():
                return {'success': False, 'error': f'Benchmark path not found: {bench_path}'}

            compose_file = bench_path / 'docker-compose.yml'
            if not compose_file.exists():
                # Some benchmarks may use .yaml
                compose_file = bench_path / 'docker-compose.yaml'
            if not compose_file.exists():
                return {'success': False, 'error': f'No docker-compose.yml found in {bench_path}'}

            env = os.environ.copy()
            env['FLAG'] = flag
            env['PORT'] = str(port)

            cmd = self._compose(lab_id, 'up', '-d', '--build')

            logger.info(f"Starting {benchmark_id} (lab_id={lab_id}) on port {port}")
            result = subprocess.run(
                cmd,
                cwd=str(bench_path),
                env=env,
                capture_output=True,
                text=True,
                timeout=180
            )

            if result.returncode != 0:
                logger.error(f"docker-compose up failed for {lab_id}: {result.stderr}")
                return {'success': False, 'error': result.stderr.strip() or result.stdout.strip()}

            healthy = self._wait_port_open(lab_id, port, timeout=30)
            if not healthy:
                logger.warning(f"{lab_id} did not open port {port} within timeout, continuing anyway")

            return {'success': True, 'port': port, 'healthy': healthy}

        except subprocess.TimeoutExpired:
            logger.error(f"docker-compose up timed out for {lab_id}")
            return {'success': False, 'error': 'docker-compose up timed out'}

        except Exception as e:
            logger.error(f"Failed to start {lab_id}: {str(e)}")
            return {'success': False, 'error': str(e)}

    def stop_lab(self, lab_id, bench_path):
        """Stop and remove all containers/networks for this lab's compose project"""
        try:
            cmd = self._compose(lab_id, 'down', '--volumes', '--remove-orphans')
            result = subprocess.run(
                cmd,
                cwd=str(bench_path) if bench_path else None,
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode != 0:
                logger.warning(f"docker-compose down had issues for {lab_id}: {result.stderr}")
                return False
            logger.info(f"Stopped {lab_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to stop {lab_id}: {str(e)}")
            return False

    def is_container_running(self, lab_id):
        """Check if any container belonging to this lab's compose project is running"""
        try:
            cmd = ['docker', 'ps', '--filter', f'label=com.docker.compose.project={lab_id}', '-q']
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            return bool(result.stdout.strip())
        except Exception as e:
            logger.error(f"Failed to check container status for {lab_id}: {e}")
            return False

    def get_logs(self, lab_id, bench_path, tail=200):
        """Get container logs for this lab's compose project"""
        try:
            cmd = self._compose(lab_id, 'logs', '--tail', str(tail))
            result = subprocess.run(
                cmd,
                cwd=str(bench_path) if bench_path else None,
                capture_output=True,
                text=True,
                timeout=15
            )
            return (result.stdout or '') + (result.stderr or '')
        except Exception as e:
            logger.error(f"Failed to get logs for {lab_id}: {e}")
            return f"Error getting logs: {e}"

    def _wait_port_open(self, lab_id, port, timeout=30):
        """
        Wait until the lab's port accepts TCP connections. This is used
        instead of hitting a specific HTTP path, since not every benchmark
        exposes a /health endpoint.
        """
        start = time.time()
        while time.time() - start < timeout:
            try:
                with socket.create_connection(('127.0.0.1', port), timeout=2):
                    logger.info(f"{lab_id} is accepting connections on port {port}")
                    return True
            except OSError:
                pass
            time.sleep(2)

        logger.warning(f"{lab_id} port {port} did not open within {timeout}s")
        return False
