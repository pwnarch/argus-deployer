"""Configuration for ARGUS Deployer"""
import os
from pathlib import Path

class Config:
    """Central configuration"""
    
    def __init__(self):
        # Flask
        self.flask_env = os.getenv('FLASK_ENV', 'production')
        self.debug = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
        
        # Deployer
        self.host = os.getenv('DEPLOYER_HOST', '0.0.0.0')
        self.port = int(os.getenv('DEPLOYER_PORT', 4000))
        
        # Logging
        self.log_level = os.getenv('LOG_LEVEL', 'INFO')
        
        # Docker
        self.docker_socket = os.getenv('DOCKER_SOCKET', '/var/run/docker.sock')
        
        # Paths
        base_dir = Path(__file__).parent.parent
        self.benchmarks_dir = Path(os.getenv('BENCHMARKS_DIR', str(base_dir / 'benchmarks')))
        self.results_dir = Path(os.getenv('RESULTS_DIR', str(base_dir / 'results')))
        self.logs_dir = Path(os.getenv('LOGS_DIR', str(base_dir / 'logs')))
        
        # Ports
        self.port_start = int(os.getenv('PORT_START', 3001))
        self.port_end = int(os.getenv('PORT_END', 3071))
        
        # Timing
        self.default_timeout = int(os.getenv('DEFAULT_TIMEOUT', 300))
        self.health_check_interval = int(os.getenv('HEALTH_CHECK_INTERVAL', 10))
        self.health_check_timeout = int(os.getenv('HEALTH_CHECK_TIMEOUT', 5))
        self.health_check_retries = int(os.getenv('HEALTH_CHECK_RETRIES', 5))
        
        # Ensure directories exist
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.benchmarks_dir.mkdir(parents=True, exist_ok=True)
        
        # Also keep uppercase for backwards compatibility
        self.FLASK_ENV = self.flask_env
        self.FLASK_DEBUG = self.debug
        self.DEPLOYER_HOST = self.host
        self.DEPLOYER_PORT = self.port
        self.LOG_LEVEL = self.log_level
        self.DOCKER_SOCKET = self.docker_socket
        self.BENCHMARKS_DIR = self.benchmarks_dir
        self.RESULTS_DIR = self.results_dir
        self.LOGS_DIR = self.logs_dir
        self.PORT_START = self.port_start
        self.PORT_END = self.port_end
        self.DEFAULT_TIMEOUT = self.default_timeout
        self.HEALTH_CHECK_INTERVAL = self.health_check_interval
        self.HEALTH_CHECK_TIMEOUT = self.health_check_timeout
        self.HEALTH_CHECK_RETRIES = self.health_check_retries
