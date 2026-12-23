"""Stand-ins for Claude and Codex with ready-made answers. No real AI is called.

Run this file to click through the whole app for free:  python tests/fake_ai.py
Your saved games are not touched. Everything you do there is thrown away.
"""
import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

APP=Path(__file__).resolve().parent.parent
GAME={'title': 'Coins are heavy', 'rule': 'Every coin makes you heavier, so you jump lower. Drop some before you fall.', 'stats': ['Coins', 'Jump'],
    'initial': [0, 4],
    'target': 9, 'moves': [{'label': 'Grab every coin', 'delta': [3, -2]}, {'label': 'Take the easy ones', 'delta': [1, 0]}, {'label': 'Drop a coin', 'delta': [-1, 4]}],
    'events': [{'label': 'Easy start', 'delta': [0, 0]}, {'label': 'Small gap', 'delta': [0, -1]}, {'label': 'Secret room', 'delta': [2, 0]}, {'label': 'Big gap', 'delta': [-3, 0],
    'guard': [1, 4]}, {'label': 'Sticky mud', 'delta': [0, -1]}, {'label': 'Last jump', 'delta': [-4, 0],
    'guard': [1, 2]}]}
SAY=['The start is good. But the middle gets dull, because nothing can go wrong there. Give people something to lose.',
 'Losing something makes it tense, true. But only if they saw it coming. Show the danger first, then let them choose.',
 'Seeing it first is fair. Then make the choice cost something small every time, so nobody can just wait.',
 'A small price works. Let the price grow a little each time. Now waiting is a real decision, and I would try this one.']

KNOW=dict(name='Little Farm',what='You plant, water and sell. Each day you have 8 moves.',works='Choosing where to plant, because space is tight.',promise='A calm farm where every small choice matters. Never a race.',
    details='Each day has 8 moves. Planting costs 2 coins. A plant sells for 4 coins after two days of water.\n\nWatering costs one move. Nothing can go wrong yet (guess).',
    problems=[dict(title='Watering everything is always right',proof='You have 8 moves and at most 6 plants. No plant is ever worth skipping.',when=['middle','late']),
        dict(title='Nothing on your farm can go wrong',proof='A dry plant just waits. It never dies, so forgetting it costs you nothing.',when=['start','middle','late']),
        dict(title='Coins stop mattering after day 5',proof='You earn 12 coins a day, and the last thing to buy costs 20.',when=['late'])],
    decided=['No timer, because it made testers hurry.'],usable=['Plants already remember how often they were watered.'],unknown='Whether seasons are planned.')

when=lambda *x:[dict(when=w,what=t,state=s) for (w,s),t in zip((('Day 3','good'),('Day 10','weak'),('Day 30','broken')),x)]
way=lambda name,idea,moment:dict(name=name,idea=idea,moment=moment,aim='A farm that feeds the village.',add='One new rule.',cut='Free water.',only_here='Only a farm waits for rain.')
WAYS=dict(claude=[way('The well runs dry','The well holds ten buckets and gets two back each night. You decide which plants live.','Four buckets, six dry plants. The pumpkins pay most, but the beans are for your neighbour.'),
        way('Read the sky','Clouds show tomorrow’s weather, but only probably. Rain saves your moves, and drought eats them.','Dark clouds tonight. Water all six now, or trust the rain and plant a new field?')],
    codex=[way('Promises','Neighbours ask for one crop by one day. Keep your word and they lend you a hand.','Mia needs beans on day 9. If you sell them today, you can finally afford the second field.'),
        way('Tired soil','Every field wears out unless you let it rest. A resting field earns nothing.','Your best field has one harvest left in it. Take it, or let the soil rest before winter?')])
WRONG=dict(claude=['You save buckets for the pumpkins, and it hurts.','You always save the same two plants.','You own three wells. Water is free again.'],codex=['You keep every promise and feel at home.','You only take the easy ones.','Everybody helps you, so nothing is hard.'])
RESULT=dict(title='What makes watering a choice?',problem=dict(headline='Water costs you nothing',text='You have 12 moves and six plants. You water everything, every day, and never think about it.'),
    thrown_out=[dict(name='Read the sky',why='Once you trust the clouds, you water everything again.')],
    directions=[dict({k:w[k] for k in ('name','idea','moment','cut')},tested=True,effort=e,goes_wrong=when(*x),fix=fix) for w,e,x,fix in (
        (WAYS['claude'][0],'small',WRONG['claude'],'A second well takes water from your neighbour’s.'),(WAYS['codex'][0],'medium',WRONG['codex'],'Two neighbours want the same beans. You can only say yes to one.'),
        (WAYS['codex'][1],'medium',['You plan two harvests ahead.','You rotate three fields without thinking.','It runs like a clock, and you stop looking.'],'Each crop tires the soil in its own way, so the order matters.'))],
    advice='Build the dry well first. It is one number, and from day 3 on you have to let something go.',disagree='Codex likes Promises more, because people remember neighbours, not buckets.',
    also=['A plant you skipped grows wild and gives seeds.','At night, a fox takes what you left outside.','The oldest plant tells you what your farm used to be.'],
    test='Give the well ten buckets and play day 3 to 6. If you still water everything, the idea is wrong.')
FORESEE=dict(claude=dict(call='change',verdict='Good idea, but only if the well stays small.',name='A well that runs dry',good='Every bucket becomes a choice.',goes_wrong=when(*WRONG['claude']),test='Give the well ten buckets and play four days. If you never skip a plant, it failed.',
        problems=[dict(title='By day 10 you always skip the same plants',happens='Beans sell for 4 coins and pumpkins for 9. You water the pumpkins and let the beans dry, every time.',fix='A neighbour asks for beans, so the cheap plant is sometimes the important one.'),
            dict(title='New players lose everything on day 2',happens='They water all six plants, and the well is empty for two days.',fix='Show tomorrow’s buckets next to the well.'),dict(title='Rain makes the well pointless',happens='Two rainy days in a row fill it up again.',fix='Rain helps the plants, never the well.')]),
    codex=dict(call='build',verdict='It turns your most boring move into the best one.',name='The dry well',good='You finally have to let something go.',goes_wrong=when('You count buckets and feel clever.','You wait for the well before you do anything.','You skip days until it is full.'),test='Play one week with ten buckets. If you skip a day just to wait, change it.',
        problems=[dict(title='Waiting becomes the best move',happens='Two buckets come back every night. You end the day early, three times in a row.',fix='Plants keep getting thirsty while you wait.'),dict(title='The second field is useless',happens='It costs 20 coins, but there is no water left for it.',fix='The second field has its own small spring.'),
            dict(title='You blame the game',happens='A plant dies overnight and you did not see it coming.',fix='Leaves droop one full day before.')]))

def think(who,prompt,first):
    """Answers for a design question. The first word of the wanted format says which step it is."""
    if first=='promise':return dict(promise=KNOW['promise'],now='You have 8 moves a day and at most 6 plants.',decided=KNOW['decided'],usable=KNOW['usable'],unknown='')
    if first=='complaint':return dict(complaint='You never want to water everything without thinking again.',signs=['You water in the same order every day.'],quick=[w['name']+': '+w['idea'][:60] for w in WAYS[who]]+RESULT['also'],directions=WAYS[who])
    if first=='tests':
        other=[w for k in WAYS if k!=who for w in WAYS[k]];mine=[w['name'] for w in WAYS[who]]
        return dict(tests=[dict(name=w['name'],old_thing='No.',goes_wrong=when(*WRONG['codex' if who=='claude' else 'claude']),worst='After a month one answer is always best.',repair='Let two good things need the same bucket.',keep='You remember what you gave up.') for w in other],ranking=['The well runs dry','Promises','Tired soil','Read the sky'] if who=='claude' else ['Promises','The well runs dry','Tired soil','Read the sky'],why='It hurts in a good way.')
    if first=='title':return RESULT
    if first=='wrong':return dict(wrong=[dict(text='You have 12 moves',right='You have 8 moves'),dict(text='not in there at all',right='x')])
    return FORESEE[who]

def look_around(kind,prompt,tools):
    """Read a game folder the way Claude Code reports it, line by line."""
    def say(**x):print(json.dumps(x),flush=True)
    files=sorted(f for f in Path.cwd().rglob('*') if f.is_file())[:12] if tools else []
    say(type='system',subtype='init')
    for i,f in enumerate(files):
        say(type='assistant',message=dict(content=[dict(type='tool_use',id=str(i),name='Read',input=dict(file_path=str(f)))]))
        time.sleep(float(os.environ.get('FAKE_AI_DELAY','0')))
        say(type='user',message=dict(content=[dict(type='tool_result',tool_use_id=str(i),is_error=bool(re.search(r'^\.env|secret',f.name,re.I)),content='...')]))
    step=re.findall(r'Return ONLY one JSON object:\n\{"(\w+)"',prompt)
    if step:out=json.dumps(think('claude',prompt,step[-1]))
    elif kind=='nogame':out=json.dumps(dict(none='It holds holiday photos.'))
    else:out=json.dumps(KNOW)
    say(type='result',subtype='success',is_error=False,result=out[:len(out)//2] if kind=='broken' else 'Here you go:\n'+out)

def answer(who,prompt,kind):
    step=re.findall(r'Return ONLY one JSON object:\n\{"(\w+)"',prompt)
    if step and step[-1] in ('complaint','tests','wrong','call'):out=think(who,prompt,step[-1])
    elif 'six-turn engine' in prompt:out=dict(GAME,target=99) if kind=='unfair' else GAME
    elif '"settled"' in prompt:out=dict(settled='The good start stays, and waiting costs a little more each time.',open='How fast the price should grow.',next='Try it once with a friend and ten coins.')
    else:
        chat=prompt[prompt.rindex('CHAT SO FAR\n')+12:prompt.rindex('\nEND OF CHAT')]
        said=re.findall(r'^(Person|Claude|Codex): (.*)$',chat,re.M);other=[x[1] for x in said if x[0].lower()!=who][-1].split()
        out=dict(keep=' '.join(other[:4]),attack=' '.join(other[-5:]) if len(other)>9 else '',say=SAY[sum(x[0]!='Person' for x in said)%4])
        if kind=='missing':out.pop('say')
        if kind=='emoji':out['say']='Cut off \ud83d'
        if kind=='plain':return 'Just a sentence without the format.'
    text=json.dumps(out)
    if kind=='chatty':return 'Sure! Here is my answer {as asked}:\n```json\n'+text+'\n```\nHope that helps.'
    if kind=='broken':return text[:len(text)//2]
    return text

def main(who):
    """Behave like the real command. Each AI takes its next behaviour from plan-<name>.json."""
    box=Path(os.environ['FAKE_AI_DIR']);prompt=sys.stdin.buffer.read().decode('utf8').replace('\r\n','\n')
    plan=box/('plan-'+who+'.json');todo=json.loads(plan.read_text()) if plan.exists() else []
    kind=todo.pop(0) if todo else 'ok';plan.write_text(json.dumps(todo))
    with (box/('calls-'+who+'.jsonl')).open('a',encoding='utf8') as f:
        f.write(json.dumps(dict(args=sys.argv[2:],cwd=os.getcwd(),prompt=prompt))+'\n')
    time.sleep(float(os.environ.get('FAKE_AI_DELAY','0')))
    if kind=='fail':sys.exit('Not signed in')
    if kind.startswith('slow'):time.sleep(float(kind[4:]))
    if kind=='old':sys.exit("error: unknown option '--restricted'")
    if 'stream-json' in sys.argv:return look_around(kind,prompt,sys.argv[sys.argv.index('--tools')+1])
    sys.stdout.buffer.write(answer(who,prompt,kind).encode('utf8'))

def install(box):
    """Create fake commands and return an environment where only they can be found."""
    box=Path(box);bin=box/'bin';bin.mkdir()
    for who in ('claude','codex'):
        if os.name=='nt':(bin/(who+'.cmd')).write_text('@"'+sys.executable+'" -B "'+__file__+'" '+who+' %*\r\n',encoding='utf8')
        else:
            f=bin/who;f.write_text('#!/bin/sh\nexec "'+sys.executable+'" -B "'+__file__+'" '+who+' "$@"\n');f.chmod(0o755)
    home=box/'home';home.mkdir()
    return dict(PATH=str(bin),LOCALAPPDATA=str(box),FAKE_AI_DIR=str(box),HOME=str(home),USERPROFILE=str(home),PYTHONDONTWRITEBYTECODE='1')

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1] in ('claude','codex'):main(sys.argv[1])
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info>=(3,10) else tempfile.TemporaryDirectory() as box:
            env={**os.environ,**install(box)};env.setdefault('FAKE_AI_DELAY','2')
            print('Sample answers only. Nothing is sent to Claude or Codex.',flush=True)
            try:subprocess.run([sys.executable,str(APP/'studio.py'),*sys.argv[1:]],env=env)
            except KeyboardInterrupt:pass
