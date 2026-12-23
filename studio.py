"""Local server for one person: saved chats, and the calls to the AIs. Requires Python 3.9+."""
import json, os, sys, threading, shutil, subprocess, tempfile, secrets, time, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import design, gamepack, reader, sources, talk, trials
from talk import names

ROOT=Path(__file__).resolve().parent
HOME=Path.home()/'.playtable' # The app's first name. Kept so existing saved games are found.
DB=HOME/'projects.json'
lock=threading.RLock()
token=secrets.token_hex(24)
TIME_LIMIT=180 # Seconds for one message. A mini-game may take twice as long.
READ_LIMIT=900 # Seconds for reading a whole game
WORK_LIMIT=480 # Seconds for one step of a design question
HIDDEN=0 # desktop.py changes this. In a text window the AIs must share it, so closing it stops them too.
running={} # The program that is writing each unfinished message
stopped=set()
talking=set()
closing=False
def uid(): return secrets.token_hex(8)
def save():
    HOME.mkdir(exist_ok=True,parents=True)
    f=DB.with_suffix('.tmp')
    text=json.dumps(data,ensure_ascii=False)
    for left in range(20,-1,-1):
        try:f.write_text(text,encoding='utf8',errors='replace');f.replace(DB);return
        except PermissionError:
            # On Windows a virus scanner or backup can hold the file for a moment.
            if not left:raise
            time.sleep(.1)
def load():
    global data
    data=json.loads(DB.read_text(encoding='utf8')) if DB.exists() else []
    for p in data:
        if p.pop('reading',None):p['unread']='Interrupted. Try again.'
        for c in [p]+p['sessions']:
            rest=c.pop('todo',[])
            if c.pop('working',None):c['now']=[];c['failed']='Interrupted. Try again.'
            for m in c.get('chat',[]):
                if m.pop('busy',None):m.pop('since',None);m.update(error='Interrupted. Try again.',rest=rest)
            c.get('chat',[]).sort(key=lambda m:'error' in m)
            for r in c.get('rounds',[]):
                for a in r['answers']+r.get('trial',{}).get('games',[]):
                    if a.get('busy'):a.clear();a['error']='Interrupted.'
def locate(name):
    path=shutil.which(name)
    if os.name=='nt' and name=='codex' and (not path or path.lower().endswith('.cmd')):
        # Support the WinGet package even when its short command alias is absent.
        base=os.environ.get('LOCALAPPDATA')
        if base:
            folder=Path(base)/'Microsoft'/'WinGet'/'Packages'/'OpenAI.Codex_Microsoft.Winget.Source_8wekyb3d8bbwe'
            exe=folder/'codex-x86_64-pc-windows-msvc.exe'
            if exe.is_file():return str(exe)
    return path
def stop(p):
    # On Windows the command can be a small .cmd file that starts the real program. Stop both.
    if os.name=='nt':subprocess.run(['taskkill','/F','/T','/PID',str(p.pid)],capture_output=True,creationflags=HIDDEN)
    p.kill()
def stop_all():
    global closing
    closing=True
    for p in list(running.values()):stop(p)
def ask(cmd,txt,folder,id,limit):
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf8',errors='replace',cwd=folder,creationflags=HIDDEN)
    running[id]=p
    if closing or id in stopped:stop(p)
    try:out,err=p.communicate(txt,timeout=limit)
    except subprocess.TimeoutExpired:
        stop(p);p.communicate()
        raise ValueError('No answer within '+str(round(limit/60))+' minutes. Try again.')
    finally:running.pop(id,None)
    if closing:raise ValueError('Stopped because the app was closed. Try again.')
    if p.returncode:raise ValueError((err or out or 'CLI failed. Check login.')[-600:])
    return out
def follow(cmd,txt,folder,id,limit,line):
    """Like ask, but hands over every line as soon as it arrives."""
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace',cwd=folder,creationflags=HIDDEN)
    running[id]=p;late=[]
    clock=threading.Timer(limit,lambda:(late.append(1),stop(p)));clock.daemon=True;clock.start()
    if closing or id in stopped:stop(p)
    try:
        try:p.stdin.write(txt);p.stdin.close()
        except OSError:pass # It has already stopped. The reason is in its output.
        for x in p.stdout:line(x)
        p.wait()
    finally:clock.cancel();p.stdout.close();running.pop(id,None)
    if closing:raise ValueError('Stopped because the app was closed. Try again.')
    if late:raise ValueError('Not finished after '+str(round(limit/60))+' minutes. Try a smaller folder, or pick the files yourself.')
    return p.returncode
def careful(txt,folder,effort,id,limit,opened=lambda files:None):
    """Claude without any tools. If it gets a folder, it can look at the files in there and nothing else."""
    path=locate('claude')
    if not path:raise ValueError('Missing claude on PATH. Install and sign in, then restart AI Table Talk.')
    with tempfile.TemporaryDirectory() as empty:
        seen=reader.Progress(folder or empty)
        def line(x):
            with lock:seen.line(x);opened(list(seen.files))
        code=follow(reader.command(path,not folder,effort),txt,folder or empty,id,limit,line)
    if 'unknown option' in seen.problem:raise ValueError('Your Claude Code is too old for this. Update it, then try again.')
    if code or not seen.answer:raise ValueError(seen.problem or 'Claude could not finish. Check that it is signed in.')
    return seen.answer,seen.files
def study(p,docs,id):
    """Claude reads a game and writes down how it works."""
    try:
        def opened(files):
            if p.get('reading',{}).get('id')==id:p['reading']['files']=files
        folder=None if docs else p['folder']
        raw,files=careful(reader.prompt(p,docs),folder,'high',id,READ_LIMIT,opened)
        result=dict(reader.read(raw),files=[d['file'] for d in docs] or files,hidden=reader.hidden(folder) if folder else [],at=time.time());error=None
    except Exception as e:error=str(e)[:700]
    with lock:
        if id in stopped:stopped.discard(id);return
        p.pop('reading',None)
        if error:p['unread']=error
        else:
            if p.pop('unnamed',None):p['name']=result['name']
            p['know']=result
        save()
def put_down(p):
    """Stop reading a game."""
    r=p.pop('reading',None)
    if not r:return
    stopped.add(r['id'])
    if r['id'] in running:threading.Thread(target=stop,args=(running[r['id']],),daemon=True).start()
def codex(effort):return ['codex','exec','-c','model_reasoning_effort='+effort,'--ephemeral','--sandbox','read-only','--disable','shell_tool','--skip-git-repo-check','-']
def answer(i,txt,kind,id):
    # Codex thinks for minutes at its highest setting. That is too long for a chat, so this app asks for less.
    # Your own Codex settings stay as they are.
    cmd=[['claude','-p','--tools','','--disallowedTools','mcp__*'],
         codex('medium' if kind=='game' else 'low')][i]
    path=locate(cmd[0])
    if not path:raise ValueError('Missing '+cmd[0]+' on PATH. Install and sign in, then restart AI Table Talk.')
    cmd[0]=path
    with tempfile.TemporaryDirectory() as folder:out=ask(cmd,txt,folder,id,TIME_LIMIT*(2 if kind=='game' else 1))
    return dict(game=trials.parse(out)) if kind=='game' else talk.read(out,kind)
def argue(p,c,docs):
    """One AI after the other, until nobody has a turn left."""
    while True:
        with lock:
            if closing or not c.get('todo'):
                c.pop('todo',None);talking.discard(c['id']);save();return
            kind=c['todo'].pop(0);i=talk.speaker(c)
            m=dict(id=uid(),who=i,kind=kind,busy=True,since=time.time())
            txt=trials.request(talk.story(p,c,docs)) if kind=='game' else talk.prompt(p,c,docs,kind)
            c['chat'].append(m);save()
        try:result=answer(i,txt,kind,m['id'])
        except Exception as e:result={'error':str(e)[:700]}
        with lock:
            if m['id'] in stopped:stopped.discard(m['id']);continue
            m.pop('busy');took=round(time.time()-m.pop('since'),1);m.update(result)
            if 'error' in result:
                # Last in line, even if the person said something in the meantime.
                m['rest']=c.get('todo',[]);c['todo']=[];c['chat'].remove(m);c['chat'].append(m)
            else:m['took']=took
            save()
def step(p,c,docs,run,key,i):
    """One AI does one part of a design question."""
    with lock:
        if c.get('working')!=run:return
        m=dict(id=uid(),key=key,who=i,since=time.time());c['now'].append(m);txt=design.prompt(p,c,docs,key,i);save()
    def opened(files):m['files']=files
    files=[]
    try:
        if i==0:raw,files=careful(txt,p['folder'] if key=='look' else None,'medium' if key=='look' else 'high',m['id'],WORK_LIMIT,opened)
        else:
            cmd=codex('low' if key=='check' else 'medium');cmd[0]=locate('codex')
            if not cmd[0]:raise ValueError('Missing codex on PATH. Install and sign in, then restart AI Table Talk.')
            with tempfile.TemporaryDirectory() as empty:raw=ask(cmd,txt,empty,m['id'],WORK_LIMIT)
        part=design.read(key,raw)
        if files:part['files']=files
    except Exception as e:part=dict(error=str(e)[:700])
    with lock:
        stopped.discard(m['id'])
        if c.get('working')!=run:return
        c['now'].remove(m)
        # A result without a fact check is still a result. The page says that nobody checked it.
        if key=='check' and 'error' in part:part=dict(wrong=[],skipped=part['error'])
        if 'error' in part:c['failed']=names[i]+': '+part['error']
        else:c['parts'][key]=dict(part,took=round(time.time()-m['since'],1))
        save()
def work(p,c,docs,run):
    """Every step of a design question. Finished steps are kept, so a second try only asks for what is missing."""
    for row in c['plan']:
        jobs=[threading.Thread(target=step,args=(p,c,docs,run,key,i),daemon=True) for key,i in row if key not in c['parts']]
        for j in jobs:j.start()
        for j in jobs:j.join()
        with lock:
            if closing or c.get('working')!=run:return
            if c.get('failed'):break
    with lock:
        if not c.get('failed'):
            try:design.finish(c)
            except Exception as e:c['failed']=str(e)[:300]
        c.pop('working');save()
def begin(p,c,docs):
    c.pop('failed',None);c.update(working=uid(),now=[]);save()
    threading.Thread(target=work,args=(p,c,docs,c['working']),daemon=True).start()
    return c['id']
def halt(m):
    stopped.add(m['id'])
    if m['id'] in running:threading.Thread(target=stop,args=(running[m['id']],),daemon=True).start()
def hush(c):
    """Stop a chat and drop the unfinished message."""
    if c.pop('working',None):
        for m in c['now']:halt(m)
        c['now']=[]
    c['todo']=[]
    for m in [m for m in c.get('chat',[]) if m.get('busy')]:
        c['chat'].remove(m);halt(m)
def find(items,id):
    return next(x for x in items if x['id']==id)
def action(b):
    op=b['op']
    def field(k,n=5000,optional=False):
        t=b.get(k,'').strip()
        if len(t)>n or (not optional and not t):raise ValueError('Check '+k+' (limit '+str(n)+' characters).')
        return t
    def go(p,c,docs,*todo):
        c['todo']=list(todo);c['chat']=[m for m in c['chat'] if 'error' not in m];save()
        if c['id'] not in talking:
            talking.add(c['id']);threading.Thread(target=argue,args=(p,c,docs),daemon=True).start()
        return c['id']
    def short(text):
        first=text.split('\n')[0].strip()
        return first if len(first)<=60 else first[:60].rsplit(' ',1)[0]+'…'
    if op=='state':return dict(projects=data,cli=[bool(locate(n.lower())) for n in names])
    if op=='map':
        project=find(data,b['p'])
        _,docs=sources.verified(project.get('link'))
        return gamepack.extract(docs)
    if op=='scan':return sources.scan(field('folder'))
    if op=='preview':
        x=sources.preview(field('folder'),b['files'])
        gamepack.extract(x['docs'])
        return x
    if op=='idea':
        text=field('text',18000);link,docs=sources.verified(b.get('link'))
        p=dict(id=uid(),link=link,name=short(text),brief='',memory=[],sessions=[],chat=[dict(id=uid(),who='you',text=text)])
        data.insert(0,p)
        return go(p,p,docs,*['say']*2*len(names))
    if op=='read':
        # A game has no chat of its own. Its discussions are its sessions.
        p=find(data,b['p']) if b.get('p') else None
        if p and 'chat' in p:raise ValueError('This is an idea, not a game.')
        if p and p.get('reading'):raise ValueError('Claude is already reading it.')
        link=b.get('link') or (None if b.get('folder') or not p or p.get('folder') else p['link'])
        link,docs=sources.verified(link)
        folder='' if link else str(sources.rootpath(b.get('folder') or (p or {}).get('folder','')))
        if not p:p=dict(id=uid(),link=None,name=Path(folder or link['folder']).name[:70],brief='',memory=[],sessions=[],unnamed=True);data.insert(0,p)
        if link:p['link']=link;p.pop('folder',None)
        else:p['folder']=folder
        p.pop('unread',None);p['reading']=dict(id=uid(),since=time.time(),files=[]);save()
        threading.Thread(target=study,args=(p,docs,p['reading']['id']),daemon=True).start()
        return p['id']
    p=find(data,b['p'])
    if op=='link':p['link'],_=sources.verified(b.get('link'))
    elif op=='brief':
        name=field('name',70);p.update(brief=field('brief',18000,True))
        if name!=p['name']:p['name']=name;p.pop('unnamed',None)
    elif op=='memory':
        if b['kind'] not in ['Approved','Rejected','Playtest','Open question']:raise ValueError('Unknown category')
        item=dict(id=b.get('id') or uid(),kind=b['kind'],text=field('text'),source=field('source',250,True))
        if b.get('id'):find(p['memory'],b['id']).update(item)
        else:p['memory'].insert(0,item)
    elif op=='remove':p['memory'].remove(find(p['memory'],b['id']))
    elif op=='delete':
        # Files in a connected folder are never touched.
        gone=find(p['sessions'],b['s']) if b.get('s') else p
        for c in [gone]+gone.get('sessions',[]):hush(c)
        if gone is p:put_down(p);data.remove(p)
        else:p['sessions'].remove(gone)
    elif op=='put_down':put_down(p)
    elif op=='work':
        # A design question about a game: a problem to fix, or an idea to test.
        if not p.get('know'):raise ValueError('Let Claude read your game first.')
        other=next((c for x in data for c in x['sessions'] if c.get('working')),None)
        if other:raise ValueError('They are still working on “'+other['title']+'”. Wait for it, or stop it first.')
        if b['kind'] not in ('fix','idea'):raise ValueError('Unknown operation')
        text=field('text',4000);_,docs=sources.verified(p.get('link'))
        if p.get('folder') and not Path(p['folder']).is_dir():raise ValueError('Your game’s folder can’t be found. Choose Read it again and pick it once more.')
        c=dict(id=uid(),q=text,title=short(text),kind=b['kind'],parts={},plan=design.plan(b['kind'],bool(p.get('folder'))))
        if b.get('problem'):c['problem']=field('problem',200)
        if b.get('after'):
            old=find(p['sessions'],b['after'])
            if not old.get('result'):raise ValueError('Wait for their result first.')
            was=old.get('before',{})
            c['before']=dict(q=was.get('q') or old['q'],seen=(was.get('seen',[])+[dict(name=d['name'],idea=d['idea']) for d in old['result']['directions']]+([dict(their_answer=old['q'])] if was else []))[-12:])
        p['sessions'].insert(0,c)
        return begin(p,c,docs)
    elif op in ('say','more','sum','game','again','stop'):
        c=find(p['sessions'],b['s']) if b.get('s') else p;rounds=1
        if c is p and 'chat' not in p:
            if op!='say':raise ValueError('Ask something first.')
            c=dict(id=uid(),q=short(field('text',4000)),chat=[]) # A new discussion about this game
            rounds=2
        if c.get('kind'):
            if op=='stop':hush(c);c.pop('todo');save();return True
            if op!='again' or c.get('working') or c.get('done'):raise ValueError('This is not a chat.')
            return begin(p,c,sources.verified(p.get('link'))[1])
        chat=c.setdefault('chat',[]);busy=next((m for m in chat if m.get('busy')),None)
        if op=='stop':hush(c);save();return True
        if busy and op!='say':raise ValueError('They are still arguing.')
        link,docs=sources.verified(p.get('link'))
        if op=='say':
            marks=[dict(do=x['do'],id=str(x['id'])[:40],text=str(x['text'])[:600]) for x in b.get('marks',[])[:8] if x['do'] in ('keep','attack')]
            chat.append(dict(id=uid(),who='you',text=field('text',4000,bool(marks)),marks=marks))
            if c is not p and c not in p['sessions']:p['sessions'].insert(0,c)
            return go(p,c,docs,*['say']*max(rounds*len(names),len(c.get('todo',[]))))
        if op=='again':
            if not chat or 'error' not in chat[-1]:raise ValueError('Already answered')
            failed=chat.pop();return go(p,c,docs,failed.get('kind','say'),*failed.get('rest',[]))
        return go(p,c,docs,*(['say']*len(names) if op=='more' else [op]))
    else:raise ValueError('Unknown operation')
    save();return True
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,x,code=200,mime='application/json'):
        body=(json.dumps(x) if mime=='application/json' else x).encode()
        self.send_response(code);self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store');self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if self.path!='/' or self.headers.get('Host')!=host:return self.send_error(404)
        self.reply((ROOT/'index.html').read_text(encoding='utf8').replace('TOKEN_HERE',token),200,'text/html')
    def do_POST(self):
        if self.path!='/api' or self.headers.get('Host')!=host or self.headers.get('X-Studio')!=token:return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<150000:
                if n<2000000:self.rfile.read(max(n,0)) # Take it off the line first, or the sender never sees the answer.
                raise ValueError('Request too large')
            body=json.loads(self.rfile.read(n))
            if body.get('op')=='browse':return self.reply(sources.choose())
            with lock:self.reply(action(body))
        except Exception as e:self.reply({'error':str(e) or 'Refresh and try again'},400)
class Server(ThreadingHTTPServer):
    # Windows would otherwise let a second copy share the port and overwrite saved games.
    allow_reuse_address=os.name!='nt'
def serve():
    global host
    server=Server(('127.0.0.1',47831),Handler)
    host='127.0.0.1:47831'
    return server
if __name__=='__main__':
    load()
    try:server=serve()
    except OSError:sys.exit('Port 47831 in use. Check for an open AI Table Talk window.')
    print('AI Table Talk   http://'+host+'   Keep this window open. Ctrl+C to stop.',flush=True)
    if '--no-browser' not in sys.argv:webbrowser.open('http://'+host)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:stop_all()
