"""
Port allocation and bookkeeping for lab deployments.

Important: the upstream benchmark suite does NOT uniformly use the
3001-3071 range - many benchmarks hardcode arbitrary ports (3000, 4000,
5000, 8080, ...) in their docker-compose.yml, several of which collide
with each other. This manager tracks whichever REAL port a benchmark
resolves to (see compose_utils.py / scoring.py) and only falls back to
searching the documented 3001-3071 pool when a benchmark's port is
actually overridable via a PORT environment variable.
"""
import logging
import threading

logger = logging.getLogger(__name__)


class PortManager:
    """Tracks which host ports are currently in use by active labs"""

    def __init__(self, config):
        self.config = config
        self.pool_start = getattr(config, 'port_start', getattr(config, 'PORT_START', 3001))
        self.pool_end = getattr(config, 'port_end', getattr(config, 'PORT_END', 3071))
        self.reserved_port = getattr(config, 'port', getattr(config, 'DEPLOYER_PORT', None))

        self._lock = threading.Lock()
        self.allocated = {}       # lab_id -> port
        self.busy_ports = set()   # ports currently in use by any active lab
        if self.reserved_port:
            # Never hand out the deployer's own port to a lab
            self.busy_ports.add(self.reserved_port)

        logger.info(
            f"Port manager initialized (fallback pool {self.pool_start}-{self.pool_end}, "
            f"deployer port {self.reserved_port} reserved)"
        )

    def _find_free_pool_port(self):
        for port in range(self.pool_start, self.pool_end + 1):
            if port not in self.busy_ports:
                return port
        return None

    def allocate_port(self, lab_id, preferred_port, overridable=False):
        """
        Reserve a port for lab_id.

        - If preferred_port is free, use it.
        - If it's taken but overridable, fall back to any free port in the pool.
        - If it's taken and NOT overridable, refuse (the benchmark's
          docker-compose.yml hardcodes that exact port, so there's no way
          to run it elsewhere).

        Returns (port, error) where error is None on success, or a short
        machine-readable reason string on failure ('no_port_resolved',
        'port_conflict', 'no_available_ports').
        """
        with self._lock:
            if lab_id in self.allocated:
                return self.allocated[lab_id], None

            if preferred_port is None:
                return None, 'no_port_resolved'

            if preferred_port == self.reserved_port:
                if not overridable:
                    return None, 'port_conflict'
            elif preferred_port not in self.busy_ports:
                self.busy_ports.add(preferred_port)
                self.allocated[lab_id] = preferred_port
                logger.info(f"Allocated port {preferred_port} for {lab_id}")
                return preferred_port, None
            elif not overridable:
                return None, 'port_conflict'

            # preferred_port is busy (or reserved) but overridable -> search the pool
            port = self._find_free_pool_port()
            if port is None:
                return None, 'no_available_ports'

            self.busy_ports.add(port)
            self.allocated[lab_id] = port
            logger.info(f"Allocated fallback pool port {port} for {lab_id} (preferred {preferred_port} was busy)")
            return port, None

    def release_port(self, lab_id):
        """Release the port held by a lab_id back to the pool"""
        with self._lock:
            port = self.allocated.pop(lab_id, None)
            if port is not None:
                self.busy_ports.discard(port)
                logger.info(f"Released port {port} for {lab_id}")

    def who_holds(self, port):
        """Return the lab_id currently holding a given port, if any"""
        with self._lock:
            for lab_id, p in self.allocated.items():
                if p == port:
                    return lab_id
        return None

    def available_count(self):
        with self._lock:
            return (self.pool_end - self.pool_start + 1) - len(
                [p for p in self.busy_ports if self.pool_start <= p <= self.pool_end]
            )

    def reset(self):
        """Clear all allocations (used by the admin /api/admin/reset endpoint)"""
        with self._lock:
            self.allocated.clear()
            self.busy_ports.clear()
            if self.reserved_port:
                self.busy_ports.add(self.reserved_port)
        logger.warning("Port manager state reset - all allocations cleared")
