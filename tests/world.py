# a small pretend desktop: real pc.py logic on fake windows, the whole app around it
import sys,types,threading,pathlib,tempfile,time,re,contextlib,types as T
sys.path.insert(0,''+__import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'..','app'))+'');sys.dont_write_bytecode=True
SCR=[dict(left=a,top=0,width=c,height=d,main=i==0) for i,(a,c,d) in enumerate([(0,2560,1440),(-3840,1920,1080),(-1920,1920,1080),(2560,1920,1080)])]
LIVE='Boneworks 100% VR Speedruns, Day 18 - YouTube';Z=[]
class Win:
    n=100
    def __init__(s,title,app,screen=0,tabs=None):
        Win.n+=1;s.h=Win.n;s.app=app;s.t=title;s.tabs=tabs;s.at=0;x=SCR[screen];s.r=(x['left']+50,50,900,700);Z.insert(0,s)
    @property
    def title(s):return (s.tabs[s.at]+' \u2014 LibreWolf') if s.tabs else s.t
def W(h):return next((x for x in Z if x.h==h),None)
w=types.ModuleType('winapi')
class U:
    def __getattr__(s,n):return lambda *a:0
    def IsWindow(s,h):return bool(W(h))
    def IsWindowVisible(s,h):return bool(W(h))
    def GetForegroundWindow(s):return Z[0].h if Z else 0
    def PostMessageW(s,h,m,a,b):
        x=W(h)
        if m==0x10 and x:Z.remove(x)
    def IsWindowEnabled(s,h):return True
w.user32=U();w.screens=lambda:SCR;w.all_windows=lambda:[x.h for x in Z];w.rect_of=lambda h:W(h).r if W(h) else (0,0,0,0);w.text_of=lambda h:W(h).title if W(h) else '';w.app_of=lambda h:W(h).app if W(h) else ''
w.class_of=lambda h:'CabinetWClass' if W(h) and W(h).app=='explorer' else 'X';w.path_of=lambda h:(W(h).app if W(h) else 'x')+'.exe';w.pid_of=lambda h:h;w.cloaked=lambda h:False;w.borrow=lambda h=None,*a,**k:(h and W(h) and front(h),contextlib.nullcontext())[1];w.dead=set();w.unseen=lambda o:None;w.MEDIA=set();w.in_view=lambda h:True;w.root=lambda h:h;w.window_at=lambda x,y:Z[0].h;GUARD=set();w.guarded=lambda h:h in GUARD
def front(h):
    x=W(h);Z.remove(x);Z.insert(0,x);return True
w.front=front;w.key_codes=lambda c:[c,c]
def newtab(name):
    b=next(x for x in Z if x.app=='librewolf');b.tabs.append(name);b.at=len(b.tabs)-1;front(b.h)
CLOSED=[]
KEYS=[]
def press(c):
    b=Z[0];KEYS.append(c)
    if c=='ctrl+w' and b.tabs:
        CLOSED.append(b.tabs.pop(b.at));b.at=max(0,b.at-1)
        if not b.tabs:Z.remove(b)
    if c=='ctrl+shift+t' and b.tabs:b.tabs.append(CLOSED.pop());b.at=len(b.tabs)-1
w.press=press;w.browser_path=lambda n:n+'.exe'
def move_to(h,n,o):
    x=W(h);x.r=(n['left']+50,50)+x.r[2:]
w.move_to=move_to
DRAG=[True]
def drag(x1,y1,x2,y2,stopped=None):
    b=Z[0]
    if DRAG[0] and b.tabs and len(b.tabs)>1:
        t=b.tabs.pop(b.at);b.at=0;n=Win('', 'librewolf',tabs=[t]);n.r=(int(x2)-100,int(y2),900,700)
w.drag=drag
sys.modules['winapi']=w
for m in('cv2','numpy'):
    try:__import__(m)
    except ImportError:sys.modules[m]=T.ModuleType(m)
import main as M,pc as P,hands,limits,programs,questions
M.HERE=pathlib.Path(tempfile.mkdtemp())
class C:
    def __getattr__(s,n):return lambda *a,**k:None
MENU=[('Minecraft','mc'),('Prism Launcher','p'),('CurseForge','c'),('Discord','d'),('Steam','s'),('LibreWolf','lw'),('Notepad','n'),('Task Manager','tm')]
SITES={'youtube.com':'YouTube','github.com':'GitHub','hacker':'Hacker News'}
class PC(P.PC):
    def start(s):s.menu,s.menu_at=MENU,1e12;s.uia=s.shell=None;s.message_click=lambda *a:False
    def report(s):return 'ok'
    def list_apps(s):pass
    def folders(s):return {}
    def settle(s,*a):pass
    def tiny(s):return repr([(x.h,x.title,x.r) for x in Z])
    @staticmethod
    def differs(a,b):return a!=b
    def picture(s,*a):return None
    def nodes(s,h):return []
    def address(s):return 'https://youtube.com/watch?v=live' if W(s.target) and LIVE[:9] in W(s.target).title else 'https://x.y/'+W(s.target).title.split(' ')[0] if W(s.target) and W(s.target).tabs else ''
    def tabs(s):
        x=W(s.target);return [('el',50019,t,(x.r[0]+i*100,x.r[1],100,30),i==x.at) for i,t in enumerate(x.tabs or [])] if x else []
    def use(s,it,how):return None
    def real_click(s,x,y,b='left',c=1):
        z=W(s.target)
        if z and z.tabs and y<z.r[1]+30:
            i=int((x-z.r[0])//100)
            if b=='middle' or (x-z.r[0])%100>=80:       # closes that tab
                CLOSED.append(z.tabs.pop(i));z.at=max(0,min(z.at-(i<z.at),len(z.tabs)-1))
                if not z.tabs:Z.remove(z)
            else:z.at=i
    def read(s,h,win):
        x=W(h);s.items={i+1:dict(name=t,role='tab',box=(x.r[0]+i*100,x.r[1],100,30),el=None,can={},readonly=False,id='',enabled=True,secret=False,value='',lines=False) for i,t in enumerate(x.tabs or ['OK']+['b']*9)}
        for i,t in enumerate(x.tabs or []):     # every tab has its X, like in Firefox
            s.items[50+i]=dict(s.items[i+1],name='Close tab',role='button',box=(x.r[0]+i*100+80,x.r[1],16,16),can=dict(press=True),el=None)
        return [f'[{i}] {q["role"]} "{q["name"]}"' for i,q in s.items.items()],[],False
    def open(s,plan,inside=None):
        kind,what,_=plan
        if inside and kind=='url':front(inside)
        if kind=='app':
            ex=next((x for x in Z if x.app==what[0].lower().replace(' ','')),None)
            if ex:front(ex.h)
            else:Win({'Minecraft':'Minecraft: Xbox One Edition'}.get(what[0],what[0]),what[0].lower().replace(' ',''))
        else:newtab(LIVE if 'watch' in what else next((v for k,v in SITES.items() if k in what),what))
        s.target=Z[0].h;s.can_undo('closed it',lambda:None);return f'opened, the window is "{Z[0].title[:50]}"'
P.subprocess=T.SimpleNamespace(Popen=lambda a,**k:Win('','librewolf',tabs=[LIVE]) if '--new-window' in a else None)
out=[];asked=[]
AI=[]
def model(cfg,msgs,form=None,halt=None,slot=1,each=None):
    if isinstance(form,dict):
        if 'parts' in str(form):
            CHECKS.append(msgs[-1]['content']);return VERDICT.pop(0) if VERDICT else '{"parts":[{"asked":"x","proof":"y","ok":true}]}'
        return '{"facts":[],"lesson":"","lessons":[]}'
    PROMPTS.append(msgs[-1]['content'])
    raw=AI.pop(0) if AI else '# x\ndone I can not do that.'
    if each:
        for l in raw.split('\n'):
            if each(l) is False:break
    return raw
CHECKS=[];VERDICT=[];PROMPTS=[]
cfg={**M.DEFAULTS,'make_pc':lambda:PC(cfg,C(),lambda t:LOG.append(t)),'pointer':C(),'browsers':{'librewolf'},'browser_now':'','wake':'browser','speak':False}
LOG=[]
a=M.App(cfg,lambda:None,lambda t:None,lambda k,t='':(LOG if k=='log' else out).append(t if k=='log' else (k,str(t))),model)
threading.Thread(target=a.loop,daemon=True).start();time.sleep(.2)
def say(t,*answers,ai=()):
    out.clear();CHECKS.clear();PROMPTS.clear();KEYS.clear();LOG.clear();AI[:]=list(ai);a.heard(t,True)
    for x in answers:
        e=time.time()+5
        while not a.waiting and time.time()<e and a.busy:time.sleep(.01)
        a.heard(x,True);time.sleep(.05)
    e=time.time()+25
    while a.busy and time.time()<e:time.sleep(.01)
    return [(k,x) for k,x in out if k in('ai','note','aside','question','error')]
def state():return [(x.title.replace(' \u2014 LibreWolf',''),x.app,['main','far left','left','right'][__import__('screens').of(x.r,SCR)]) for x in Z]
bad=0
def ok(n,c,info=''):
    global bad;bad+=not c;print(('ok   ' if c else 'FAIL ')+n+('' if c else f'   {info}'))
