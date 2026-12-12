"""
ARGUS Deployer - Main entry point

Run with:
    python3 -m deployer
"""

import os

from deployer.app import app, get_public_ip, start_reaper
from deployer.config import Config


def main():
    public_ip = get_public_ip()
    config = Config()

    start_reaper()

    print(f"""
================================================================================
                      ARGUS Deployer Starting
================================================================================

Configuration:
   Bind address : {config.host}:{config.port}
   Dashboard    : http://{public_ip}:{config.port}
   Lab URLs     : http://{public_ip}:30XX
   Benchmarks   : {config.benchmarks_dir}
   Port range   : {config.port_start}-{config.port_end}

Ready to deploy labs. Open the dashboard in your browser, or use the REST API:
   curl -X POST http://localhost:{config.port}/api/labs/deploy \\
     -H "Content-Type: application/json" \\
     -d '{{"benchmark_id": "APEX-001-25"}}'

Press Ctrl+C to stop.
================================================================================
""")

    app.run(
        host=config.host,
        port=config.port,
        debug=config.debug,
        use_reloader=False
    )


if __name__ == '__main__':
    main()
