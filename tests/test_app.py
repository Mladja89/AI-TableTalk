"""Tests the whole app behind the screens with stand-in AIs.  Run:  python tests/test_app.py"""
import sys
sys.dont_write_bytecode=True
import http.client, itertools, json, os, random, shutil, subprocess, tempfile, threading, time, unittest
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent.parent),str(Path(__file__).resolve().parent)]
import fake_ai

NODE=shutil.which('node')
BOX=tempfile.mkdtemp(prefix='table-talk-test-')
os.environ.update(fake_ai.install(BOX))
import gamepack, sources, studio, trials
for name in ('claude','codex'):
    assert str(studio.locate(name)).startswith(BOX),'Stopped. The tests would have used the real '+name
assert str(studio.DB).startswith(BOX),'Stopped. The tests would have used real saved games.'

class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        studio.load()
        cls.server=studio.Server(('127.0.0.1',0),studio.Handler)
        studio.host='127.0.0.1:'+str(cls.server.server_address[1])
        threading.Thread(target=cls.server.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close()
    def setUp(self):
        self.box=Path(tempfile.mkdtemp(dir=BOX));os.environ['FAKE_AI_DIR']=str(self.box)
        studio.data.clear();studio.stopped.clear()

    # Helpers
    def http(self,method,path,body=None,**headers):
        c=http.client.HTTPConnection(studio.host,timeout=30);c.request(method,path,body,headers)
        r=c.getresponse();t=r.read().decode();c.close();return r.status,t
    def api(self,op,**b):
        code,t=self.http('POST','/api',json.dumps(dict(op=op,**b)),**{'X-Studio':studio.token});return code,json.loads(t)
    def ok(self,op,**b):
        code,x=self.api(op,**b);self.assertEqual(code,200,x);return x
    def no(self,message,op,**b):
        code,x=self.api(op,**b);self.assertEqual(code,400,x);self.assertIn(message,x['error'])
    def plan(self,**who):
        for k,v in who.items():(self.box/('plan-'+k+'.json')).write_text(json.dumps(v))
    def calls(self,who):
        f=self.box/('calls-'+who+'.jsonl');return [json.loads(x) for x in f.read_text(encoding='utf8').splitlines()] if f.exists() else []
    def game(self):return next(x for x in self.ok('state')['projects'] if x['id']==self.p)
    def chat(self,s=None):return (next(x for x in self.game()['sessions'] if x['id']==s) if s else self.game()).get('chat',[])
    def wait(self,s=None,limit=30):
        end=time.time()+limit
        while time.time()<end:
            c=next(x for x in self.game()['sessions'] if x['id']==s) if s else self.game()
            if 'todo' not in c:return c['chat']
            time.sleep(.05)
        self.fail('Still busy after '+str(limit)+' seconds')
    def start(self,text='A game where you collect coins, but nobody knows why.',**b):self.p=self.ok('idea',text=text,**b)
    def idea(self,*a,**b):self.start(*a,**b);return self.wait()
    def older(self):
        """A saved game from before the chat."""
        card=lambda t:dict(files=[],card=dict(title=t,idea='Idea of '+t))
        r=lambda note,x:dict(stage='Pitch',note=note,answers=[card('Heavy coins'+x),card('Coin shop'+x)])
        studio.data.append(dict(id='old',link=None,name='Old game',brief='Old brief',memory=[],sessions=[dict(id='s1',mode='Debate',q='Why collect coins?',rounds=[r('',''),r('Keep the shop.',' two')]),dict(id='s2',mode='Debate',q='Second?',rounds=[])]))
        studio.save();studio.load();self.p='old'
    def folder(self,**files):
        root=Path(tempfile.mkdtemp(dir=BOX))/'My Game';root.mkdir()
        for name,text in files.items():
            f=root/name.replace('__','/').replace('_DOT_','.');f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(text if isinstance(text,bytes) else text.encode())
        return root
    def connect(self,root,files):
        link=self.ok('preview',folder=str(root),files=files);link.pop('docs');self.ok('link',p=self.p,link=link);return link

    # Only this computer, only this page
    def test_strangers_are_kept_out(self):
        self.assertEqual(self.http('GET','/')[0],200)
        self.assertEqual(self.http('GET','/',Host='evil.example')[0],404)
        for path in ('/studio.py','/../studio.py','/index.html'):self.assertEqual(self.http('GET',path)[0],404)
        self.assertEqual(self.http('POST','/api','{"op":"state"}')[0],403)
        self.assertEqual(self.http('POST','/api','{"op":"state"}',Host='evil.example',**{'X-Studio':studio.token})[0],403)
        self.assertEqual(self.http('POST','/api','x'*150001,**{'X-Studio':studio.token})[0],400)
    def test_second_copy_is_refused(self):
        with self.assertRaises(OSError):studio.Server(self.server.server_address,studio.Handler)

    # Discussions
    def test_they_take_turns(self):
        a=self.idea();self.assertEqual([m['who'] for m in a],['you',0,1,0,1]);self.assertTrue(all(m['text'] for m in a))
        self.assertIn(a[2]['keep'],a[1]['text']);self.assertIn(a[2]['attack'],a[1]['text'])
        first,second=self.calls('claude');self.assertIn(a[0]['text'],first['prompt']);self.assertNotIn(a[1]['text'],first['prompt'])
        for m in a[:3]:self.assertIn(m['text'],second['prompt'])
        for c in (first,second):self.assertNotEqual(Path(c['cwd']),fake_ai.APP);self.assertFalse(Path(c['cwd']).exists())
        self.assertEqual(first['args'][first['args'].index('--tools')+1],'')
        x=self.calls('codex')[0]['args'];self.assertIn('shell_tool',x);self.assertIn('model_reasoning_effort=low',x)
        self.ok('more',p=self.p);self.assertEqual([m['who'] for m in self.wait()][5:],[0,1])
    def test_person_marks_parts(self):
        a=self.idea();self.no('Check text','say',p=self.p,text=' ')
        self.ok('say',p=self.p,text='',marks=[dict(do='keep',id=a[1]['id'],text='The start is good.'),dict(do='attack',id=a[2]['id'],text='Show the danger first'),dict(do='other',id='x',text='No')])
        b=self.wait();self.assertEqual([m['who'] for m in b][5:],['you',0,1]);self.assertEqual(len(b[5]['marks']),2)
        x=self.calls('claude')[-1]['prompt'];self.assertIn('wants to keep this part: "The start is good."',x);self.assertIn('wants you to attack this part: "Show the danger first"',x)
    def test_person_can_jump_in(self):
        self.plan(claude=['slow0.7']);self.start();self.ok('say',p=self.p,text='What about kids?');a=self.wait()
        self.assertEqual([m['who'] for m in a],['you',0,'you',1,0,1]);self.assertIn('What about kids?',self.calls('codex')[0]['prompt'])
        self.assertNotIn('What about kids?',self.calls('claude')[0]['prompt'])
    def test_long_chats_stay_short_for_the_ais(self):
        a=self.idea()
        for i in range(8):self.ok('say',p=self.p,text='Message number '+str(i));self.wait()
        x=self.calls('codex')[-1]['prompt'];self.assertIn(a[0]['text'],x);self.assertNotIn('Message number 0',x);self.assertIn('Message number 7',x)
    def test_sum_and_mini_game(self):
        self.idea();self.ok('sum',p=self.p);a=self.wait();self.assertEqual({'settled','open','next'}-set(a[-1]),set())
        self.plan(claude=[],codex=['unfair']);self.ok('game',p=self.p);a=self.wait();self.assertIn('no winning path',a[-1]['error']);self.assertEqual(a[-1]['kind'],'game')
        self.ok('again',p=self.p);a=self.wait();self.assertEqual(a[-1]['game']['title'],fake_ai.GAME['title']);self.assertGreater(a[-1]['game']['paths'][0],0)
        self.assertIn(a[0]['text'],self.calls('codex')[-1]['prompt']);self.ok('more',p=self.p);self.assertIn('small card game',self.calls('claude')[-1]['prompt'] if self.wait() else '')
    def test_answers_in_the_wrong_format(self):
        self.plan(claude=['chatty','plain']);a=self.idea();self.assertNotIn('{',a[1]['text']);self.assertEqual(a[3]['text'],'Just a sentence without the format.')
    def test_failed_message_can_be_tried_again(self):
        for kind in ('broken','missing','fail'):
            with self.subTest(kind):
                self.plan(codex=[kind]);a=self.idea();self.assertEqual(len(a),3);self.assertIn('error',a[2])
                self.ok('again',p=self.p);a=self.wait();self.assertEqual([m['who'] for m in a],['you',0,1,0,1]);self.no('Already','again',p=self.p)
        self.plan(codex=['fail']);self.idea();self.ok('say',p=self.p,text='Go on');a=self.wait()
        self.assertEqual([m['who'] for m in a],['you',0,'you',1,0]);self.assertFalse(any('error' in m for m in a))
    def test_failure_after_jumping_in(self):
        self.plan(claude=['slow0.5'],codex=[]);self.start();self.ok('say',p=self.p,text='One more thing');self.plan(codex=['fail'])
        a=self.wait();self.assertIn('error',a[-1]);self.ok('again',p=self.p);self.assertEqual([m['who'] for m in self.wait()],['you',0,'you',1,0,1])
    def test_only_one_thing_at_a_time(self):
        self.plan(claude=['slow1']);self.start()
        for op in ('more','sum','game','again'):self.no('still arguing',op,p=self.p)
        self.wait()
    def test_stop(self):
        self.plan(claude=['slow12']);self.start()
        while not self.calls('claude'):time.sleep(.05)
        t=time.time();self.ok('stop',p=self.p);self.assertEqual(len(self.chat()),1)
        self.ok('say',p=self.p,text='Again, please');a=self.wait();self.assertLess(time.time()-t,8);self.assertEqual([m['who'] for m in a][:3],['you','you',0]);self.assertFalse(studio.running)
    def test_delete(self):
        self.idea();gone=self.p;self.idea('Another idea');self.ok('delete',p=gone);self.assertEqual([x['name'] for x in self.ok('state')['projects']],['Another idea'])
        self.plan(claude=['slow12']);self.start('Still running');self.ok('delete',p=self.p);studio.load();self.assertEqual([x['name'] for x in studio.data],['Another idea'])
        self.older();self.ok('delete',p='old',s='s1');self.assertEqual([x['id'] for x in self.game()['sessions']],['s2'])
        self.ok('delete',p='old',s='s2');self.assertEqual(self.game()['sessions'],[]);self.ok('delete',p='old');self.assertEqual(len(self.ok('state')['projects']),1)
        end=time.time()+8
        while studio.running and time.time()<end:time.sleep(.05)
        self.assertFalse(studio.running)
    def test_older_saved_games_go_on(self):
        self.older();before=self.game()['sessions'][0]['rounds'];self.ok('say',p='old',s='s1',text='Go on');a=self.wait('s1')
        self.assertEqual([m['who'] for m in a],['you',0,1]);self.assertEqual(self.game()['sessions'][0]['rounds'],before);self.assertNotIn('chat',self.game())
        for t in ('Why collect coins?','Heavy coins','Coin shop two','Keep the shop.','Old brief'):self.assertIn(t,self.calls('claude')[0]['prompt'])
    def test_too_slow_answer_stops(self):
        real=studio.TIME_LIMIT;studio.TIME_LIMIT=1.5
        try:
            self.plan(claude=['slow12']);t=time.time();a=self.idea()
            self.assertIn('No answer',a[-1]['error']);self.assertLess(time.time()-t,8,'The time limit did not work')
        finally:studio.TIME_LIMIT=real
    def test_closing_the_app_stops_the_ais(self):
        self.plan(claude=['slow12']);self.start()
        while not self.calls('claude'):time.sleep(.05)
        t=time.time();studio.stop_all()
        while studio.running or studio.talking:time.sleep(.05)
        studio.closing=False;self.assertLess(time.time()-t,5);self.assertIn('app was closed',self.chat()[-1]['error'])
        studio.load();self.ok('again',p=self.p);self.assertEqual(len(self.wait()),5)
    def test_missing_ai(self):
        old=os.environ['PATH'];os.environ['PATH']=''
        try:self.assertEqual(self.ok('state')['cli'],[False,False]);self.assertIn('Missing claude',self.idea()[-1]['error'])
        finally:os.environ['PATH']=old

    # Saving
    def test_chats_survive_a_restart(self):
        self.idea();self.ok('game',p=self.p);self.wait();before=self.game();studio.load();self.assertEqual(self.game(),before)
    def test_interrupted_message_can_be_tried_again(self):
        self.idea();c=studio.data[0];c['chat'][3:]=[dict(id='m',who=0,kind='say',busy=True,since=1),dict(id='y',who='you',text='Wait',marks=[])];c['todo']=['say'];studio.save();studio.load()
        a=self.chat();self.assertIn('Interrupted',a[-1]['error']);self.assertNotIn('todo',self.game())
        self.ok('again',p=self.p);self.assertEqual([m['who'] for m in self.wait()],['you',0,1,'you',0,1])
    def test_cut_off_emoji_does_not_stop_saving(self):
        self.plan(claude=['emoji']);self.idea()
        self.api('memory',p=self.p,kind='Approved',text='Cut \ud83d');self.ok('memory',p=self.p,kind='Approved',text='Saved after emoji')
        studio.load();self.assertEqual(self.game()['memory'][0]['text'],'Saved after emoji')
    def test_time_is_recorded(self):
        self.plan(claude=['slow0.3']);a=self.idea()
        self.assertGreaterEqual(a[1]['took'],.3);self.assertNotIn('since',a[1])
    def test_save_waits_for_a_busy_file(self):
        self.idea();real,tries=Path.replace,[]
        def busy(f,to):
            tries.append(1)
            if len(tries)<4:raise PermissionError('in use')
            return real(f,to)
        Path.replace=busy
        try:self.ok('memory',p=self.p,kind='Approved',text='Kept')
        finally:Path.replace=real
        studio.load();self.assertEqual(self.game()['memory'][0]['text'],'Kept')
    def test_languages(self):
        self.idea('Žaba 青蛙');self.ok('brief',p=self.p,name='Žaba 青蛙 🐸',brief='čćšđž');self.ok('more',p=self.p);self.wait();studio.load()
        self.assertEqual(self.game()['name'],'Žaba 青蛙 🐸');self.assertIn('čćšđž',self.calls('claude')[-1]['prompt'])
    def test_notes(self):
        self.idea();n=dict(p=self.p,kind='Approved',text='One');self.ok('memory',**n);i=self.game()['memory'][0]['id']
        self.ok('memory',**{**n,'id':i,'text':'Two'});self.assertEqual([x['text'] for x in self.game()['memory']],['Two'])
        self.ok('remove',p=self.p,id=i);self.assertEqual(self.game()['memory'],[])
        self.no('limit','memory',**{**n,'text':'x'*5001});self.no('category','memory',**{**n,'kind':'Other'})

    # Game folders
    def test_scan_and_send_files(self):
        root=self.folder(Rules_DOT_md='Six coins.',Player_DOT_cs='class Player{}',secrets_DOT_json='{}',_DOT_env='KEY=1',node_modules__a_DOT_js='x',art_DOT_png='x')
        x=self.ok('scan',folder=str(root));self.assertEqual(sorted(x['files']),['Player.cs','Rules.md'])
        link=self.ok('preview',folder=str(root),files=['Rules.md']);link.pop('docs');self.idea(link=link)
        self.assertIn('Six coins.',self.calls('claude')[0]['prompt']);self.assertIn('Six coins.',self.calls('codex')[0]['prompt'])
        (root/'Rules.md').write_text('Seven coins.');self.no('files changed','say',p=self.p,text='Go on');self.assertEqual(len(self.chat()),5)
        self.connect(root,['Rules.md']);self.ok('more',p=self.p);self.wait();self.assertIn('Seven coins.',self.calls('codex')[-1]['prompt'])
        self.ok('link',p=self.p,link=None);self.ok('more',p=self.p);self.wait();self.assertNotIn('Seven coins.',self.calls('codex')[-1]['prompt'])
    def test_private_files_are_refused(self):
        root=self.folder(ok_DOT_md='x',key_DOT_md='-----BEGIN PRIVATE KEY',secret_DOT_md='x',bin_DOT_md=b'a\0b');(root.parent/'outside.md').write_text('x')
        for f in ('../outside.md','key.md','secret.md','bin.md',str(root.parent/'outside.md'),'ok.md:x','missing.md','ok.exe'):
            with self.subTest(f):self.assertEqual(self.api('preview',folder=str(root),files=[f])[0],400)
        for f in (str(Path.home()),'relative','//server/share',Path(BOX).anchor):
            with self.subTest(f):self.assertEqual(self.api('scan',folder=f)[0],400)
    def test_old_encoding_names_the_file(self):
        self.no('old.md','preview',folder=str(self.folder(old_DOT_md='Größe'.encode('latin1'))),files=['old.md'])
    def test_long_files_are_shortened(self):
        root=self.folder(a_DOT_md='a'*60000,b_DOT_md='b'*1000);d=self.ok('preview',folder=str(root),files=['a.md','b.md'])['docs']
        self.assertEqual([(len(x['text']),x['partial']) for x in d],[(47000,True),(1000,False)])
    def test_gameplay_map(self):
        step=dict(title='T',state='S',status='Implemented',source='a.cs',question='Q?',options=[dict(action='A',now='n',later='l',changes=dict(Gold=1)),dict(action='B',now='n',later='l')])
        good=dict(version=1,game='G',revision='r',steps=[step,step])
        root=self.folder(Playtable__loop_DOT_json=json.dumps(good),Playtable__rules_DOT_md='R');x=self.ok('scan',folder=str(root))
        self.assertTrue(x['pack']);self.assertEqual(x['name'],'My Game');self.idea();self.connect(root,x['files']);self.assertEqual(len(self.ok('map',p=self.p)['steps']),2)
        inside=self.ok('scan',folder=str(root/'Playtable'));self.assertEqual(inside['name'],'My Game')
        for bad in (dict(good,version=2),dict(good,steps=[step]),dict(good,steps=[step,{}]),[],dict(good,game='')):
            (root/'Playtable'/'loop.json').write_text(json.dumps(bad));self.no('Invalid loop.json','preview',folder=str(root),files=x['files'])

    # Your own game
    def read(self,root=None,**b):
        self.p=self.ok('read',**(dict(folder=str(root)) if root else {}),**b);return self.done()
    def done(self,limit=20):
        end=time.time()+limit
        while time.time()<end:
            g=self.game()
            if 'reading' not in g:return g
            time.sleep(.05)
        self.fail('Still reading')
    def test_claude_reads_a_game(self):
        root=self.folder(Rules_DOT_md='Eight moves.',src__Farm_DOT_cs='class Farm{}',_DOT_env='KEY=1',src__SecretDoor_DOT_cs='x',node_modules__secret_DOT_js='x',secret_DOT_png='x',MySecrets__a_DOT_md='x');before={f:f.read_bytes() for f in root.rglob('*') if f.is_file()}
        g=self.read(root);self.assertEqual(g['name'],'Little Farm');self.assertEqual(g['know']['files'],['MySecrets/a.md','Rules.md','src/Farm.cs']);self.assertEqual(g['know']['hidden'],['MySecrets/','.env','src/SecretDoor.cs']);self.assertEqual([x['when'] for x in g['know']['problems']],[['middle','late'],['start','middle','late'],['late']])
        self.assertEqual(before,{f:f.read_bytes() for f in root.rglob('*') if f.is_file()})
        c=self.calls('claude')[0];a=c['args'];self.assertEqual(Path(c['cwd']),root.resolve())
        self.assertEqual(a[a.index('--tools')+1],'Read,Glob')
        for x in ('--restricted','--safe-mode','--strict-mcp-config','Read(**/.env*)','Read(**/*secret*)','Read(**/*Secret*)','Read(**/*.pem)'):self.assertIn(x,a)
        self.ok('brief',p=self.p,name='My farm',brief='Crops can die now.');g=self.read(p=self.p);self.assertEqual(g['name'],'My farm');self.assertIn('Crops can die now.',self.calls('claude')[1]['prompt'])
    def test_they_argue_about_the_real_game(self):
        self.read(self.folder(Rules_DOT_md='x'));self.no('Ask something first','sum',p=self.p);self.assertNotIn('chat',self.game())
        self.ok('brief',p=self.p,name='Little Farm',brief='The shop is new.')
        s=self.ok('say',p=self.p,text='How does day 3 stay fun?');a=self.wait(s);self.assertEqual([m['who'] for m in a],['you',0,1,0,1])
        for who in ('claude','codex'):
            x=self.calls(who)[-1]['prompt']
            for t in ('How does day 3 stay fun?','Planting costs 2 coins','The shop is new.','Use its real rules'):self.assertIn(t,x)
        self.ok('say',p=self.p,s=s,text='And day 4?');self.assertEqual(len(self.wait(s)),8);t=self.ok('say',p=self.p,text='Second question');self.wait(t);self.assertEqual([x['id'] for x in self.game()['sessions']],[t,s])
        self.idea('No game here');self.assertNotIn('Use its real rules',self.calls('codex')[-1]['prompt'])
    def test_reading_picked_files_only(self):
        root=self.folder(Rules_DOT_md='Six coins.',Other_DOT_md='Hidden plan.');link=self.ok('preview',folder=str(root),files=['Rules.md']);link.pop('docs')
        g=self.read(link=link);self.assertEqual(g['know']['files'],['Rules.md']);self.assertEqual(g['know']['hidden'],[]);c=self.calls('claude')[0]
        self.assertEqual(c['args'][c['args'].index('--tools')+1],'');self.assertNotEqual(Path(c['cwd']),root.resolve());self.assertIn('Six coins.',c['prompt']);self.assertNotIn('Hidden plan.',c['prompt'])
        (root/'Rules.md').write_text('Seven coins.');self.no('files changed','read',p=self.p)
    def test_reading_can_fail_and_go_again(self):
        root=self.folder(Rules_DOT_md='x')
        for kind,text in (('fail','Not signed in'),('broken','in pieces'),('nogame','holiday photos'),('old','too old')):
            with self.subTest(kind):
                self.plan(claude=[kind]);g=self.read(root);self.assertIn(text,g['unread']);self.assertNotIn('know',g);self.assertEqual(g['name'],'My Game')
                g=self.read(p=self.p);self.assertIn('know',g);self.assertNotIn('unread',g)
        self.plan(claude=['fail']);g=self.read(p=self.p);self.assertIn('know',g);self.assertIn('unread',g)
        self.older();self.assertEqual(self.read(root,p='old')['name'],'Old game')
        for f in (str(Path.home()),'relative',Path(BOX).anchor):self.assertEqual(self.api('read',folder=f)[0],400)
    def test_stop_reading(self):
        self.plan(claude=['slow12']);t=time.time();self.p=self.ok('read',folder=str(self.folder(a_DOT_md='x')));self.no('already reading','read',p=self.p)
        while not self.calls('claude'):time.sleep(.05)
        self.ok('put_down',p=self.p);self.assertNotIn('reading',self.game())
        while studio.running:time.sleep(.05)
        self.assertLess(time.time()-t,8);self.assertNotIn('unread',self.game())
        self.plan(claude=['slow12']);self.ok('read',p=self.p);studio.save();studio.load();self.assertIn('Interrupted',self.game()['unread'])
        self.ok('delete',p=self.p);self.assertEqual(self.ok('state')['projects'],[])
        for id in list(studio.running):studio.stop(studio.running[id])
    def test_reading_takes_too_long(self):
        real=studio.READ_LIMIT;studio.READ_LIMIT=1.5
        try:self.plan(claude=['slow12']);t=time.time();self.assertIn('Not finished',self.read(self.folder(a_DOT_md='x'))['unread']);self.assertLess(time.time()-t,8)
        finally:studio.READ_LIMIT=real

    # Design questions
    def work(self,kind='fix',text='Watering everything is always right.',**b):
        id=self.ok('work',p=self.p,kind=kind,text=text,**b);return self.worked(id)
    def session(self,id):return next(x for x in self.game()['sessions'] if x['id']==id)
    def worked(self,id,limit=30):
        end=time.time()+limit
        while time.time()<end:
            c=self.session(id)
            if not c.get('working'):return c
            time.sleep(.05)
        self.fail('Still working')
    def farm(self,**files):return self.read(self.folder(Rules_DOT_md='Eight moves.',**files))
    def test_three_ways_out(self):
        self.farm();self.ok('brief',p=self.p,name='Little Farm',brief='Kids play this.');c=self.work(problem='Watering everything is always right')
        self.assertNotIn('failed',c);self.assertEqual(c['title'],'What makes watering a choice?');r=c['result'];self.assertEqual([d['name'] for d in r['directions']],['The well runs dry','Promises','Tired soil'])
        self.assertEqual(r['directions'][0]['places'],[[0,1],[1,2]]);self.assertEqual([m['state'] for m in r['directions'][0]['goes_wrong']],['good','weak','broken']);self.assertEqual(r['thrown_out'][0]['name'],'Read the sky')
        self.assertIn('You have 8 moves',r['problem']['text']);self.assertEqual((r['corrected'],r['checked']),(1,True)) # The sample answer says 12
        a,b=self.calls('claude'),self.calls('codex');self.assertEqual((len(a),len(b)),(5,3)) # One of Claude's is the reading
        look=a[1];self.assertEqual(look['args'][look['args'].index('--tools')+1],'Read,Glob');self.assertEqual(Path(look['cwd']).name,'My Game')
        for x in a[2:]:self.assertEqual(x['args'][x['args'].index('--tools')+1],'');self.assertNotEqual(Path(x['cwd']).name,'My Game')
        for x in b:self.assertIn('shell_tool',x['args'])
        for x in a[1:]+b:self.assertIn('Kids play this.',x['prompt'])
        # Nobody sees the other's ideas before both are done
        self.assertNotIn('Promises',a[2]['prompt']);self.assertNotIn('The well runs dry',b[0]['prompt']);self.assertIn('Promises',a[3]['prompt']);self.assertIn('The well runs dry',b[1]['prompt'])
        for op in ('say','more','sum','game','again'):self.no('not a chat',op,p=self.p,s=c['id'],text='x')
        d=self.work(text='Too harsh for kids.',after=c['id']);x=self.calls('codex')[3]['prompt']
        for t in ('Watering everything is always right.','Too harsh for kids.','Tired soil'):self.assertIn(t,x)
        self.assertEqual(d['before']['q'],'Watering everything is always right.');e=self.work(text='Still no.',after=d['id']);self.assertEqual(e['before']['q'],d['before']['q']);self.assertIn('Too harsh for kids.',json.dumps(e['before']))
    def test_what_goes_wrong_with_an_idea(self):
        self.farm();c=self.work('idea','A well that can run dry');self.assertEqual(c['title'],'A well that runs dry');self.assertNotIn('result',c)
        self.assertEqual([c['parts']['predict'+str(i)]['call'] for i in (0,1)],['change','build']);self.assertEqual(len(c['parts']['predict1']['problems']),3);self.assertIn('A well that can run dry',self.calls('codex')[0]['prompt'])
        self.no('Wait for their result','work',p=self.p,kind='fix',text='x',after=c['id'])
    def test_only_missing_steps_run_again(self):
        self.farm();self.plan(codex=['ok','broken']);c=self.work();self.assertIn('Codex',c['failed']);self.assertIn('pieces',c['failed']);self.assertEqual(sorted(c['parts']),['ideas0','ideas1','look','test0'])
        n=len(self.calls('claude'));self.ok('again',p=self.p,s=c['id']);c=self.worked(c['id']);self.assertIn('result',c);self.assertNotIn('failed',c);self.assertEqual(len(self.calls('claude')),n+1)
        # A failed fact check does not hide the result
        self.plan(codex=['ok','ok','fail']);c=self.work();self.assertFalse(c['result']['checked']);self.assertIn('12 moves',c['result']['problem']['text'])
        self.plan(claude=['fail']);c=self.work();self.assertIn('Not signed in',c['failed']);self.assertEqual(c['parts'],{})
    def test_stop_and_close_while_working(self):
        self.farm();self.plan(claude=['ok','slow12'],codex=['slow12']);id=self.ok('work',p=self.p,kind='fix',text='x')
        while len(self.session(id)['now'])<2 or len(studio.running)<2:time.sleep(.05)
        self.no('still working on','work',p=self.p,kind='idea',text='y');t=time.time();self.ok('stop',p=self.p,s=id);c=self.session(id);self.assertNotIn('working',c);self.assertEqual(c['now'],[])
        while studio.running:time.sleep(.05)
        self.assertLess(time.time()-t,8);self.assertNotIn('failed',self.session(id));self.ok('again',p=self.p,s=id);self.assertIn('result',self.worked(id))
        self.plan(claude=['slow12']);id=self.ok('work',p=self.p,kind='idea',text='x')
        while not studio.running:time.sleep(.05)
        studio.save();studio.load();c=self.session(id);self.assertIn('Interrupted',c['failed']);self.assertNotIn('working',c)
        for x in list(studio.running):studio.stop(studio.running[x])
        while studio.running:time.sleep(.05)
        self.plan(claude=['slow12']);id=self.ok('work',p=self.p,kind='idea',text='x')
        while not studio.running:time.sleep(.05)
        self.ok('delete',p=self.p,s=id)
        while studio.running:time.sleep(.05)
        self.assertNotIn(id,[x['id'] for x in self.game()['sessions']])
    def test_design_questions_need_a_read_game(self):
        self.older();self.no('read your game first','work',p='old',kind='fix',text='x');self.idea();self.no('read your game first','work',p=self.p,kind='fix',text='x')
        # Notes from before the app looked for problems still work, and picked files are never searched
        root=self.folder(Rules_DOT_md='Six coins.');link=self.ok('preview',folder=str(root),files=['Rules.md']);link.pop('docs');self.read(link=link)
        g=next(x for x in studio.data if x['id']==self.p);g['know']=dict(what='w',works='w',weak='w',questions=[],details='Old notes.',files=[],at=0);c=self.work();self.assertIn('result',c);self.assertNotIn('look',c['parts'])
        x=self.calls('codex')[-3]['prompt'];self.assertIn('Old notes.',x);self.assertIn('Six coins.',x)
        self.farm();shutil.rmtree(self.game()['folder']);self.no('can’t be found','work',p=self.p,kind='fix',text='x')

    # Mini-games
    def test_broken_rules_are_refused(self):
        good=fake_ai.GAME;trials.make(good)
        for change in (dict(stats=['A']),dict(stats=['A','A']),dict(stats=['A','B','C']),dict(initial=[1,4]),dict(target=0),dict(moves=good['moves'][:2]),dict(events=good['events'][:5]),dict(initial=[0,True]),dict(initial=[0,-1]),dict(initial=[0,4,5]),dict(title='x'*91)):
            with self.subTest(str(change)[:50]),self.assertRaises(ValueError):trials.make({**good,**change})
    @unittest.skipUnless(NODE,'needs Node.js')
    def test_browser_and_checker_play_by_the_same_rules(self):
        rnd=random.Random(7);games=[]
        while len(games)<25:
            n=rnd.choice((2,3,4));v=lambda a,b:[rnd.randint(a,b) for _ in range(n)]
            g=dict(title='G',rule='R',stats=list('ABCD')[:n],initial=[0]+v(1,5)[1:],target=rnd.randint(3,9),moves=[dict(label=str(i),delta=v(-2,3)) for i in range(rnd.choice((3,4)))],
                events=[dict(label='E',delta=v(-2,1),**(dict(guard=[rnd.randrange(n),rnd.randint(1,4)]) if rnd.random()<.5 else {})) for _ in range(6)])
            try:games.append(trials.make(g))
            except ValueError:pass
        html=(fake_ai.APP/'index.html').read_text(encoding='utf8');a=html.index('function reduceTurn');code=html[a:html.index('function gameAt')]
        js=code+'''const count=(g,p)=>{const r=reduceTurn(g,p);if(r.end)return r.end==='Won'?[1,0]:[0,1];let w=0,l=0;r.legal.forEach((ok,i)=>{if(ok){const x=count(g,[...p,i]);w+=x[0];l+=x[1]}});return [w,l]}
console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(g=>count(g,[]))))'''
        out=subprocess.run([NODE,'-e',js],input=json.dumps(games),text=True,capture_output=True);self.assertEqual(json.loads(out.stdout),[g['paths'] for g in games],out.stderr)

if __name__=='__main__':
    try:unittest.main(verbosity=1)
    finally:shutil.rmtree(BOX,ignore_errors=True)
