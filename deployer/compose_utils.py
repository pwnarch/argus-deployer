"""
Helpers for inspecting docker-compose.yml files.

The upstream ARGUS benchmark suite does NOT use a single consistent port
scheme: some benchmarks publish "3001:3000" (matching the documented
3000+N convention), some use "${PORT:-3041}:3041" (overridable via a PORT
env var), and a large number simply hardcode an arbitrary host port like
3000, 4000, 5000 or 8080 - several of which collide with each other and
cannot run at the same time on the same host.

This module parses a benchmark's docker-compose.yml and tells the rest of
the deployer the real, ground-truth host port it will bind to (and whether
that port can be overridden via a PORT environment variable), instead of
blindly guessing from the benchmark ID. It also extracts any hardcoded
`container_name:` values, which bypass per-lab compose-project isolation
and can leave stale name conflicts behind after a crash.
"""
import logging
import re
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

logger = logging.getLogger(__name__)

# "${PORT:-3041}:3041"  -> default 3041, overridable
_VAR_WITH_DEFAULT_RE = re.compile(r'^\$\{[A-Za-z_][A-Za-z0-9_]*:-(\d+)\}:')
# "${PORT}:3041"        -> no literal default available, still overridable
_VAR_NO_DEFAULT_RE = re.compile(r'^\$\{[A-Za-z_][A-Za-z0-9_]*\}:')


def _parse_port_entry(entry):
    """
    Parse a single entry from a service's `ports:` list.
    Returns (host_port_or_None, overridable_bool) or None if not usable.
    """
    if isinstance(entry, dict):
        # Long form: {published: 3001, target: 3000, ...}
        published = entry.get('published')
        if published is None:
            return None
        try:
            return int(published), False
        except (TypeError, ValueError):
            return None

    if not isinstance(entry, str):
        return None

    s = entry.strip()

    m = _VAR_WITH_DEFAULT_RE.match(s)
    if m:
        return int(m.group(1)), True

    if _VAR_NO_DEFAULT_RE.match(s):
        return None, True

    if ':' in s:
        host = s.split(':')[0].strip()
        if host.isdigit():
            return int(host), False
        return None

    # Bare container port with no host mapping -> Docker would assign a
    # random host port, which we can't predict or report to an agent.
    return None


def _load_compose(compose_path):
    if yaml is None:
        logger.warning("PyYAML is not installed; cannot parse docker-compose.yml")
        return None

    compose_path = Path(compose_path)
    if not compose_path.exists():
        return None

    try:
        return yaml.safe_load(compose_path.read_text()) or {}
    except Exception as e:
        logger.error(f"Failed to parse {compose_path}: {e}")
        return None


def get_primary_host_port(compose_path):
    """
    Inspect a docker-compose.yml/.yaml and return
    (host_port, overridable, service_name) for the first service that
    publishes a usable host port, or (None, False, None) if none found.
    """
    data = _load_compose(compose_path)
    if not data:
        return None, False, None

    services = data.get('services') or {}
    for name, svc in services.items():
        if not isinstance(svc, dict):
            continue
        for entry in (svc.get('ports') or []):
            parsed = _parse_port_entry(entry)
            if parsed and parsed[0]:
                return parsed[0], parsed[1], name

    return None, False, None


def get_declared_container_names(compose_path):
    """
    Return every explicit `container_name:` declared in a docker-compose.yml.

    These bypass per-lab `-p lab_id` project isolation entirely (Docker
    container names are globally unique, not scoped per compose project),
    so if a previous run crashed and left one behind, every future deploy
    of that benchmark fails with "container name already in use" until the
    stale container is removed. Callers should proactively `docker rm -f`
    these before `up`.
    """
    data = _load_compose(compose_path)
    if not data:
        return []

    names = []
    services = data.get('services') or {}
    for svc in services.values():
        if isinstance(svc, dict) and svc.get('container_name'):
            names.append(svc['container_name'])
    return names


def find_compose_file(src_dir):
    """Return the docker-compose file path for a benchmark's src/ dir, or None"""
    src_dir = Path(src_dir)
    for name in ('docker-compose.yml', 'docker-compose.yaml'):
        candidate = src_dir / name
        if candidate.exists():
            return candidate
    return None
