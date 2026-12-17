"""Rebuild from the cached reports and the matching edition-two data."""
import sys,subprocess
from .settings import ROOT,now
STAGES=['fetch','finance','diagnostics','compare','grid','schedule','export','publish']
def build():
    for stage in STAGES:
        print('开始',stage,now(),flush=True)
        subprocess.run([sys.executable,'-B','-m','v3.'+stage],cwd=ROOT,check=True)
if __name__=='__main__':build()
