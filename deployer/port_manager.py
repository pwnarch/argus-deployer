"""Port allocation and management for benchmarks (3001-3071 by default)"""
import logging
import threading

logger = logging.getLogger(__name__)


class PortManager:
    """
    Manages port allocation for lab deployments.

    Ports are keyed by lab_id (not benchmark_id), so the same benchmark
    can safely be deployed more than once concurrently without one
    deployment accidentally releasing another's port.

    Where possible we still try to hand out the "predicted" port for a
    benchmark (APEX-001-25 -> 3001) since that's documented/expected
    behavior, but we fall back to any free port if that one is taken.
    """

    def __init__(self, config):
        self.config = config
        self.start = getattr(config, 'port_start', getattr(config, 'PORT_START', 3001))
        self.end = getattr(config, 'port_end', getattr(config, 'PORT_END', 3071))
        self._lock = threading.Lock()
        self.allocated = {}  # lab_id -> port
        self.available = set(range(self.start, self.end + 1))
        logger.info(f"Port manager initialized: {self.start}-{self.end} ({len(self.available)} ports)")

    def predict_port(self, benchmark_id):
        """Best-effort predicted port for a benchmark ID, e.g. APEX-001-25 -> 3001"""
        try:
            num = int(benchmark_id.split('-')[1])
            predicted = self.start + num - 1
            if self.start <= predicted <= self.end:
                return predicted
        except (IndexError, ValueError):
            pass
        return None

    def allocate_port(self, lab_id, benchmark_id=None):
        """Allocate a port for a specific lab_id, preferring the predicted port"""
        with self._lock:
            if lab_id in self.allocated:
                # Already allocated (shouldn't normally happen), return existing
                return self.allocated[lab_id]

            predicted = self.predict_port(benchmark_id) if benchmark_id else None
            if predicted is not None and predicted in self.available:
                self.available.remove(predicted)
                self.allocated[lab_id] = predicted
                logger.info(f"Allocated predicted port {predicted} for {lab_id} ({benchmark_id})")
                return predicted

            if not self.available:
                logger.error("No available ports")
                return None

            port = min(self.available)
            self.available.remove(port)
            self.allocated[lab_id] = port
            logger.info(f"Allocated fallback port {port} for {lab_id} ({benchmark_id})")
            return port

    def release_port(self, lab_id):
        """Release the port held by a lab_id back to the pool"""
        with self._lock:
            port = self.allocated.pop(lab_id, None)
            if port is not None:
                self.available.add(port)
                logger.info(f"Released port {port} for {lab_id}")
            else:
                logger.warning(f"release_port called for unknown lab_id: {lab_id}")

    def available_count(self):
        with self._lock:
            return len(self.available)

    def get_port(self, lab_id):
        return self.allocated.get(lab_id)
