"""Port allocation and management for benchmarks"""
import logging

logger = logging.getLogger(__name__)

class PortManager:
    """Manages port allocation (3001-3071) for benchmarks"""
    
    def __init__(self, config):
        self.config = config
        # Support both uppercase and lowercase config attributes
        self.start = getattr(config, 'port_start', getattr(config, 'PORT_START', 3001))
        self.end = getattr(config, 'port_end', getattr(config, 'PORT_END', 3071))
        self.allocated = {}  # benchmark_id -> port mapping
        self.available = set(range(self.start, self.end + 1))
        logger.info(f"Port manager initialized: {self.start}-{self.end}")
    
    def allocate_port(self, benchmark_id):
        """
        Allocate a port for a benchmark.
        Uses benchmark ID to predict port: APEX-001-25 → 3001
        """
        # Try to use benchmark-based port first
        try:
            # Extract number from APEX-NNN-25 or ARGUS-NNN-26
            num = int(benchmark_id.split('-')[1])
            predicted_port = self.start + num - 1  # 001 → 3001
            
            if predicted_port <= self.end and predicted_port in self.available:
                self.available.remove(predicted_port)
                self.allocated[benchmark_id] = predicted_port
                logger.info(f"Allocated port {predicted_port} for {benchmark_id}")
                return predicted_port
        except Exception as e:
            logger.warning(f"Could not use predicted port for {benchmark_id}: {e}")
        
        # Fall back to first available port
        if not self.available:
            logger.error("No available ports")
            return None
        
        port = min(self.available)
        self.available.remove(port)
        self.allocated[benchmark_id] = port
        logger.info(f"Allocated port {port} for {benchmark_id} (fallback)")
        return port
    
    def release_port(self, benchmark_id):
        """Release a port back to the pool"""
        if benchmark_id in self.allocated:
            port = self.allocated.pop(benchmark_id)
            self.available.add(port)
            logger.info(f"Released port {port} for {benchmark_id}")
        else:
            logger.warning(f"Port not found for {benchmark_id}")
    
    def available_count(self):
        """Get count of available ports"""
        return len(self.available)
    
    def get_port(self, benchmark_id):
        """Get allocated port for a benchmark"""
        return self.allocated.get(benchmark_id)
