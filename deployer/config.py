"""Configuration for ARGUS Deployer"""
import os
import logging
from pathlib import Path

try:
    from dotenv import load_dotenv
    # Load .env from the project root (one level up from this file's package)
    _ENV_PATH = Path(__file__).parent.parent / '.env'
    load_dotenv(dotenv_path=_ENV_PATH, override=False)
except ImportError:
    # python-dotenv not installed; rely on already-exported environment variables
    pass

logger = logging.getLogger(__name__)


class Config:
    """Central configuration, loaded from environment variables / .env"""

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
        # NOTE: the vendored benchmark suite has its own top-level "benchmarks/"
        # folder inside the repo it ships (i.e. benchmark IDs live at
        # benchmarks/benchmarks/APEX-001-25/..., not benchmarks/APEX-001-25/...).
        base_dir = Path(__file__).parent.parent
        default_benchmarks_dir = base_dir / 'benchmarks' / 'benchmarks'
        self.benchmarks_dir = Path(os.getenv('BENCHMARKS_DIR', str(default_benchmarks_dir))).resolve()
        self.results_dir = Path(os.getenv('RESULTS_DIR', str(base_dir / 'results'))).resolve()
        self.logs_dir = Path(os.getenv('LOGS_DIR', str(base_dir / 'logs'))).resolve()

        # Ports
        self.port_start = int(os.getenv('PORT_START', 3001))
        self.port_end = int(os.getenv('PORT_END', 3071))

        # Timing
        self.default_timeout = int(os.getenv('DEFAULT_TIMEOUT', 300))
        self.health_check_interval = int(os.getenv('HEALTH_CHECK_INTERVAL', 10))
        self.health_check_timeout = int(os.getenv('HEALTH_CHECK_TIMEOUT', 5))
        self.health_check_retries = int(os.getenv('HEALTH_CHECK_RETRIES', 5))

        # Reaper: how often to check for expired labs, in seconds
        self.reaper_interval = int(os.getenv('REAPER_INTERVAL', 30))

        # Only create directories we actually write to.
        # NOTE: we deliberately do NOT auto-create benchmarks_dir -
        # if it's missing, that almost always means the git submodule
        # was never initialized, and we want that to be visible, not silently hidden.
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        if not self.benchmarks_dir.exists():
            logger.warning(
                f"Benchmarks directory not found: {self.benchmarks_dir} "
                f"(did you run 'git submodule update --init --recursive'?)"
            )

        # Keep uppercase aliases for backwards compatibility with any older code/snippets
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
