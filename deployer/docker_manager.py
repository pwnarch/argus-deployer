"""Docker management for deploying and managing labs"""
import os
import subprocess
import logging
import time

logger = logging.getLogger(__name__)

class DockerManager:
    """Manages Docker container lifecycle"""
    
    def __init__(self, config):
        self.config = config
    
    def start_lab(self, benchmark_id, lab_id, port, flag, bench_path):
        """Start a lab container using docker-compose"""
        try:
            # Set environment and run docker-compose
            env = os.environ.copy()
            env['FLAG'] = flag
            
            cmd = ['docker-compose', 'up', '-d']
            
            logger.info(f"Starting {benchmark_id} with FLAG={flag}")
            result = subprocess.run(
                cmd,
                cwd=str(bench_path),
                env=env,
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode != 0:
                logger.error(f"docker-compose failed: {result.stderr}")
                return {'success': False, 'error': result.stderr}
            
            # Find container name
            container_name = f"{benchmark_id.lower()}-app"
            
            # Wait for health check
            self._wait_health(lab_id, port, timeout=30)
            
            return {
                'success': True,
                'container_name': container_name,
                'port': port
            }
        
        except subprocess.TimeoutExpired:
            logger.error(f"docker-compose timeout for {lab_id}")
            return {'success': False, 'error': 'Timeout'}
        
        except Exception as e:
            logger.error(f"Failed to start {lab_id}: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def stop_lab(self, lab_id):
        """Stop and remove a lab container"""
        try:
            cmd = ['docker-compose', 'down']
            subprocess.run(cmd, capture_output=True, timeout=30)
            logger.info(f"Stopped {lab_id}")
        except Exception as e:
            logger.error(f"Failed to stop {lab_id}: {str(e)}")
    
    def is_container_running(self, lab_id):
        """Check if container is running"""
        try:
            cmd = ['docker', 'ps', '--filter', f'name={lab_id}', '-q']
            result = subprocess.run(cmd, capture_output=True, text=True)
            return bool(result.stdout.strip())
        except:
            return False
    
    def check_health(self, lab_id, port):
        """Check if lab is healthy via HTTP"""
        import requests
        try:
            resp = requests.get(f'http://127.0.0.1:{port}/health', timeout=5)
            return resp.status_code == 200
        except:
            return False
    
    def get_logs(self, lab_id):
        """Get container logs"""
        try:
            cmd = ['docker-compose', 'logs']
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            return result.stdout
        except:
            return "No logs available"
    
    def _wait_health(self, lab_id, port, timeout=30):
        """Wait for container health check"""
        import requests
        start = time.time()
        while time.time() - start < timeout:
            try:
                resp = requests.get(f'http://127.0.0.1:{port}/health', timeout=2)
                if resp.status_code == 200:
                    logger.info(f"{lab_id} is healthy")
                    return True
            except:
                pass
            time.sleep(2)
        
        logger.warning(f"{lab_id} health check timed out")
        return False
