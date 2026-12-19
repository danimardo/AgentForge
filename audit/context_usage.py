"""Aggregate only session-local document aliases. No text or path inspection."""
import json
from collections import Counter, defaultdict


def summarize(rows, label):
    groups=defaultdict(Counter)
    readers=defaultdict(set)
    seen=set()
    for r in rows:
        if r['project']!=label:
            continue
        category=r['category']
        group=groups[r['role'],category]
        group['calls']+=1
        if r['size'] is None:
            group['missing']+=1
        else:
            group['chars']+=r['size']
        if category=='mensaje':
            continue
        if r['partial']:
            group['partial']+=1
            continue
        doc=r['session'],r['batch'],r['document']
        agent=r['agent']
        if (doc,agent) in seen:
            group['again']+=1
        elif readers[doc]:
            group['other']+=1
        seen.add((doc,agent))
        readers[doc].add(agent)
    if not groups:
        return None
    shared=sum(len(v)>1 for v in readers.values())
    return dict(shared=shared,exclusive=len(readers)-shared,
                rows=[[role,cat,c['calls'],c['partial'],c['again'],c['other'],c['missing'],
                       round(c['chars']/4) if c['missing']<c['calls'] else None]
                      for (role,cat),c in sorted(groups.items())])


def load(db,label,start,end):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='context_events'").fetchone():
        return None
    rows=db.execute('SELECT data FROM context_events WHERE at>=? AND at<? ORDER BY at,rowid',(start,end))
    return summarize((json.loads(row[0]) for row in rows),label)
