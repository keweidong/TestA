from pathlib import Path
import os,sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'vendor'))
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='6'
os.environ['MKL_NUM_THREADS']='1'
import duckdb
import numpy as np
import pandas as pd
DATA=ROOT/'data'
RAW=ROOT/'raw'
REPORT=ROOT/'reports'
DB=DATA/'ashare.duckdb'
def connect(path=DB,ro=False):
    db=duckdb.connect(str(path),read_only=ro,config={'threads':6,'memory_limit':'5GB','enable_external_access':False})
    return db
def dump(path,obj):
    tmp=path.with_suffix('.temp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf-8')
    tmp.replace(path)
def add_table(db,name,frame,append=False):
    db.register('current_frame',frame)
    try:
        db.execute((f'insert into {name} by name ' if append else f'create or replace table {name} as ')+'select * from current_frame')
    finally:db.unregister('current_frame')
def now():
    import datetime
    return datetime.datetime.now().isoformat(timespec='seconds')
