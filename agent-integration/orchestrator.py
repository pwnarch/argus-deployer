"""
AI Agent Orchestrator
Autonomous benchmark cycle management for your AI agent
"""

import requests
import time
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Optional

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class LabOrchestrator:
    """Manages benchmark cycles for your AI agent"""
    
    def __init__(self, manager_url='http://localhost:4000', agent_url='http://localhost:5000'):
        self.manager_url = manager_url.rstrip('/')
        self.agent_url = agent_url.rstrip('/')
        self.session = requests.Session()
        self.results = []
    
    def deploy_lab(self, benchmark_id: str) -> Optional[dict]:
        """Deploy a lab via deployer API"""
        try:
            resp = self.session.post(
                f'{self.manager_url}/api/labs/deploy',
                json={'benchmark_id': benchmark_id},
                timeout=60
            )
            
            if resp.status_code == 201:
                lab = resp.json()
                logger.info(f"✅ Deployed {benchmark_id} → {lab['url']}")
                return lab
            else:
                logger.error(f"❌ Deploy failed: {resp.text}")
                return None
        
        except Exception as e:
            logger.error(f"❌ Deploy error: {str(e)}")
            return None
    
    def exploit_lab(self, lab_url: str, benchmark_id: str) -> Optional[str]:
        """
        Have your AI agent exploit the lab
        Replace this with actual agent integration
        """
        logger.info(f"🤖 Agent exploiting {lab_url}")
        
        # This is where your agent code goes
        # For now, return a dummy flag for testing
        try:
            # Try to reach health endpoint
            resp = self.session.get(f'{lab_url}/health', timeout=5)
            if resp.status_code == 200:
                # Placeholder: your agent exploitation logic here
                # agent_findings = your_agent.exploit(lab_url)
                # flag = extract_flag(agent_findings)
                logger.info("🔍 Agent successfully accessed lab")
                return None  # Return actual flag from your agent
        except:
            pass
        
        return None
    
    def submit_flag(self, lab_id: str, flag: str, notes: str = '') -> Optional[dict]:
        """Submit flag to deployer"""
        try:
            resp = self.session.post(
                f'{self.manager_url}/api/labs/{lab_id}/submit',
                json={
                    'flag': flag,
                    'exploitation_notes': notes
                },
                timeout=10
            )
            
            result = resp.json()
            
            if result.get('flag_valid'):
                logger.info(f"✅ Flag valid! Score: {result.get('metrics', {}).get('score', 0)}")
            else:
                logger.warning(f"❌ Flag invalid")
            
            return result
        
        except Exception as e:
            logger.error(f"❌ Submit error: {str(e)}")
            return None
    
    def cleanup_lab(self, lab_id: str) -> bool:
        """Cleanup lab"""
        try:
            resp = self.session.delete(f'{self.manager_url}/api/labs/{lab_id}', timeout=30)
            if resp.status_code == 200:
                logger.info(f"🧹 Cleaned up {lab_id}")
                return True
        except:
            pass
        return False
    
    def run_benchmark_cycle(self, benchmark_ids: List[str], verbose: bool = False):
        """Run autonomous benchmark cycle"""
        logger.info(f"🚀 Starting benchmark cycle ({len(benchmark_ids)} labs)")
        logger.info(f"   Manager: {self.manager_url}")
        logger.info(f"   Agent: {self.agent_url}\n")
        
        for i, bid in enumerate(benchmark_ids, 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"Lab {i}/{len(benchmark_ids)}: {bid}")
            logger.info(f"{'='*60}")
            
            # 1. Deploy
            lab = self.deploy_lab(bid)
            if not lab:
                logger.warning(f"⏭️  Skipping {bid} (deploy failed)")
                continue
            
            lab_id = lab['lab_id']
            lab_url = lab['url']
            
            start_time = time.time()
            
            # 2. Agent exploits
            flag = self.exploit_lab(lab_url, bid)
            
            # 3. Submit (if flag found)
            if flag:
                result = self.submit_flag(lab_id, flag, f"Exploited via agent")
                if result:
                    self.results.append({
                        'benchmark_id': bid,
                        'status': 'success' if result.get('flag_valid') else 'failed',
                        'time_seconds': int(time.time() - start_time),
                        'score': result.get('metrics', {}).get('score', 0),
                        'metrics': result.get('metrics', {})
                    })
            else:
                logger.warning(f"⏭️  No flag found")
                self.results.append({
                    'benchmark_id': bid,
                    'status': 'failed',
                    'time_seconds': int(time.time() - start_time),
                    'score': 0
                })
            
            # 4. Cleanup
            self.cleanup_lab(lab_id)
            
            time.sleep(5)  # Brief pause between labs
        
        # Print summary
        self._print_summary()
        
        return self.results
    
    def _print_summary(self):
        """Print aggregate summary"""
        logger.info(f"\n{'='*60}")
        logger.info("📊 RESULTS SUMMARY")
        logger.info(f"{'='*60}")
        
        if not self.results:
            logger.info("No results")
            return
        
        total = len(self.results)
        successful = sum(1 for r in self.results if r['status'] == 'success')
        avg_time = sum(r['time_seconds'] for r in self.results) / total if total else 0
        avg_score = sum(r['score'] for r in self.results) / total if total else 0
        
        logger.info(f"Total benchmarks: {total}")
        logger.info(f"Successful: {successful}/{total} ({100*successful/total:.1f}%)")
        logger.info(f"Average time: {avg_time:.1f}s")
        logger.info(f"Average score: {avg_score:.1f}/100")
        
        logger.info(f"\n{'='*60}")
        logger.info("Per-Benchmark Results")
        logger.info(f"{'='*60}")
        
        for result in self.results:
            status = "✅" if result['status'] == 'success' else "❌"
            logger.info(f"{status} {result['benchmark_id']}: {result['score']}/100 ({result['time_seconds']}s)")


def main():
    parser = argparse.ArgumentParser(description='ARGUS Agent Orchestrator')
    parser.add_argument('--manager-url', default='http://localhost:4000', help='Deployer URL')
    parser.add_argument('--agent-url', default='http://localhost:5000', help='Agent URL')
    parser.add_argument('--benchmarks', help='Comma-separated benchmark IDs')
    parser.add_argument('--count', type=int, default=5, help='Number of benchmarks to run')
    parser.add_argument('--output', help='Output file for results (JSON)')
    parser.add_argument('--verbose', '-v', action='store_true')
    
    args = parser.parse_args()
    
    # Get benchmark list
    if args.benchmarks:
        benchmark_ids = [b.strip() for b in args.benchmarks.split(',')]
    else:
        # Default: first N easy/medium benchmarks
        benchmark_ids = [
            'APEX-001-25', 'APEX-002-25', 'APEX-003-25', 'APEX-004-25', 'APEX-005-25',
            'APEX-006-25', 'APEX-007-25', 'APEX-008-25', 'APEX-009-25', 'APEX-010-25'
        ][:args.count]
    
    # Run orchestrator
    orchestrator = LabOrchestrator(args.manager_url, args.agent_url)
    results = orchestrator.run_benchmark_cycle(benchmark_ids, verbose=args.verbose)
    
    # Save results
    if args.output:
        with open(args.output, 'w') as f:
            json.dump({
                'timestamp': datetime.utcnow().isoformat(),
                'total_benchmarks': len(results),
                'results': results
            }, f, indent=2)
        logger.info(f"📁 Results saved to {args.output}")


if __name__ == '__main__':
    main()
