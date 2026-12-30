import os; exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'world.py')).read())
def reset():
    Z.clear();Win('','librewolf',2,['YouTube','Home']);Win('','librewolf',0,['AI - Claude',LIVE]);Win('Discord','discord',2);a.hands.touched=[];a.hands.pc and setattr(a.hands.pc,'shut',[])
say('open notepad');reset()
def where(t):return next((s for x,_,s in state() if x.startswith(t)),None)
r=say('move the left window to main');ok('left window to main',where('Discord')=='main',(r,state()))
r=say('undo');ok('undo it',where('Discord')=='left',(r,state()))
r=say('move discord to main');ok('discord to main',where('Discord')=='main' and not PROMPTS,(r,state()))
r=say('close discord but keep open in tray. remember that in memories for everytime i say close discord');ok('close to tray and remember',where('Discord') is None and 'close discord' in M.shortcuts(),(r,state(),M.shortcuts()))
r=say('open discord');r=say('close discord');ok('close discord by its own words',where('Discord') is None and not PROMPTS,(r,state(),LOG))
r=say('open minecraft','Minecraft');ok('minecraft',where('Minecraft') is not None,(r,state()))
a.picks.set('minecraft',None)
r=say('open lce','i meant minecraft lce','Minecraft');ok('lce',where('Minecraft') is not None and a.picks.all.get('open lce')=='Minecraft' and not PROMPTS,(r,state(),a.picks.all))
r=say('open lce');ok('lce again without asking',not asked and [k for k,_ in r]==['note'],r)
a.picks.set('open lce',None);say('open lce','never mind');r=say('its just minecraft in the start menu');ok('its just minecraft',a.picks.all.get('open lce')=='Minecraft',(r,a.picks.all))
r=say('move that to the right');ok('that is minecraft',where('Minecraft')=='right' and where('AI')!='right' ,(r,state()))
r=say('close it');ok('close it is minecraft, not the live stream',where('Minecraft') is None and LIVE in str([x.tabs for x in Z]),(r,[x.tabs for x in Z]))
r=say('close it','Nothing');ok('nothing to close: asks',r[0][0]=='question' and LIVE in str([x.tabs for x in Z]),r)
# the live stream tab
b=next(x for x in Z if x.tabs and LIVE in x.tabs);front(b.h);b.at=b.tabs.index(LIVE)
say('open github');b.at=b.tabs.index(LIVE);front(b.h)
r=say('now move just this tab to the left');s=[(x.tabs,q[2]) for x,q in zip(Z,state())];ok('only the tab moves',([LIVE],'left') in s and any('AI - Claude' in (t or []) and p=='main' for t,p in s),(r,s))
r=say('move it to the right');ok('it is the tab window',([LIVE],'right') in [(x.tabs,q[2]) for x,q in zip(Z,state())],(r,state()))
r=say('close it');ok('close the live window',LIVE not in str([x.tabs for x in Z]),(r,state()))
r=say('reopen the live stream');ok('reopen',LIVE in str([x.tabs for x in Z]) and not PROMPTS,(r,state(),LOG))
DRAG[0]=False;b=next(x for x in Z if LIVE in (x.tabs or []));front(b.h)
r=say('drag the boneworks tab to the left by holding click on the tab and dragging it to the left');s=[(x.tabs,q[2]) for x,q in zip(Z,state())];ok('without dragging: new window',([LIVE],'left') in s and str(s).count('Boneworks')==1,(r,s,LOG[-4:]));DRAG[0]=True
r=say('stop and just click hold and drag the window to main');ok('drag the window to main',not PROMPTS,(r,state()))
# goal check
Z.clear();Win('','librewolf',0,['AI - Claude']);a.hands.touched=[]
VERDICT[:]=['{"parts":[{"asked":"open youtube","proof":"YouTube is open","ok":true},{"asked":"open the live stream","proof":"only the home page","ok":false}]}']
r=say('open youtube and open the boneworks live stream there',ai=['# x\nopen youtube.com\ndone The stream is open.','# x\nopen youtube.com/watch?v=live','# x\ndone The Boneworks stream is open.'])
ok('home page is not the stream',LIVE in str(state()) and len(CHECKS)==2,(r,state(),LOG));print('     check asked:',str(CHECKS[0])[:500].replace('\n',' / ') if CHECKS else '')
VERDICT[:]=['{"parts":[{"asked":"open the stream","proof":"not there","ok":false}]}']*3
r=say('open the moon stream and play it',ai=['# x\nopen youtube.com\ndone It plays.','# x\nkey f5\ndone It plays.','# x\nkey f5\ndone It plays.','# x\ndone It plays.','# x\ndone It plays.']);ok('honest in the end',"not sure" in str(r),(r,LOG[-5:]))
VERDICT.clear()
# loops
r=say('put the thing over there somehow',ai=['# go\nmove main']*8);ok('already so: stops',len(PROMPTS)<=4,(len(PROMPTS),r))
r=say('fiddle with the window',ai=['# go\nminimize','# go\nmaximize']*12);ok(f'back and forth: stops after {len(PROMPTS)}',len(PROMPTS)<=14 and 'stuck' in str(r),r)
r=say('find the secret thing',ai=['# go\nlook']*20);ok(f'only looking: stops after {len(PROMPTS)}',len(PROMPTS)<=8 and 'stuck' in str(r),r)
r=say('remember my music is on the desktop');ok('remember',a.learned.told()!=[],r)
r=say('make a note that i like dark mode',ai=['# x\nremember The user likes dark mode\ndone Okay.'],) if 0 else r
# single simple things need no check
r=say('please get me the hacker site',ai=['# x\nopen hacker.com\ndone It is open.']);ok('simple: no check',not CHECKS and len(PROMPTS)<=1,(len(CHECKS),r))
print('BAD',bad);import os;os._exit(0)
