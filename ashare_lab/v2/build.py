"""Rebuild the second edition from existing verified v1 sources, no network required."""
import argparse,sys,subprocess
from .common2 import ROOT,now

def rebuild(workers):
    # Run stages separately to keep peak working sets bounded on Windows.
    for stage in ['models','analysis','ablation','tape','engine','checks','publish']:
        print(stage,now(),flush=True)
        extra=['--workers',str(workers)] if stage=='ablation' else []
        subprocess.run([sys.executable,'-B','-m','v2.'+stage,*extra],cwd=ROOT,check=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--workers',type=int,choices=(1,2),default=1)
    rebuild(p.parse_args().workers)
