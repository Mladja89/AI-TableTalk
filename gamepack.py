import json
from pathlib import Path
FILES=['loop.json','rules.md','tensions.md','evidence.md']
def detect(root):
    for base in (root/'Playtable',root):
        if base.is_dir() and (base/'loop.json').is_file():
            return base
def extract(docs):
    found=[d for d in docs if Path(d['file']).name=='loop.json']
    if not found:return None
    if len(found)>1:raise ValueError('Select one loop.json file.')
    d=found[0]
    if d['partial']:raise ValueError('The map is truncated. Select fewer files or shorten loop.json.')
    try:
        g=json.loads(d['text'])
        def check(condition,msg):
            if not condition:raise ValueError(msg)
        def strings(obj,keys):
            for k in keys.split():
                check(isinstance(obj.get(k),str) and obj[k].strip(), 'Missing text for '+k)
        check(g.get('version')==1,'Expected version 1')
        strings(g,'game revision')
        steps=g['steps']
        check(isinstance(steps,list) and 2<=len(steps)<=6,'Expected 2 to 6 steps')
        for st in steps:
            strings(st,'title state status source question')
            check(isinstance(st['options'],list) and len(st['options'])==2,'Each step needs two options')
            for o in st['options']:
                strings(o,'action now later')
                m=o.get('changes',{})
                check(isinstance(m,dict) and len(m)<=4 and all(type(v) in (int,float) and abs(v)<=1e12 for v in m.values()),'Use 0 to 4 numeric changes')
                o['changes']=m
        return g
    except (KeyError,AttributeError,TypeError,ValueError,RecursionError) as e:
        raise ValueError('Invalid loop.json. Ask your coding agent to repair it. '+str(e))
