"""Configuration for ARGUS Deployer"""
import os
from pathlib import Path

class Config:
    """Central configuration"""
    
    # Flask
    FLASK_ENV = os.getenv('FLASK_ENV', 'production')
    FLASK_DEBUG = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    
    # Deployer
    DEPLOYER_HOST = os.getenv('DEPLOYER_HOST', '0.0.0.0')
    DEPLOYER_PORT = int(os.getenv('DEPLOYER_PORT', 4000))
    
    # Logging
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    
    # Docker
    DOCKER_SOCKET = os.getenv('DOCKER_SOCKET', '/var/run/docker.sock')
    
    # Paths
    BASE_DIR = Path(__file__).parent.parent
    BENCHMARKS_DIR = Path(os.getenv('BENCHMARKS_DIR', str(BASE_DIR / 'benchmarks')))
    RESULTS_DIR = Path(os.getenv('RESULTS_DIR', str(BASE_DIR / 'results')))
    LOGS_DIR = Path(os.getenv('LOGS_DIR', str(BASE_DIR / 'logs')))
    
    # Ports
    PORT_START = int(os.getenv('PORT_START', 3001))
    PORT_END = int(os.getenv('PORT_END', 3071))
    
    # Timing
    DEFAULT_TIMEOUT = int(os.getenv('DEFAULT_TIMEOUT', 300))
    HEALTH_CHECK_INTERVAL = int(os.getenv('HEALTH_CHECK_INTERVAL', 10))
    HEALTH_CHECK_TIMEOUT = int(os.getenv('HEALTH_CHECK_TIMEOUT', 5))
    HEALTH_CHECK_RETRIES = int(os.getenv('HEALTH_CHECK_RETRIES', 5))
    
    # Ensure directories exist
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
