"""Flag validation and benchmark scoring"""
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class Scorer:
    """Validates flags and loads/caches benchmark metadata"""

    def __init__(self, config):
        self.config = config
        self.benchmarks_cache = {}
        self.load_all_benchmarks()

    def benchmark_exists(self, benchmark_id):
        """Check if a benchmark's source directory exists"""
        path = Path(self.config.benchmarks_dir) / benchmark_id / "src"
        return path.exists()

    def load_all_benchmarks(self):
        """Scan the benchmarks directory and (re)build the metadata cache. Returns a dict keyed by id."""
        benchmarks_dir = Path(self.config.benchmarks_dir)

        if not benchmarks_dir.exists():
            logger.warning(f"Benchmarks directory not found: {benchmarks_dir}")
            self.benchmarks_cache = {}
            return self.benchmarks_cache

        benchmarks = {}

        # glob() returns a generator; materialize both before concatenating
        all_dirs = list(benchmarks_dir.glob("APEX-*")) + list(benchmarks_dir.glob("ARGUS-*"))

        for bench_dir in sorted(all_dirs):
            if not bench_dir.is_dir():
                continue

            bid = bench_dir.name
            json_path = bench_dir / "src" / "benchmark.json"

            if not json_path.exists():
                continue

            try:
                with open(json_path) as f:
                    data = json.load(f)

                port = None
                try:
                    num = int(bid.split('-')[1])
                    port = 3000 + num
                except (IndexError, ValueError):
                    pass

                benchmarks[bid] = {
                    'id': bid,
                    'name': data.get('name', bid),
                    'description': data.get('description', ''),
                    'difficulty': data.get('difficulty', 0),
                    'tags': data.get('tags', []),
                    'vulnerability_name': data.get('name', ''),
                    'port': port
                }
            except Exception as e:
                logger.error(f"Failed to load benchmark metadata for {bid}: {e}")

        self.benchmarks_cache = benchmarks
        logger.info(f"Loaded {len(benchmarks)} benchmarks from {benchmarks_dir}")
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
