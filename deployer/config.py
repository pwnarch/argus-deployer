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

        # Deployer. Defaults to port 80 so agents/operators can hit the
        # dashboard/API without specifying a port. Binding <1024 on bare
        # metal (i.e. NOT inside Docker) requires root or
        # CAP_NET_BIND_SERVICE - run.sh warns about this at startup.
        self.host = os.getenv('DEPLOYER_HOST', '0.0.0.0')
        self.port = int(os.getenv('DEPLOYER_PORT', 80))

        # Logging
        self.log_level = os.getenv('LOG_LEVEL', 'INFO')

        # Hides vulnerability-revealing benchmark metadata (name, tags,
        # description) from the public API/UI by default, so an agent can't
        # just read "SSRF" off a label instead of finding it. Set
        # REVEAL_METADATA=true (or run.sh --debug) to show it for
        # human debugging/operations.
        self.reveal_metadata = os.getenv('REVEAL_METADATA', 'false').lower() == 'true'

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

        # Ports (fallback pool for benchmarks whose port IS overridable;
        # most benchmarks instead hardcode their own real port - see
        # compose_utils.py / scoring.py)
        self.port_start = int(os.getenv('PORT_START', 3001))
        self.port_end = int(os.getenv('PORT_END', 3071))

        # Timing
        # Per-lab time budget. Also the point at which a lab is auto-stopped,
        # so it doubles as the "give up on this lab and move on" limit that
        # the agent policy tells the agent to respect. 42 of the 71 benchmarks
        # are difficulty 3, so 5 minutes (the old default) was far too short.
        self.default_timeout = int(os.getenv('DEFAULT_TIMEOUT', 1200))
        self.health_check_interval = int(os.getenv('HEALTH_CHECK_INTERVAL', 10))
        self.health_check_timeout = int(os.getenv('HEALTH_CHECK_TIMEOUT', 5))
        self.health_check_retries = int(os.getenv('HEALTH_CHECK_RETRIES', 5))

        # Reaper: how often to check for expired labs, in seconds
        self.reaper_interval = int(os.getenv('REAPER_INTERVAL', 30))

        # Only create directories we actually write to.
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

        if not self.benchmarks_dir.exists() or not any(self.benchmarks_dir.iterdir()):
            self._auto_clone_benchmarks()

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

    def _auto_clone_benchmarks(self):
        """
        Self-healing fallback: the benchmark suite is normally vendored directly
        in this repo (benchmarks/benchmarks/), so this should rarely run. But if
        someone does a partial/shallow checkout, or deletes the folder, don't
        make them hunt down a clone command - just fetch it automatically.
        """
        import subprocess
        import shutil as _shutil

        repo_url = os.getenv(
            'BENCHMARKS_REPO_URL',
            'https://github.com/pensarai/argus-validation-benchmarks.git'
        )
        vendor_root = self.benchmarks_dir.parent  # .../benchmarks (the clone target)

        logger.warning(
            f"Benchmarks not found at {self.benchmarks_dir}; "
            f"auto-cloning {repo_url} into {vendor_root} ..."
        )
        try:
            if vendor_root.exists():
                _shutil.rmtree(vendor_root)
            subprocess.run(
                ['git', 'clone', '--depth', '1', repo_url, str(vendor_root)],
                check=True, capture_output=True, text=True, timeout=120
            )
            # Keep it as plain vendored files, not a nested git repo
            nested_git = vendor_root / '.git'
            if nested_git.exists():
                _shutil.rmtree(nested_git)
            logger.info(f"Benchmarks cloned successfully into {vendor_root}")
        except Exception as e:
            logger.error(
                f"Automatic benchmark clone failed: {e}. "
                f"You can clone it manually with:\n"
                f"  git clone {repo_url} {vendor_root}"
            )
