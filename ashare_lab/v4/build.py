"""Reproduce the historical study separately from the forward feed and paper accounts."""
from .settings import *
from .criteria import register
from .walk import train
from .analyze import analyze
from .diagnostics import diagnostics
from .publish import publish
from . import backfill,prepare
import argparse

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--backfill',action='store_true',help='仅补齐 2018-09-13 及更早的缓存')
    parser.add_argument('--rebuild-history',action='store_true',help='从本地缓存重算因子、重训模型和重新发布')
    parser.add_argument('--workers',type=int,choices=[1,2],default=2)
    opts=parser.parse_args()
    lock();register()
    if opts.backfill:backfill.main()
    if opts.rebuild_history or not (OUT/'universe.json').exists():prepare.prepare()
    if opts.rebuild_history or not (OUT/'walk.json').exists():train(opts.workers)
    analyze();diagnostics();publish()
