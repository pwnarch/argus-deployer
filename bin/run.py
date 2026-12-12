#!/usr/bin/env python3
"""
ARGUS Deployer - Main entry point with interactive setup
"""

import sys
import os

# Add parent directory to path so we can import deployer module
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from deployer.app import app, get_public_ip
from deployer.config import Config


def setup_interactive():
    """Interactive setup for public IP"""
    print("""
╔════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║                 🎯 ARGUS Deployer - Interactive Setup                     ║
║                                                                            ║
╚════════════════════════════════════════════════════════════════════════════╝
""")
    
    config = Config()
    
    print(f"📍 Deployer configuration:")
    print(f"   Host: {config.host}")
    print(f"   Port: {config.port}")
    print(f"   Benchmarks: {config.benchmarks_dir}")
    print()
    
    # Ask about public IP
    print("🌐 Lab URL Configuration:")
    print()
    print("Your AI agent needs to access labs via HTTP.")
    print("Examples:")
    print("  • If running locally: http://127.0.0.1:3001")
    print("  • If running on VPS: http://your.server.ip:3001")
    print()
    
    use_auto = input("Auto-detect public IP? (y/n) [y]: ").strip().lower() != 'n'
    
    if use_auto:
        print("🔍 Detecting public IP...")
        ip = get_public_ip()
        print(f"✅ Detected: {ip}")
        
        # Ask to confirm
        confirm = input(f"Use {ip} for lab URLs? (y/n) [y]: ").strip().lower() != 'n'
        
        if not confirm:
            ip = input("Enter your server IP/hostname: ").strip()
            if ip:
                os.environ['PUBLIC_IP'] = ip
                print(f"✅ Lab URLs will use: {ip}")
        else:
            os.environ['PUBLIC_IP'] = ip
    else:
        ip = input("Enter your server IP/hostname (or 'localhost' for 127.0.0.1): ").strip()
        
        if ip.lower() == 'localhost':
            ip = '127.0.0.1'
        
        os.environ['PUBLIC_IP'] = ip
        print(f"✅ Lab URLs will use: {ip}")
    
    print()
    print("════════════════════════════════════════════════════════════════════════════")
    print(f"✅ Starting ARGUS Deployer on http://{ip}:{config.port}")
    print("════════════════════════════════════════════════════════════════════════════")
    print()


if __name__ == '__main__':
    # Run interactive setup
    setup_interactive()
    
    # Import and initialize
    from deployer.app import get_public_ip
    get_public_ip()
    
    # Start Flask app
    config = Config()
    app.run(
        host=config.host,
        port=config.port,
        debug=config.debug,
        use_reloader=False
    )
