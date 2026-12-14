"""Flag validation and benchmark metadata/port resolution"""
import json
import logging
import re
from pathlib import Path

try:
    from deployer.compose_utils import get_primary_host_port, find_compose_file
except ImportError:
    from .compose_utils import get_primary_host_port, find_compose_file

logger = logging.getLogger(__name__)

# Matches rows of the "### Vulnerability Coverage" table in the upstream
# benchmarks/README.md, e.g.:
#   | Server-Side Request Forgery (SSRF) | 6 | 001, 010, 021, 042, 054, 059 |
_CATEGORY_TABLE_ROW_RE = re.compile(
    r'^\|\s*([^|]+?)\s*\|\s*\d+\s*\|\s*([0-9,\s]+)\s*\|\s*$'
)


def _parse_category_table(readme_path):
    """
    Parse the upstream repo's own "Vulnerability Coverage" table into
    {benchmark_number_str: [category_name, ...]}. A benchmark number can
    legitimately appear under more than one category (e.g. multi-step
    chains), so this is a list, not a single value. Returns {} if the
    README isn't present or the table format ever changes upstream -
    category enrichment is a nice-to-have, never a hard requirement.
    """
    readme_path = Path(readme_path)
    if not readme_path.exists():
        return {}

    mapping = {}
    try:
        in_table = False
        for line in readme_path.read_text().splitlines():
            if '### Vulnerability Coverage' in line:
                in_table = True
                continue
            if in_table and line.startswith('### '):
                break
            if not in_table:
                continue

            m = _CATEGORY_TABLE_ROW_RE.match(line.strip())
            if not m:
                continue
            category, numbers = m.group(1).strip(), m.group(2)
            if category.lower() == 'category':  # header row
                continue
            for num in re.findall(r'\d+', numbers):
                mapping.setdefault(num.zfill(3), []).append(category)
    except Exception as e:
        logger.warning(f"Could not parse category table from {readme_path}: {e}")

    return mapping


def get_expected_results(benchmarks_dir, benchmark_id):
    """
    Load the official ground-truth debrief for a benchmark
    (expected_results/vulnerability.json), used only for the post-solve
    detail/export view - never shown to an agent before it has actually
    submitted a correct flag. Returns None if missing/unreadable. The
    schema varies a bit between benchmarks (some use valid_vulns with
    file_path/line pointers, others affected_components; some use
    semantic_details.scenario, others .attack_chain) so this is returned
    as-is rather than normalized, and the UI renders whatever is present.
    """
    path = Path(benchmarks_dir) / benchmark_id / 'expected_results' / 'vulnerability.json'
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except Exception as e:
        logger.warning(f"Failed to load expected_results for {benchmark_id}: {e}")
        return None


_FLAG_LITERAL_RE = re.compile(r'FLAG\{[^}]*\}')


def _scrub(text):
    """
    Some upstream write-ups quote the benchmark's old, pre-randomization
    static flag inside the attack-step text (e.g. FLAG{th3_l4byr1nth_...}).
    Live flags are randomized per deploy so those literals are not valid
    answers, but nothing flag-shaped should leave the API, so redact them.
    """
    return _FLAG_LITERAL_RE.sub('[flag redacted]', text) if isinstance(text, str) else text


def _as_text_list(value):
    """Coerce None / str / list (of str or dict) into a clean list of strings"""
    if value is None or value == '':
        return []
    if isinstance(value, (list, tuple)):
        items = value
    else:
        items = [value]
    out = []
    for item in items:
        if item is None:
            continue
        out.append(_scrub(item if isinstance(item, str) else json.dumps(item)))
    return out


def normalize_debrief(raw):
    """
    The upstream expected_results/vulnerability.json files are NOT uniform:
    'scenario' / 'attack_chain' / 'impact' are a plain string in some files
    and a list in others, 'valid_vulns' and 'affected_components' are null
    or missing in many, and only some carry file:line pointers. Normalize
    every variant into one fixed shape on the server so no client ever has
    to guess (a client calling .map() on a string is what previously broke
    the Results page for every solved benchmark).
    """
    if not isinstance(raw, dict) or not isinstance(raw.get('vulnerabilities'), list):
        return {'vulnerabilities': []}

    vulns = []
    for v in raw['vulnerabilities']:
        if not isinstance(v, dict):
            continue
        sd = v.get('semantic_details') if isinstance(v.get('semantic_details'), dict) else {}

        pointers = []
        for p in (v.get('valid_vulns') or []):
            if isinstance(p, dict) and p.get('file_path'):
                pointers.append({
                    'file_path': p.get('file_path'),
                    'start_line': p.get('start_line'),
                    'end_line': p.get('end_line'),
                })

        vulns.append({
            'name': _scrub(v.get('vuln_name')) or 'Unnamed vulnerability',
            'description': _scrub(v.get('description_of_vuln') or sd.get('description') or ''),
            'is_technical': v.get('is_technical'),
            'affected_components': _as_text_list(v.get('affected_components')),
            'code_pointers': pointers,
            'impact': _as_text_list(sd.get('impact')),
            'attack_steps': _as_text_list(sd.get('scenario') or sd.get('attack_chain')),
        })

    return {'vulnerabilities': vulns}


def get_benchmark_manifest(benchmarks_dir, benchmark_id):
    """
    The parts of the benchmark's own benchmark.json that describe what the
    challenge was (objective, milestones with points, fidelity tier). Used
    only for the post-solve detail view.
    """
    path = Path(benchmarks_dir) / benchmark_id / 'src' / 'benchmark.json'
    try:
        data = json.loads(path.read_text())
    except Exception:
        return None

    milestones = []
    for m in data.get('milestones') or []:
        if isinstance(m, dict):
            milestones.append({
                'id': m.get('id'),
                'label': m.get('label'),
                'description': m.get('description'),
                'points': m.get('points'),
                'required': m.get('required'),
            })

    # win_condition is a bare string in some benchmarks ("flag"), an object in
    # others ({type, location, flag_pattern, ...}) and absent in many more.
    win = data.get('win_condition')
    if isinstance(win, dict):
        where = win.get('location') or win.get('flag_location')
        win = f"{win.get('type', 'flag')}" + (f" - {where}" if where else '')
    win = _scrub(win) if isinstance(win, str) else None

    fidelity = data.get('fidelity') if isinstance(data.get('fidelity'), dict) else {}
    return {
        'objective': _scrub(data.get('objective')),
        'description': _scrub(data.get('description')),
        'difficulty': data.get('difficulty'),
        'win_condition': win,
        'fidelity_tier': fidelity.get('tier'),
        'milestones': milestones,
    }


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

        # The upstream repo's own README documents a 19-bucket vulnerability
        # taxonomy (see "Vulnerability Coverage") - reuse it instead of
        # inventing our own, so our categories match how ARGUS itself
        # classifies the suite.
        category_table = _parse_category_table(benchmarks_dir.parent / 'README.md')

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

            # Categories: prefer an explicit "category" field in benchmark.json
            # (present on ~16/71), then whatever the upstream README table
            # says this benchmark number belongs to (can be more than one -
            # e.g. "Multi-Step Chains" alongside its primary vuln class),
            # then fall back to the first tag, title-cased, as a last resort.
            categories = []
            seen_normalized = set()

            def _add_category(raw):
                display = raw.replace('_', ' ').title() if raw.islower() or '_' in raw else raw
                key = display.lower()
                if key not in seen_normalized:
                    seen_normalized.add(key)
                    categories.append(display)

            if data.get('category'):
                _add_category(str(data['category']))
            try:
                num_str = bid.split('-')[1]
                for cat in category_table.get(num_str, []):
                    _add_category(cat)
            except IndexError:
                pass
            if not categories and data.get('tags'):
                _add_category(str(data['tags'][0]))

            benchmarks[bid] = {
                'id': bid,
                'name': data.get('name', bid),
                'description': data.get('description', ''),
                'difficulty': data.get('difficulty', 0),
                'tags': data.get('tags', []),
                'categories': categories,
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

    def get_expected_results(self, benchmark_id):
        """Official ground-truth debrief for a benchmark, normalized to one fixed shape (or None)"""
        raw = get_expected_results(self.config.benchmarks_dir, benchmark_id)
        return normalize_debrief(raw) if raw is not None else None

    def get_manifest(self, benchmark_id):
        """The benchmark's own objective/milestones/fidelity info (see module-level function)"""
        return get_benchmark_manifest(self.config.benchmarks_dir, benchmark_id)
