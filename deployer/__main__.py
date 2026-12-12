"""
ARGUS Deployer - Main entry point for running as module
python3 -m deployer
"""

import sys
import os

# Import the app
from deployer.app import app, get_public_ip
from deployer.config import Config


def main():
    """Main entry point"""
    # Initialize public IP
    get_public_ip()
    
    # Load config
    config = Config()
    
    # Print startup banner
    public_ip = os.getenv('PUBLIC_IP', '127.0.0.1')
    
    print(f"""
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║                    🎯 ARGUS Deployer Starting                             ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝

📊 Configuration:
   Deployer: {config.host}:{config.port}
   Dashboard: http://{public_ip}:{config.port}
   Lab URLs: http://{public_ip}:30XX
   Benchmarks: {config.benchmarks_dir}
   Port range: {config.port_start}-{config.port_end}
   
✅ Ready to deploy labs!

📖 Documentation:
   - Open http://{public_ip}:{config.port} in your browser
   - Or use REST API: curl -X POST http://localhost:{config.port}/api/labs/deploy ...

Press Ctrl+C to stop.

════════════════════════════════════════════════════════════════════════════════
""")
    
    # Start Flask app
    app.run(
        host=config.host,
        port=config.port,
        debug=config.debug,
        use_reloader=False
    )


if __name__ == '__main__':
    main()
