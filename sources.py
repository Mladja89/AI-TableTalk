import gamepack
"""Read-only selection of game source material. Never execute project code."""
import hashlib, os, re, subprocess, sys, stat
from pathlib import Path

IGNORE=set('node_modules bin obj build builds target temp library logs packagesaved intermediates artifacts dist vendor thirdparty third_party addons deriveddata binaries intermediate saved exports cache coverage generated testsnapshots __pycache__ venv env'.split())
EXT=set('md txt cs gd tscn tres godot swift kt cpp h hpp c lua rs js ts tsx jsx py json yaml yml gdshader rpy'.split())
SENSITIVE=re.compile(r'secret|password|token|credential|private.?key|api.?key|firebase|google.services|appsettings|package-lock|manifest.json|\.min\.|\.lock\.|authconfig',re.I)
PRIORITY=re.compile('gameplay|design|mechanic|core.?loop|game.?manager|player|simulation|rules|turn|economy|resources?|building|colony|settlement|game.?state|readme',re.I)
LIMIT=48000
def choose():
    prog="""import tkinter as tk,json
from tkinter import filedialog
w=tk.Tk()
w.withdraw()
w.attributes('-topmost',True)
print(json.dumps(filedialog.askdirectory(parent=w,title='Select the game project folder')))
w.destroy()"""
    import json
    r=subprocess.run([sys.executable,'-c',prog],capture_output=True,timeout=180)
    if r.returncode:raise ValueError('Folder picker unavailable. Paste the full path instead.')
    return json.loads(r.stdout)
def rootpath(t):
    t=t.strip().strip('"')
    if t.startswith(('\\\\','//')):raise ValueError('Choose a local project folder.')
    p=Path(t)
    if not p.is_absolute() or not p.is_dir():raise ValueError('Paste the full path to a game folder on this computer.')
    p=p.resolve()
    if p==Path.home().resolve() or p==p.parent:raise ValueError('Choose a specific project folder.')
    return p
def skip(p):
    info=p.lstat()
    return p.name.startswith('.') or p.name.lower() in IGNORE or SENSITIVE.search(p.name) or stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&1024
def scan(t):
    root=rootpath(t);files=[];seen=0;partial=False
    base=gamepack.detect(root)
    if base and not skip(base):
        pack=[(base/name).relative_to(root).as_posix() for name in gamepack.FILES if (base/name).is_file() and not skip(base/name)]
        if pack and pack[0].endswith('loop.json'):
            return dict(folder=str(root),name=base.parent.name if base.name.lower()=='playtable' else root.name,files=pack,partial=False,pack=True)
    for folder,dirs,names in os.walk(root):
        seen+=1
        if seen>6000 or len(files)>=6000:partial=True;break
        keep=[]
        for d in dirs:
            try:
                if not skip(Path(folder)/d):keep.append(d)
            except OSError:pass
        dirs[:]=sorted(keep)
        for name in names:
            f=Path(folder)/name
            try:
                if f.suffix.lower()[1:] in EXT and not skip(f) and f.is_file() and 0<f.stat().st_size<=1500000:
                    files.append(f.relative_to(root).as_posix())
                    if len(files)>=6000:partial=True;break
            except OSError:pass
    files.sort(key=lambda x:(not bool(PRIORITY.search(Path(x).stem)),not x.endswith('.md'),x.count('/'),x.lower()))
    if not files:raise ValueError('No supported text files here. Try the project root or scripts folder.')
    return dict(folder=str(root),name=root.name,files=files,partial=partial)
def preview(t,files):
    root=rootpath(t)
    if not isinstance(files,list) or not 1<=len(files)<=12:raise ValueError('Select 1 to 12 files.')
    docs=[]
    for name in files:
        rel=Path(name)
        if rel.anchor or '..' in rel.parts or ':' in name or rel.suffix.lower()[1:] not in EXT:raise ValueError('Invalid selection.')
        f=root
        for part in rel.parts:
            f=f/part
            if skip(f):raise ValueError('Excluded file or link. Select another file.')
        if not f.resolve().is_relative_to(root) or not f.is_file():raise ValueError('Missing project file.')
        with f.open('rb') as stream:raw=stream.read(1500001)
        if len(raw)>1500000 or b'\0' in raw:raise ValueError('Choose smaller UTF-8 text files.')
        try:text=raw.decode('utf-8-sig')
        except UnicodeDecodeError:raise ValueError(name+' is not saved as UTF-8 text. Save it as UTF-8 or deselect it.')
        if re.search(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY|\bsk-[a-zA-Z0-9_-]{20,}',text):raise ValueError('Possible secret in '+name+'. Deselect that file.')
        docs.append(dict(file=name,text=text))
    # Share unused space from short documents between the longer ones.
    budget=LIMIT
    for i,d in enumerate(sorted(docs,key=lambda d:len(d['text']))):
        n=budget//(len(docs)-i)
        d['partial']=len(d['text'])>n
        d['text']=d['text'][:n];budget-=len(d['text'])
    digest=hashlib.sha256(repr(docs).encode()).hexdigest()
    return dict(folder=str(root),files=files,digest=digest,docs=docs)
def verified(b):
    if not b:return None,[]
    try:x=preview(b['folder'],b['files'])
    except OSError:raise ValueError('Your files can’t be found. Open More, choose Change files and check them.')
    if b.get('digest')!=x['digest']:raise ValueError('Your files changed. Open More, choose Change files and check them again.')
    docs=x.pop('docs')
    gamepack.extract(docs)
    return x,docs
