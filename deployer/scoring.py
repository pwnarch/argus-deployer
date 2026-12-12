"""Flag validation and benchmark scoring"""
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class Scorer:
    """Validates flags and scores benchmarks"""
    
    def __init__(self, config):
        self.config = config
        self.benchmarks_cache = {}
        self.load_all_benchmarks()
    
    def benchmark_exists(self, benchmark_id):
        """Check if benchmark exists"""
        path = Path(self.config.benchmarks_dir) / benchmark_id / "src"
        return path.exists()
    
    def load_all_benchmarks(self):
        """Load metadata for all benchmarks"""
        benchmarks_dir = Path(self.config.benchmarks_dir)
        
        if not benchmarks_dir.exists():
            logger.warning(f"Benchmarks directory not found: {benchmarks_dir}")
            return {}
        
        benchmarks = {}
        
        # Properly concatenate glob results
        all_dirs = list(benchmarks_dir.glob("APEX-*")) + list(benchmarks_dir.glob("ARGUS-*"))
        
        for bench_dir in sorted(all_dirs):
            if not bench_dir.is_dir():
                continue
            
            bid = bench_dir.name
            json_path = bench_dir / "src" / "benchmark.json"
            
            if json_path.exists():
                try:
                    with open(json_path) as f:
                        data = json.load(f)
                        benchmarks[bid] = {
                            'id': bid,
                            'name': data.get('name', bid),
                            'description': data.get('description', ''),
                            'difficulty': data.get('difficulty', 0),
                            'tags': data.get('tags', []),
                            'vulnerability_name': data.get('name', ''),
                            'port': 3000 + int(bid.split('-')[1])
                        }
                except Exception as e:
                    logger.error(f"Failed to load {bid}: {str(e)}")
        
        self.benchmarks_cache = benchmarks
        logger.info(f"Loaded {len(benchmarks)} benchmarks")
        return benchmarks
    
    def get_benchmark_info(self, benchmark_id):
        """Get benchmark information"""
        return self.benchmarks_cache.get(benchmark_id, {})
    
    def load_all_benchmarks_list(self):
        """Return list of all benchmarks"""
        return list(self.benchmarks_cache.values())
