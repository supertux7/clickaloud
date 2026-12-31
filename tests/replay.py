import os; exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'world.py')).read())
def reset():
    Z.clear();Win('','librewolf',2,['YouTube','Home']);Win('','librewolf',0,['AI - Claude',LIVE]);Win('Discord','discord',2);a.hands.touched=[];a.hands.pc and setattr(a.hands.pc,'shut',[])
say('open notepad');reset()
import instant
real_simple=instant.simple
instant.simple=lambda s:bool(s)      # as if every request was a shortcut of the user: tests the quick steps themselves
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
# ---- closing: never more than was asked for, whatever the AI tries ----
def tabs():return [t for x in Z for t in (x.tabs or [])]
FOUR=['AI - Claude','YouTube',LIVE,'GitHub']
def fresh(*t):
    Z.clear();Win('Steam','steam',1);Win('','librewolf',0,list(t));a.hands.touched=[];a.hands.pc.shut=[]
fresh(*FOUR,'New Tab');r=say('close the blank tab');ok('blank tab: only that one',tabs()==FOUR and not PROMPTS,(r,tabs(),LOG))
fresh(*FOUR);r=say('close the blank tab','None of them');ok('no blank tab: asks and closes nothing',tabs()==FOUR and r[0][0]=='question' and not PROMPTS,(r,tabs()))
fresh(*FOUR);r=say('close the blank tab','GitHub');ok('no blank tab: closes the picked one',tabs()==FOUR[:3],(r,tabs()))
fresh(*FOUR);r=say('close the banana tab','None of them');ok('unknown tab',tabs()==FOUR,(r,tabs()))
fresh('YouTube','cats - YouTube','GitHub');r=say('close the youtube tab','cats - YouTube');ok('two youtube tabs: asks',tabs()==['YouTube','GitHub'],(r,tabs()))
mad=['# close the blank tab\nclick 50\nclick 51\nclick 52','# x\nkey ctrl+w\nkey ctrl+w','# x\nclose_tab\nclose_tab','# x\nclose_tab GitHub\nclose_tab YouTube','# x\nkey ctrl+shift+w','# x\nclose 2','# x\nkey alt+f4','# x\nclose','# x\ndone Closed.']
for t,left in (('could you get the blank tab there out of my way and close that blank tab',4),('please have a look at my tabs',4),('tidy the browser a bit',4),('hm, close the github tab for me if you can find it there',3)):
    fresh(*FOUR);r=say(t,ai=mad*2);ok(f'an AI gone mad with {t[:34]!r}: {len(tabs())} tabs left',len(tabs())>=left and len(Z)==2,(r,tabs(),state(),LOG[-12:]))
fresh(*FOUR,'New Tab');r=say('would you please close that one blank tab over there',ai=mad*2);ok('mad AI, one blank tab',sorted(tabs()) in (sorted(FOUR),sorted(FOUR+['New Tab'])),(r,tabs()))
fresh(*FOUR);r=say('close all tabs but keep github',ai=['# x\nclose_tab AI - Claude\nclose_tab Boneworks','# x\nclose_tab GitHub','# x\ndone Closed.']);ok('all but one',"GitHub" in tabs(),(r,tabs(),LOG))
fresh(*FOUR);r=say('open a new tab in librewolf');ok('new tab at once',KEYS==['ctrl+t'] and not PROMPTS,(r,KEYS))
fresh(*FOUR);r=say('close youtube','YouTube');ok('close youtube is a tab',LIVE in tabs() and 'YouTube' not in tabs(),(r,tabs()))
fresh(*FOUR);r=say('close spotify','None of them');ok('close something that is not open',tabs()==FOUR and len(Z)==2 and not PROMPTS,(r,tabs()))
fresh(*FOUR);r=say('close the tab');ok('close the tab: one',len(tabs())==3,(r,tabs()))
fresh(*FOUR);r=say('close 2 tabs please',ai=['# x\nclose_tab AI - Claude\nclose_tab GitHub\nclose_tab YouTube','# x\nclose_tab Boneworks','# x\ndone Closed two.']);ok('two are two',len(tabs())==2,(r,tabs()))
fresh(*FOUR);r=say('open github and look something up there',ai=['# x\nopen hacker.com','# x\nclose_tab Hacker\nclose_tab GitHub','# x\ndone Done.']);ok('its own tab may go, others not',tabs()==FOUR,(r,tabs(),LOG))
# ---- the log of December 30 ----
def desk():
    fresh(*FOUR);x=Win('This PC','explorer',0);x.r=(300,300,900,700);return x
x=desk();r=say('close the window on main','This PC');ok('close the window on main: asks which',r[0][0]=='question' and W(x.h) is None and tabs()==FOUR and not PROMPTS,(r,state()))
Z.clear();Win('Steam','steam',1);x=Win('This PC','explorer',0);r=say('close the window on main');ok('only one there: closes it',W(x.h) is None and len(Z)==1 and not PROMPTS and r[0][0]=='note',(r,state()))
Z.clear();Win('','librewolf',0,list(FOUR));x=Win('This PC','explorer',0);x.r=(0,0,2560,1440);r=say('close the window on main');ok('the one that covers the others',W(x.h) is None and tabs()==FOUR and not PROMPTS,(r,state()))
x=desk();r=say('close the file explorer window on my main screen');ok('file explorer on main',W(x.h) is None and tabs()==FOUR and not PROMPTS,(r,state()))
x=desk();r=say('close file explorer');ok('close file explorer',W(x.h) is None and not PROMPTS,(r,state()))
x=desk();r=say('close notepad on my main screen');ok('not there',W(x.h) is not None and 'closed nothing' in str(r),(r,state()))
x=desk();r=say('the file explorer window on my main screen',ai=['# x\ndone It is there.']);ok('but only right after that',W(x.h) is not None,(r,state()))
fresh(*FOUR);front(next(q.h for q in Z if q.app=='steam'));r=say('click on librewolf');ok('click on librewolf',Z[0].app=='librewolf' and not PROMPTS,(r,state()))
fresh('YouTube');r=say('open another claude tab');ok('another claude tab',len(tabs())==2 and not PROMPTS,(r,tabs()))
fresh(*FOUR);x=Win('Ethernet Properties','dllhost',0);GUARD.add(x.h)
r=say('press the ok button there please and tell me',ai=['# press OK\nkey f7']*5);ok('administrator window: says so at once',len(PROMPTS)==1 and 'administrator' in str(r),(r,len(PROMPTS)));GUARD.clear()

instant.simple=real_simple
# ---- from here on like the user has it: only tiny things are quick ----
for t in ('close control panel','close notepad','move discord to main','close it','open youtube and close discord','play the first video','go to youtube','maximize notepad','type hello there','close the tab','close all youtube tabs','open two tabs'):
    steps=instant.read(t);ok('for the AI: '+t,not instant.simple(steps),steps)
for t in ('open notepad','open youtube','volume 40','pause the video','scroll down','new tab','mute','next song','take a screenshot'):
    ok('quick: '+t,instant.simple(instant.read(t)),instant.read(t))
fresh(*FOUR);r=say('close the tab',ai=['# x\ndone No.']);ok('close the tab: the AI too',len(PROMPTS)==1 and tabs()==FOUR,(r,KEYS))
a.cfg['instant']=False;r=say('scroll down',ai=['# x\nscroll_down\ndone Down.']);ok('switched off: scroll too',len(PROMPTS)>=1,(r,LOG))
r=say('open notepad',ai=['# x\nopen Notepad\ndone There it is.']);ok('switched off: the AI does it',len(PROMPTS)==1 and where('Notepad') is not None,(r,PROMPTS));a.cfg['instant']=True
def fresh2(app='notepad',title='*Hello from Notepad! - Notepad'):
    fresh(*FOUR);return Win(title,app,0)
x=fresh2();a.hands.touched=[dict(hwnd=x.h,title=x.t,app='notepad',tab='',at=time.time())];a.hands.closed_it=False
r=say('close it in discard.',ai=['# close notepad\nclose\ndone Closed.']);ok('close it in discard',W(x.h) is None and r[-1][0]=='ai' and not any(k=='confirm' for k,_ in out),(r,LOG[-4:]))
import instant as I
ok('closed notepad is close notepad',I.heard_wrong('closed notepad.')=='close notepad.' and I.heard_wrong('opened notepad and typed something.')=='open notepad and type something.' and I.heard_wrong('closed captions on')=='closed captions on' and I.heard_wrong('is it closed')=='is it closed')
x=fresh2();out.clear();AI[:]=['# close notepad\nclose\ndone Closed.'];LOG.clear();PROMPTS.clear();a.heard('browser closed notepad.',False);time.sleep(.6)
ok('spoken: closed notepad',W(x.h) is None,(out,LOG))
x=fresh2('explorer','Network Connections');r=say('close control panel','yes',ai=['# close it\nclose\ndone Gone.']);ok('close control panel: one question, then closed',W(x.h) is None and 'Should I close "Network Connections"' in str(out),(out,LOG))
x=fresh2('explorer','Network Connections');r=say('close control panel','no',ai=['# close it\nclose','# x\nclose 2\nclose_tab GitHub','# x\ndone Okay, it stays.']);ok('a no is a no',W(x.h) is not None and tabs()==FOUR and str(out).count('Should I')==1,(out,LOG))
x=fresh2();r=say('close notepad',ai=['# x\nclose_tab GitHub','# x\nclose 1\nclose','# x\ndone Done.']);ok('names the right one instead of asking',tabs()==FOUR and 'Should I' not in str(out),(out,LOG))
x=fresh2();r=say('close ccontrol panel and open steam',ai=['# x\ndone Control Panel is not open. Steam is.']);ok('typo goes to the AI',len(PROMPTS)==1,(r,LOG))
fresh(*FOUR,'New Tab');r=say('close the blank tab',ai=['# x\nclose_tab blank\ndone Gone.']);ok('blank tab by the AI',tabs()==FOUR and 'close_tab blank' in str(PROMPTS[0]),(r,tabs(),LOG))
fresh(*FOUR);r=say('close the blank tab','no',ai=['# x\nclose_tab','# x\nclose_tab GitHub\nclose_tab YouTube','# x\ndone There is no blank tab.']);ok('no blank tab, no harm',tabs()==FOUR,(out,tabs(),LOG))
fresh(*FOUR);r=say('move this tab to the left',ai=['# x\nmove_tab left\ndone Moved.']);ok('gets the hint',"move_tab left" in str(PROMPTS[0]),PROMPTS[0][-300:])
fresh(*FOUR);x=Win('This PC','explorer',0);r=say('close the window on main',ai=['# x\nclose\ndone Closed.']);ok('window on main by the AI',len(Z)==2 and tabs()==FOUR,(out,state(),LOG))
for t in ('thanks','you did it','hello','who are you','nice job man','ok thanks!','tell me a joke'):
    fresh(*FOUR);r=say(t,ai=['# x\nclose_tab GitHub','done Anytime.']);ok('chat: '+t,tabs()==FOUR and KEYS==[],(r,LOG))
import manner
for t in ('close it','thanks now close it','good, open youtube','no','hi open steam','what is my ip'): ok('no chat: '+t,not manner.only_chat(t))
# ---- the log of beta 11 ----
import questions as QQ
for t_,n in (('when i say open minecraft always ask','minecraft'),("ask which minecraft everytime i say open minecraft'",'minecraft'),('ask which minecraft everytime i say open','minecraft'),('always ask which minecraft','minecraft'),
    ('When the user says "open Minecraft", always ask which version: legacy (Xbox One Edition) or Java','minecraft'),('every time i open minecraft ask me which one','minecraft'),('ask me which minecraft every time','minecraft'),('ask me when i say open my music','music'),
    ('ask before you delete something',''),("don't ask when i say open minecraft",''),('ask chatgpt what a cat is',''),('open minecraft',''),('always ask first',''),('ask me every time','')):
    ok('always ask: '+t_[:50],QQ.always_ask(t_)==n,repr(QQ.always_ask(t_)))
a.picks.set('minecraft','Minecraft',['Minecraft','Prism Launcher','CurseForge']);fresh(*FOUR)
r=say('when i say open minecraft always ask');ok('says what it does',not PROMPTS and 'every time' in str(r),r)
for n in range(2):
    fresh(*FOUR);r=say('open minecraft','Prism Launcher');ok('asks again and again',r[0][0]=='question' and where('Prism') is not None and a.picks.all['minecraft']==QQ.EVERY,(r,a.picks.all))
fresh(*FOUR);r=say('no open "Minecraft" from the start menu');ok('exactly that one, still asks next time',where('Minecraft') is not None and a.picks.all['minecraft']==QQ.EVERY,(r,a.picks.all))
r=say('"Minecraft" from the start menu is legacy minecraft');ok('a name for it',a.picks.all.get('open legacy minecraft')=='Minecraft' and not PROMPTS,(r,a.picks.all))
fresh(*FOUR);say('open minecraft','Prism Launcher');r=say('no. legacy minecraft');ok('no. legacy minecraft',where('Minecraft') is not None and not PROMPTS,(r,state(),LOG))
fresh(*FOUR);r=say('open legacy minecraft');ok('open legacy minecraft',where('Minecraft') is not None and not PROMPTS,(r,state()))
a.picks.set('open legacy minecraft',None);fresh(*FOUR);say('open minecraft','Prism Launcher');r=say('no. legacy minecraft','Minecraft');ok('not known yet: asks',r[0][0]=='question' and where('Minecraft') is not None,(r,state()))
r=say('use prism launcher for minecraft from now on');ok('and back to one',a.picks.all['minecraft']=='Prism Launcher',(r,a.picks.all))
r=say('let it ask me about minecraft please',ai=['# x\nremember When the user says "open Minecraft", always ask which one\ndone Noted.']);ok('also when the AI writes it down',a.picks.all['minecraft']==QQ.EVERY,(r,a.picks.all,LOG))
for t_ in ('discord is slow','minecraft is not open','youtube is a website','steam is still loading','is minecraft open','what is discord','my music is in the music folder'): ok('no name: '+t_,QQ.nickname(t_,MENU) is None,QQ.nickname(t_,MENU))
a.learned.tell('When the user says "open Minecraft", always ask which version: legacy or Java');a.picks.set('minecraft',None);a.picks.all['minecraft']='Minecraft'
b2=M.App({**cfg},lambda:None,lambda t:None,lambda *x:None,model);ok('old note becomes real',b2.picks.all.get('minecraft')==QQ.EVERY and not any('always ask' in x for x in b2.learned.told()),(b2.picks.all,b2.learned.told()))
a.picks.set('minecraft',None)
import manner
class D:
    def random(s):return .1
    def choice(s,x):return x[0]
q=manner.Manner(D());print('     ',[q.dress(t) for t in ['YouTube is open.','Closed the tab "a. b is open.".','Minecraft is open.','YouTube is open.','I closed nothing, because I don\'t see "x".','Volume 40.','Steam is open.']])
seen=set()
q=manner.Manner();out2=[q.dress('YouTube is open.') for _ in range(400)];ok('a remark only once, always names it',sum('See you' in o for o in out2)==1 and all('YouTube' in o for o in out2),set(out2))
ok('bad news stays plain',all(q.dress(b)==b for b in ['I could not close it: x','Okay, nothing changed.','Steam is starting, but I could not move it yet.'] for _ in range(50)))
print('BAD',bad);import os;os._exit(0)
