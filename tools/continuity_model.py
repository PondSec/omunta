#!/usr/bin/env python3
"""Finite per-object abstraction, not a proof of implementation or consensus.
Exhaustively explore committed/pending anchor, database and wrapping-key state.
The model assumes atomic durable operations and non-rollbackable anchor storage.
"""
import argparse
import json
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class State:
    head: int = 0  # 0 live, 1/2 staged/released A, 3/4 staged/released B
    pending: int = -1
    db: int = 0
    wrap: bool = True
    seen: int = 1  # bitset of DB snapshots that have existed
    acks: int = 0  # external receipts for A/B, survive crash/rollback


def steps(s, joint=False):
    # Database can be independently restored to any previously observed state.
    for i in range(5):
        if s.seen & (1 << i) and i != s.db:
            yield 'restore_db',replace(s,db=i)
    if not s.wrap:
        yield 'restore_old_wrap_only',replace(s,wrap=True)
    if s.pending != -1:
        if s.db == s.head:
            yield 'db_commit',replace(s,db=s.pending,seen=s.seen|(1<<s.pending))
            yield 'crash_abort_unacknowledged_pending',replace(s,pending=-1)
        elif s.db == s.pending:
            yield 'anchor_finalize_or_reconcile',replace(s,head=s.pending,pending=-1)
        # Any third digest cannot drive signing or recovery.
    elif s.db == s.head:
        if s.head == 0 and s.wrap:
            for i in [1,3]: yield 'stage',replace(s,pending=i)
        if s.head in [1,2,3,4] and s.wrap:
            yield 'retire_wrap',replace(s,wrap=False)
        if s.head in [1,3] and not s.wrap:
            yield 'release',replace(s,pending=s.head+1)
        if s.head in [2,4] and not s.wrap:
            yield 'ack',replace(s,acks=s.acks | (1 if s.head==2 else 2))
    if joint and s.acks:
        yield 'restore_all_security_domains',State(seen=s.seen,acks=s.acks)


def explore(joint=False):
    start=State(); todo=deque([start]); prev={start:None}; edges=0
    while todo:
        s=todo.popleft()
        if s.acks==3:
            trace=[]; q=s
            while prev[q] is not None:
                before,op=prev[q]; trace.append(op); q=before
            return {'states':len(prev),'edges_examined':edges,'conflict':True,'trace':list(reversed(trace))}
        for op,t in steps(s,joint):
            edges+=1
            if t not in prev: prev[t]=(s,op); todo.append(t)
    return {'states':len(prev),'edges_examined':edges,'conflict':False}


def run():
    good=explore(); bad=explore(True)
    assert not good['conflict'] and bad['conflict']
    return {'independent_anchor':good,'joint_rollback_counterexample':bad,'note':'Exhaustive finite single-object abstraction, not machine-verified full protocol. No pre-retirement secret exfiltration or compromised anchor in positive model.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path); a=p.parse_args(); s=json.dumps(run(),indent=2)+'\n'
    if a.output: a.output.write_text(s)
    print(s,end='')
