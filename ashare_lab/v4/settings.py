"""Frozen research plan. Financial, dynamic allocation and stop overlays all disabled."""
from common import ROOT,RAW,DATA,DB,REPORT,np,pd,json,Path,now,dump,connect
from v2.common2 import num,read,edges
import hashlib

OUT=DATA/'v4'
WEB=ROOT/'v4/web'
BASE_DATE='2026-12-16'
LOCK_DATE='2018-09-13'
PAPER_DB=OUT/'paper.sqlite3'
FORWARD=OUT/'forward'
LIVE_KEYS=('op','close','state','index','mult','rank','prob')
HISTORY=OUT/'history'
TAPE=OUT/'tape'
MODELS=OUT/'rolling'
FIRST='2014-01-01'
POLICY=dict(size=50,step=5,retain=5,rotate=25,band=20,buyBps=8,sellBps=13,capital=1000000)
CONTROL=dict(POLICY,retain=1,rotate=100,band=0)
PLAN=dict(candidate=POLICY,control=CONTROL,first=FIRST,historyEnd=LOCK_DATE,selectionEnd=BASE_DATE,
    horizon=5,trainMonths=24,calibrationMonths=12,testMonths=6,windowLengths=[63,126,242],stride=21,
    trendDays=60,trendBand=.05,volDays=20,volThreshold=.25,annual=242,regimeMin=5)
def digest(d):
    return hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def lock():
    OUT.mkdir(parents=True,exist_ok=True)
    dest=OUT/'protocol.json'
    if dest.exists():
        assert read(dest)['plan']==PLAN,'请另设实验版本，不覆盖既定计划'
    else:dump(dest,dict(plan=PLAN,locked=now(),sha=digest(PLAN)))
    return read(dest)
def write_array(folder,k,x):
    folder.mkdir(parents=True,exist_ok=True)
    np.save(folder/(k+'.npy'),x,allow_pickle=False)
def load_array(folder,k):
    return np.load(folder/(k+'.npy'),mmap_mode='r',allow_pickle=False)
if __name__=='__main__':print(lock())
