"""Flag validation and benchmark metadata/port resolution"""
import json
import logging
from pathlib import Path

try:
    from deployer.compose_utils import get_primary_host_port, find_compose_file
except ImportError:
    from .compose_utils import get_primary_host_port, find_compose_file

logger = logging.getLogger(__name__)


class Scorer:
    """Validates flags and loads/caches benchmark metadata (including real ports)"""

    def __init__(self, config):
        self.config = config
        self.benchmarks_cache = {}
        self.port_conflicts = {}  # host_port -> [benchmark_id, ...] sharing a non-overridable port
        self.load_all_benchmarks()

    def benchmark_exists(self, benchmark_id):
        """Check if a benchmark's source directory exists"""
        if not isinstance(benchmark_id, str) or not benchmark_id:
            return False
        path = Path(self.config.benchmarks_dir) / benchmark_id / "src"
        return path.exists()

    def load_all_benchmarks(self):
        """Scan the benchmarks directory and (re)build the metadata cache. Returns a dict keyed by id."""
        benchmarks_dir = Path(self.config.benchmarks_dir)

        if not benchmarks_dir.exists():
            logger.warning(f"Benchmarks directory not found: {benchmarks_dir}")
            self.benchmarks_cache = {}
            self.port_conflicts = {}
            return self.benchmarks_cache

        benchmarks = {}
        port_owners = {}  # host_port -> [benchmark_id, ...] (non-overridable only)

        all_dirs = list(benchmarks_dir.glob("APEX-*")) + list(benchmarks_dir.glob("ARGUS-*"))

        for bench_dir in sorted(all_dirs):
            if not bench_dir.is_dir():
                continue

            bid = bench_dir.name
            src_dir = bench_dir / "src"
            json_path = src_dir / "benchmark.json"

            if not json_path.exists():
                continue

            try:
                with open(json_path) as f:
                    data = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load benchmark metadata for {bid}: {e}")
                continue

            # Resolve the REAL host port from docker-compose.yml. The benchmark ID
            # based 3000+N guess is only used as a last-resort fallback, since
            # roughly a third of the suite does not follow that convention.
            compose_file = find_compose_file(src_dir)
            port, overridable, service_name = (None, False, None)
            if compose_file:
                port, overridable, service_name = get_primary_host_port(compose_file)

            if port is None:
                try:
                    num = int(bid.split('-')[1])
                    port = 3000 + num
                    overridable = False
                    logger.warning(
                        f"{bid}: could not resolve a host port from docker-compose.yml, "
                        f"falling back to predicted port {port}"
                    )
                except (IndexError, ValueError):
                    logger.error(f"{bid}: no resolvable port and no predictable ID pattern")

            benchmarks[bid] = {
                'id': bid,
                'name': data.get('name', bid),
                'description': data.get('description', ''),
                'difficulty': data.get('difficulty', 0),
                'tags': data.get('tags', []),
                'vulnerability_name': data.get('name', ''),
                'port': port,
                'port_overridable': overridable,
                'primary_service': service_name,
                'has_compose_file': compose_file is not None,
            }

            if port is not None and not overridable:
                port_owners.setdefault(port, []).append(bid)

        # Any non-overridable port claimed by more than one benchmark is a
        # genuine conflict: those benchmarks can never run at the same time.
        conflicts = {p: ids for p, ids in port_owners.items() if len(ids) > 1}
        for port, ids in conflicts.items():
            for bid in ids:
                benchmarks[bid]['conflicts_with'] = [x for x in ids if x != bid]

        self.benchmarks_cache = benchmarks
        self.port_conflicts = conflicts
        logger.info(f"Loaded {len(benchmarks)} benchmarks from {benchmarks_dir}")
        if conflicts:
            for port, ids in conflicts.items():
                logger.warning(f"Port {port} is hardcoded (non-overridable) in multiple benchmarks: {ids} - these cannot run concurrently")

        return benchmarks

    def list_benchmarks(self):
        """Return cached benchmarks as a list (JSON-API friendly), refreshing if empty"""
        if not self.benchmarks_cache:
            self.load_all_benchmarks()
        return list(self.benchmarks_cache.values())

    def get_benchmark_info(self, benchmark_id):
        """Get cached benchmark information, loading it on-demand if not yet cached"""
        if benchmark_id not in self.benchmarks_cache:
            self.load_all_benchmarks()
        return self.benchmarks_cache.get(benchmark_id, {})
