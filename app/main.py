"""Everything between the window and the agent: words, tasks, answers and settings."""
import difflib, json, os, queue, re, threading, time, unicodedata
from pathlib import Path

import agent
import browser
import instant
import knows
import learned
import limits
import manner
import questions

HERE = Path(__file__).resolve().parent
VERSION = "1.0.0 beta 10"
DEFAULTS = {"context": 16384, "max_steps": 300,
            "converse": False, "manner": True, "questions": 1, "updates": True, "ways": 0, "wake": "browser", "taught": {}, "watch": True, "voice": 3, "speak": True, "careful": False, "show_picture": True, "mic": None, "mic_gain": 1.0,
            "browser": "", "browser_path": "",
            "models": "", "keys": {},
            "whole_pc": True, "closed": "", "every_picture": False,
            "metro": False, "accent": {}, "places": {}, "yolo": False, "on_top": True, "direct": False,                    # joins the pages of the open browser, which needs a permission in there
            "own_browser": False, "chosen": False, "use_cookies": True, "use_history": False, "search": "https://search.brave.com/search?q="}
WEB = re.compile(r"\b(web ?sites?|web|browser|tabs?|pages?|youtube|google|video|videos|quiz|questions?|form|links?|https?|www|\w+\.(com|org|net|io|gov|edu|tv))\b", re.I)
PC = re.compile(r"\b(files?|folders?|desktop|downloads?|documents|windows|program|programs|app|apps|settings|pc|computer|screens?|monitors?|drive|disk|command|"
                r"powershell|task manager|explorer|volume|wallpaper|notepad|calculator|steam|discord|spotify|screenshot|start menu|taskbar|bluetooth|wi-?fi|bookmarks?|"
                r"maximi[sz]e|minimi[sz]e|full ?screen|extensions?|address bar|the window|this window|mouse|keyboard|clipboard)\b", re.I)
ROUTE = {"type": "object", "additionalProperties": False, "required": ["where"], "properties": {"where": {"type": "string", "enum": ["web", "pc"]}}}
YES = {"yes", "yeah", "yep", "yup", "sure", "okay", "ok", "confirm", "correct", "absolutely", "always"}
UNDO = instant.UNDO
PRACTICE = object()                             # the built-in test page
NO = {"no", "nope", "nah", "stop", "cancel", "don't", "dont", "wait", "not", "never", "abort", "quit"}
QUICK = [(r"(go )?back", "back"), (r"scroll (down|up)( a (bit|little))?|page (down|up)", "scroll"),
         (r"(open )?(up )?(a |another )?new tab( (on|in) (this|here|brave|chrome|(the|my|this) (browser|window)))?", "new_tab"), (r"(switch|next) tabs?", "next_tab"),
         (r"close (the |this )?tab", "close_tab")]


def plain(text):
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9' ]", " ", text.lower().replace("\u2019", "'")).split()


FILLER = {"um", "uh", "er", "hm", "hmm", "so", "and", "oh", "ah", "hey", "hi", "hello", "yo", "ok", "okay", "please", "well", "alright"}
COMMON = {"the", "a", "an", "i", "you", "he", "she", "we", "they", "it", "is", "my", "me", "to", "this", "that", "what", "yeah"}


def bad_wake(text):
    """Why this can't be the wake word, or ''."""
    w = plain(text)
    if not w:
        return "It needs English letters, because the ears only know English."
    if set(w) <= FILLER | COMMON | YES | NO:
        return "People say that all the time. Pick another one."
    if len("".join(w)) < 3:
        return "That is too short to hear well. Pick another one."
    return ""


def words(text):
    """Every word with the place where it ends."""
    return [(m[0].lower(), m.end()) for m in re.finditer(r"[a-z0-9']+", text.replace("\u2019", "'"), re.I)]


def squash(parts):
    return re.sub(r"[^a-z0-9]", "", "".join(parts))


def alike(said, want):
    """Both are lists of words. The ears may spell a name a bit differently, or split it, like "jar vis"."""
    def near(a, b, least):
        return difflib.SequenceMatcher(None, a, b, False).ratio() >= least
    if len(said) == len(want):
        return all(near(a, b, 0.75 if len(b) > 4 else 0.8) for a, b in zip(said, want))
    return near(squash(said), squash(want), 0.88)


def after_wake(text, wake, taught=()):
    """The command after the wake word, '' if only the wake word was said, None if it was not said.
    Only an "um" or "hey" may come before it, so "my browser is slow" does not count.
    taught: what the ears wrote when the user practiced the wake word in the settings."""
    want, said = plain(wake), words(text)
    for i in range(min(4, len(said))):
        for n in range(1, min(len(want) + 3, len(said) - i) + 1):
            part = [w for w, _ in said[i:i + n]]
            if want and alike(part, want) or squash(part) in taught:
                return text[said[i + n - 1][1]:].lstrip(" ,.!?;:-\u2026").rstrip()
        if said[i][0] not in FILLER:
            break
    return None


def is_yes(text):
    w = plain(text)
    return bool(w) and len(w) <= 6 and not set(w) & NO and (bool(set(w) & YES) or " ".join(w) in ("do it", "go ahead"))


DICTATE = re.compile(r"(?:start|begin|turn on|open) (?:the )?(?:dictation|dictating|dictate)(?: mode)?|dictation(?: mode)?(?: on)?|dictate|take dictation|(?:type|write) what i say")
END_DICTATE = re.compile(r"(?:stop|end|finish|turn off|exit|quit) (?:the )?(?:dictation|dictating|dictate|typing)(?: mode)?|dictation(?: mode)? off|i'm done dictating")
REMEMBER = re.compile(r"\W*(?:(?:please|can you|could you|hey|ok|okay)\s+)*(?:remember|don't forget|keep in mind|note)\s*,?\s+(?:that\s+)?(.{3,})", re.I | re.S)
FORGET = re.compile(r"\W*(?:please\s+)?forget\s+(?:about\s+)?(?:that\s+)?(.*)", re.I | re.S)


TALK = re.compile(r"(?:let's|lets|let us|i want to) (?:just )?(?:talk|chat|have a conversation)|(?:start|begin|turn on) (?:a |the )?conversation(?: mode)?|conversation mode(?: on)?|keep listening|stay with me")
END_TALK = re.compile(r"(?:that's|that is|that will be|that'll be) (?:all|it|everything)(?: for now)?|(?:stop|end|turn off|exit) (?:the )?(?:conversation|listening|talking)(?: mode)?|conversation mode off|"
                      r"good ?bye|bye(?: bye)?|never ?mind|we're done|i'm done|thanks that's all|thank you that's all")
NOTHING = re.compile(r"(?:(?:thanks|thank you|thx|cool|nice|great|good|okay|ok|yeah|yes|no|yep|mhm|hmm?|um|uh|oh|wow|lol|haha|alright|right|perfect|awesome|good job|very much|so|a lot) ?)+")
MAKE = [re.compile(r"\W*(?:please\s+)?(?:make|create|add|save)\s+(?:me\s+)?(?:a\s+|an\s+)?(?:new\s+)?(?:shortcut|routine|command)\s+(?:called\s+|named\s+)[\"']?(.{2,40}?)[\"']?\s*(?:,\s*)?(?:that|which|to|and it should|:)\s+(.{4,300})", re.I | re.S),
        re.compile(r"\W*(?:when|whenever|if)\s+i\s+say\s+[\"']?(.{2,40}?)[\"']?\s*(?:,\s*(?:then\s+)?|\s+then\s+|\s+you should\s+)(.{4,300})", re.I | re.S)]
FORMS = {"opens": "open", "closes": "close", "sets": "set", "plays": "play", "turns": "turn", "starts": "start", "launches": "launch", "goes": "go", "mutes": "mute", "searches": "search",
         "pauses": "pause", "maximizes": "maximize", "minimizes": "minimize", "shows": "show", "takes": "take", "makes": "make"}


def hands_do(text):
    """Does this say what to do, or is it only a name?"""
    return bool(re.search(r"\b(?:open|close|click|press|play|pause|type|write|go|start|launch|search|scroll|delete|make|create|move|set|turn|switch|save|copy|download|select|send|put|show|find|look|tell|undo|"
                          r"maximi[sz]e|minimi[sz]e|mute|unmute|stop|remember|what|why|how|who|when|where|is|are|can|do|does|did|you)\b", text, re.I))


def shortcuts():
    """The user's own commands: {"gaming mode": "open Steam, open Discord, volume 40"}."""
    out = {}
    for line in notes("my_shortcuts.txt", 6000).splitlines():
        name, _, steps = line.partition(":")
        name = instant.clean(name)
        if name and steps.strip() and len(name) <= 40:
            out[name] = steps.strip()
    return out


def is_stop(text):
    w = plain(text)
    return len(w) <= 4 and bool(set(w) & {"stop", "cancel", "abort"}) and not set(w) & {"don't", "dont", "not"} or w == ["stopped"]      # "stop" is often heard as that


def quick(text):
    """Simple commands that do not need the AI."""
    t = " ".join(w for w in plain(text) if w != "please")
    for pattern, action in QUICK:
        if re.fullmatch(pattern, t):
            return ("scroll_up" if "up" in t.split() else "scroll_down") if action == "scroll" else action
    return None


def stay_awake(on):
    """Keeps Windows from going to sleep during a long job. The screen may still turn off."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)


class Trouble(str):
    """A problem in plain words. details is the technical part, for whoever wants to see it."""
    details = ""

    def __new__(cls, text, details=""):
        me = super().__new__(cls, text)
        me.details = str(details)[:1500]
        return me


KNOWN = [(r"out of memory|cuda.*memory|vk_error_out_of|alloc.*fail", "The graphics card has no room left. Close games or other AI programs and try again."),
         (r"connection refused|connectionreset|remotedisconnected|10061|10054|timed? ?out", "The AI did not answer. It may still be starting, try again in a moment."),
         (r"no space left|winerror 112|disk full", "The disk is full. Make some room and try again."),
         (r"permission|winerror 5\b|access is denied", "Windows did not allow that. The program may run as administrator, then I can't use it."),
         (r"persistent_context|already running|user data dir|spawn", "The browser did not open. If this app is already running, close it first."),
         (r"target (?:page|closed)|browser has been closed", "The browser was closed in the middle of it."),
         (r"voice files|onnx|sherpa|whisper|kokoro", "Voice is not working, but you can type. Closing the app and opening it again often helps.")]


def trouble(e, otherwise):
    """What went wrong, so that anybody understands it."""
    raw = e if isinstance(e, str) else repr(e)
    return Trouble(next((text for p, text in KNOWN if re.search(p, raw, re.I)), otherwise), raw)


class App:
    """show(kind, text) sends things to the window: you, ai, step, progress, question, confirm, answered, busy, idle."""

    def __init__(self, cfg, make_browser, speak, show, model=agent.ask_model):
        self.cfg, self.make_browser, self.speak, self.show = cfg, make_browser, speak, show
        cfg["is_yes"] = is_yes
        self.tasks, self.answers = queue.Queue(), queue.Queue()
        self.stop, self.waiting, self.busy, self.woken = threading.Event(), False, False, 0.0
        self.running, self.browser, self.reopen = True, None, False
        self.teaching = None                    # a list while the user practices the wake word
        self.next_watch, self.paused, self.went = 0.0, False, 0.0
        self.talk_until, self.talking = 0.0, False      # until when no wake word is needed, and if that is a whole conversation
        self.dictating, self.chunks, self.last_task, self.spoken = False, [], None, False
        self.unread = True                      # the AI has not read its instructions yet
        self.number, self.stopped_at = 0, 0     # which task is running, and up to which one everything was stopped
        self.agent = agent.Agent(cfg, None, self.ask, self.confirm, self.stop.is_set, show, model)
        self.model = model
        closed = [x.strip() for x in cfg["closed"].splitlines() if x.strip()]
        cfg["closed_drives"] = [x for x in closed if re.fullmatch(r"[a-z]:?\\?", x, re.I)]
        limits.EXTRA = [x for x in closed if x not in cfg["closed_drives"] and len(x) > 2]
        cfg["own"] = ["Clickaloud\\", "SayClick\\", "VoiceBrowser\\"]          # its own folder, also under earlier names
        self.agent.learned = self.learned = learned.Learned(HERE / "learned.json", cfg["closed_drives"])
        self.agent.hurry = lambda: self.stop.is_set() and self.busy or not self.tasks.empty() or not self.running
        self.asked_before = ""                  # the request before this one, for "it's a separate item in the start menu"
        self.picks, self.asked = questions.Picks(HERE / "picks.json"), None       # which launcher, which music app
        self.manner, self.missed = manner.Manner(), None      # how it talks, and when it last found nothing to close
        self.hands, self.last_used = None, ("web", 0.0)
        if cfg["whole_pc"] and (os.name == "nt" or cfg.get("make_pc")):
            self.give_hands()

    def give_hands(self):
        """Lets it use the whole PC, not only the browser."""
        import hands
        make, log = self.cfg.get("make_pc"), lambda t: self.show("log", t)
        if not make:
            import cursor
            import pc
            self.cfg["browsers"], pointer = pc.BROWSERS, cursor.Cursor(color=self.cfg["pointer_now"] if self.cfg.get("pointer_now") else "#FFC400")
            make = lambda: pc.PC(self.cfg, pointer, log)
        else:
            pointer = self.cfg["pointer"]

        def asker(kind, question):
            if kind == "confirm":
                return self.confirm(question, False) == "yes"
            text, *options = [x.strip() for x in question.split("|") if x.strip()] or ["What should I do?"]
            answer = self.ask(questions.Ask(text, options[:5]))
            return questions.match(answer, options) or answer if answer and options else answer

        def model(msgs, form, spare=False, each=None):
            return self.model(self.cfg, msgs, form, self.agent.hurry if spare else self.stop.is_set, 1, **({"each": each} if each else {}))

        def on(kind, text):
            self.show(kind, text.split(",", 1)[-1] if kind == "photo" else text)
        self.hands = hands.Hands(self.cfg, make, pointer, self.learned, model, None, on, log, web=self.on_web, about=lambda: self.agent.about + "\n" + self.agent.rules,
                                 asker=asker, halt=self.stop, own_thread=False)
        self.hands.inbox = self.agent.inbox
        self.agent.pc = self.on_pc

    @property
    def by_hand(self):
        """Uses the open browser from the outside like a person, so the browser does not have to be asked for anything."""
        return bool(self.hands and (self.cfg.get("browser_now") == "" or self.cfg["own_browser"] and not self.cfg["direct"]))

    def do_quick(self, action):
        """Back, tabs and scrolling in the open browser, without the AI."""
        def go(pc):
            pc.use_front(() if "scroll" in action else knows.BROWSER)
            if not pc.target:
                return "There is no window for that."
            if "scroll" in action:
                pc.scroll(-1 if action == "scroll_down" else 1)
                return "Scrolled."
            pc.key({"back": "alt+left", "new_tab": "ctrl+t", "next_tab": "ctrl+tab", "close_tab": "ctrl+w"}[action])
            return done
        done = {"back": "Went back.", "new_tab": "Opened a new tab.", "next_tab": "Switched tab.", "close_tab": "Closed the tab."}[action]
        return self.hands.quick(go)

    def open_page(self, url):
        self.open_browser()
        self.browser.use_open_tab("")
        self.browser.do("open", text=url)

    def on_web(self, task):
        """The hands need something done on a website."""
        self.open_browser()
        self.browser.use_open_tab(task)
        old, self.agent.pc = self.agent.pc, None        # not back and forth forever
        try:
            return self.agent.run(task)
        finally:
            self.agent.pc = old

    def on_pc(self, task):
        """The browser part needs something done outside the browser."""
        old, self.hands.web = self.hands.web, None
        try:
            return self.hands.work(task) or "stopped"
        finally:
            self.hands.web = old

    def where(self, task):
        """Is this a job for the browser or for the rest of the PC?"""
        web, pc = bool(WEB.search(task)), bool(PC.search(task))
        if self.by_hand:
            return "pc"
        if self.hands and (knows.AROUND.search(task) or limits.SHOWN.search(task)):     # around the page, or in a terminal
            return "pc"
        if not self.hands or web and not pc:
            return "web"
        if pc and not web:
            return "pc"
        if not web and not pc and time.time() - self.last_used[1] < 300:       # "unmute it": goes on where the last task was
            return self.last_used[0]
        try:
            raw = self.model(self.cfg, [{"role": "user", "content":
                             "A user gives an assistant this task. Does it happen on a website or in the browser (web), or in other Windows programs, files or "
                             f"settings (pc)? If it needs both, say where it starts.\n\nTask: {task}"}], ROUTE, self.stop.is_set)
            return agent.dig(raw)["where"]
        except (ValueError, KeyError, TypeError):
            return "web"

    # ---- called by the ears or the window ----
    def heard(self, text, typed=False):
        if self.teaching is not None and not typed:
            self.learn(text)
            return
        command = after_wake(text, self.cfg["wake"], self.taught())
        if self.dictating and not typed:
            self.dictate(text, command)
            return
        if self.busy:
            said = command or text
            if is_stop(said):
                self.show("you", said)
                self.halt()
            elif self.waiting:
                options = getattr(self.asked, "options", ())
                if not typed and not command and options and len(plain(said)) > 7 and not questions.match(said, options):
                    return                      # somebody else is talking, or the TV
                self.show("you", said)
                self.answers.put(said)
            elif typed or command:              # advice while it works, like "skip question 5"
                self.show("you", said)
                self.agent.inbox.append(said)
            return
        if command is None and not typed and time.time() < self.talk_until:
            said = " ".join(plain(text))
            if END_TALK.fullmatch(said):
                self.talk_over()
                return
            if NOTHING.fullmatch(said + " ") or len(said) < 3:
                self.open_ears()
                return                          # nice, but nothing to do
            command = text
        if command is None:
            if not typed and time.time() - self.woken > 8 and not (time.time() - self.went < 3 and re.match(r"\W*(and|then)\b", text, re.I)):
                return                          # not talking to us, so it is dropped
            command = text
        if not command:
            self.woken = time.time()
            self.show("step", "Yes?")
            return
        self.woken = 0.0
        if " ".join(plain(command)) in ("new chat", "start a new chat", "open a new chat", "clear the chat"):
            self.show("new chat")
            return
        self.show("you", command)
        if self.talking:
            self.open_ears()
        self.learned.heard(command)
        if self.small_talk(command):
            return
        keep = instant.to_keep(command)         # "close Discord to the tray. remember that for every time I say close Discord"
        if keep:
            command, name = keep
            if name and instant.clean(name) != instant.clean(command):
                self.show("aside", self.make_shortcut(name, command))
            elif not name:
                self.show("aside", "Okay, I'll remember that." if self.learned.tell(command) else "I can't keep that, it looks like something secret.")
        said = " ".join(plain(command))
        own = self.own_shortcut(command)
        if own:
            self.show("log", f"shortcut: {own}")
            command = own
        if self.hands and UNDO.fullmatch(said):
            self.spoken = not typed
            self.begin(UNDO)
            return
        if self.last_task and re.fullmatch(r"(?:(?:do|try) (?:it|that) )?(?:again|once more|one more time)|repeat (?:it|that)|(?:do|try) (?:it|that) again", said):
            command = self.last_task
        command = self.goes_on(command)
        self.last_task, self.spoken = command, not typed
        if " ".join(plain(command)) in ("stop", "stop it", "stop that", "cancel"):     # also stops looking out for buttons
            self.stop.set()
            self.show("aside", "Okay, I leave everything alone until you ask for something.")
            return
        self.begin(command)

    def goes_on(self, command):
        """"Close the window on main" did not work, and now only "the file explorer window": that still means close it."""
        old, self.missed = self.missed, None
        if old and time.time() - old < 90 and not hands_do(command) and len(command.split()) < 12 and not re.search(r"\?|\b(?:no|not|never ?mind|don't|dont|nothing|forget)\b", command, re.I):
            self.show("log", "goes on with: close")
            return "close " + re.sub(r"^\W*(?:(?:i mean|i meant|it's|its|yeah|yes|well|just|only)\s+)+", "", command, flags=re.I)
        return command

    def early(self, text):
        """The ears got something after a very short pause. True if it was a whole command that is on its way now."""
        if self.teaching is not None or self.dictating:
            return False
        command = after_wake(text, self.cfg["wake"], self.taught())
        if self.busy:
            if is_stop(command or text) and not self.waiting:
                self.heard(text)
                return True
            return False
        if command is None and time.time() < self.talk_until:
            command = text
        if command and self.hands and (instant.sure(command) or UNDO.fullmatch(instant.clean(command)) or self.own_shortcut(command)):
            self.heard(text)
            self.went = time.time()
            return True
        return False

    # ---- without the wake word ----
    def open_ears(self):
        """For a while, or as long as the conversation goes on, the wake word is not needed."""
        self.talk_until = time.time() + (180 if self.talking else 15 if self.cfg["converse"] and self.spoken else 0)
        self.show("open ears", "1" if self.talk_until > time.time() else "")

    def talk_over(self, quiet=False):
        self.talking, self.talk_until = False, 0.0
        self.show("open ears", "")
        if not quiet:
            self.show("aside", f"Okay. Say \"{self.cfg['wake']}\" when you need me.")

    # ---- the user's own commands ----
    @staticmethod
    def own_shortcut(command):
        mine, t = shortcuts(), instant.clean(command)
        name = t if t in mine else re.sub(r"^(?:start|run|do|activate|turn on|switch to|launch|use|begin) (?:the |my )?|(?: (?:shortcut|routine|please))$", "", t)
        return mine.get(name)

    def make_shortcut(self, name, steps):
        name = " ".join(re.findall(r"[\w'+-]+", name))
        steps = re.sub(r"\b(\w+)\b", lambda m: FORMS.get(m[1].lower(), m[1]), steps.strip().rstrip("."))
        steps = re.sub(r"\s*(?:,\s*(?:and\s+(?:then\s+)?)?|\band then\b)\s*", ", ", steps)
        if instant.clean(name) in ("stop", "cancel", "") or limits.SECRET.search(steps):
            return "That can't be a shortcut."
        path = HERE / "my_shortcuts.txt"
        old = [x for x in notes("my_shortcuts.txt", 6000).splitlines() if instant.clean(x.partition(":")[0]) != instant.clean(name)]
        path.write_text("\n".join([x for x in old if x.strip()] + [f"{name}: {steps}"]) + "\n", encoding="utf-8")
        return f"Saved. When you say \"{name}\", I do this: {steps}."

    def small_talk(self, command):
        """Dictation and things to remember. They need no AI."""
        said = " ".join(plain(command))
        if self.hands and DICTATE.fullmatch(said):
            self.dictating, self.chunks = True, []
            self.show("aside", "Dictation is on. Click into a text box and talk. Say \"new line\", \"scratch that\" or \"stop dictation\".")
            return True
        if TALK.fullmatch(said):
            self.talking, self.spoken = True, True
            self.open_ears()
            self.show("aside", "Okay, just talk, you don't need the wake word now. Say \"that's all\" when you are done.")
            return True
        if (self.talking or time.time() < self.talk_until) and END_TALK.fullmatch(said):
            self.talk_over()
            return True
        for form in MAKE:
            m = form.fullmatch(command.strip())
            if m:
                self.show("note", self.make_shortcut(m[1], m[2]))
                return True
        if re.fullmatch(r"(?:what|which|show me my|list my|show my) ?(?:are my |own )?(?:shortcuts|routines)(?: do i have| are there)?", said):
            self.show("ai", "\n".join(f"- {k}: {v}" for k, v in shortcuts().items()) or "None yet. Say \"make a shortcut called gaming mode that opens Steam and Discord\".")
            return True
        m = REMEMBER.fullmatch(command.strip())
        if m and not re.match(r"(to|when|what|how|where|who|the time)\b", m[1], re.I):
            good = self.learned.tell(m[1])
            self.show("note", "Okay, I'll remember that." if good else "I can't keep that, it looks like something secret.")
            return True
        if re.fullmatch(r"help|what can (?:you do|i say|i ask you)|what do you do|how does this work|show me what you can do|commands?", said):
            self.show("ai", instant.help_text(self.cfg["wake"]))
            return True
        answer = self.manner.chat(said) if self.cfg["manner"] else None
        if answer:
            self.show("ai", answer)
            self.speak(answer)
            return True
        changed = questions.change(command, self.picks, self.menu())
        if changed:
            self.show("note", changed)
            return True
        if re.fullmatch(r"what do you (?:remember|know)(?: about me)?|what did i tell you to remember|what have you remembered", said):
            every = self.learned.told() + [f"{v} is {self.picks.label(k)}" if not k.startswith("open ") else f"{self.picks.label(k)} means {v}" for k, v in self.picks.all.items()]
            self.show("ai", "You told me:\n" + "\n".join(f"- {x}" for x in every) if every else "Nothing yet. Say \"remember\" and then what I should know.")
            return True
        m = FORGET.fullmatch(command.strip().rstrip("."))
        if m and said not in ("forget it", "forget about it", "never mind"):
            what = "" if m[1].strip().lower() in ("", "that", "it", "this", "the last one", "the last thing") else m[1]
            gone = self.learned.forget(what)
            self.show("note", f"Forgotten: {gone}" if gone else "I don't remember anything like that.")
            return True
        return False

    def dictate(self, text, command):
        """Everything that is said gets typed where the cursor is."""
        said = " ".join(plain(command if command else text))
        if END_DICTATE.fullmatch(said) or is_stop(said) and command:
            self.dictating = False
            self.show("aside", "Dictation is off.")
            return
        if said in ("scratch that", "undo that", "delete that", "take that back"):
            if self.chunks:
                n = len(self.chunks.pop())
                self.tasks.put((self.number + 1, ("untype", n)))
            return
        if said in ("new line", "next line", "enter", "new paragraph"):
            out = "\n\n" if "paragraph" in said else "\n"
        else:
            out = re.sub(r",?\s*\b[Nn]ew (line|paragraph)\b[.,]?\s*", lambda m: "\n" if m[1] == "line" else "\n\n", text.strip())
            out = (" " if self.chunks and self.chunks[-1][-1:] not in "\n" else "") + out
        self.chunks.append(out)
        self.tasks.put((self.number + 1, ("type", out)))

    def menu(self):
        """Every program and game that is installed, as far as it is known yet."""
        pc = getattr(self.hands, "pc", None)
        return list(getattr(pc, "menu", None) or getattr(self.hands, "menu", None) or [])

    def clear_up(self, task):
        """Asks first if the request can mean different things. Returns the clear request, or None if the user dropped it."""
        self.hands.hints = []
        if instant.read(task) == [("close it", "")] and self.cfg["questions"] and not self.cfg["yolo"]:
            titles = self.hands.quick(lambda pc: None if self.hands.subject(pc) else [x["title"] for x in pc.windows() if not x["closed"]])
            if titles:                          # better one question than closing the wrong thing
                said = self.ask(questions.Ask("What should I close?", titles[:5] + ["Nothing"]))
                hit = questions.match(said, titles[:5]) if said and said != "Nothing" else None
                if not hit:
                    if said:
                        self.show("note", "Okay, everything stays open.")
                    return None
                return f"close the window \"{hit}\""
        menu = self.menu() or self.hands.quick(lambda pc: list(getattr(pc, "menu", [])))
        if not menu and any(g["trigger"].search(task) for g in questions.GROUPS):       # it is still looking what is installed
            end = time.time() + 5
            while not menu and time.time() < end and not self.stop.is_set():
                time.sleep(0.1)
                menu = self.menu()
        new, hints = questions.ask_all(task, menu, self.picks, (lambda q: questions.YOU_PICK) if self.cfg["yolo"] else self.ask,
                                       lambda name: self.hands.quick(lambda pc: [x["title"] for x in (pc.open_window(name) if name else pc.windows())]), self.cfg["questions"],
                                       lambda t: self.show("log", t), self.asked_before)
        self.asked_before = task
        if new is None:
            if hints and not self.stop.is_set():
                self.show("note", hints)
            return None
        for x in hints:
            if x[0] == "!" and not self.cfg["yolo"]:
                self.show("aside", f"Okay, {x[1:]}. I'll remember that, you can change it in Settings, Memory.")
        self.hands.hints = [x for x in hints if x[0] != "!"]
        if new != task:
            self.show("log", f"clear now: {new[:300]}")
        return new

    def begin(self, task):
        self.busy = True                        # from now on, new words belong to this task
        self.number += 1
        self.show("busy", "")
        self.tasks.put((self.number, task))

    def taught(self):
        """How the ears write the wake word that is set now."""
        known = self.cfg["taught"]
        return known.get(" ".join(plain(self.cfg["wake"])), ()) if isinstance(known, dict) else ()

    def learn(self, text):
        """Three tries at the wake word. Remembers how the ears write it, if that is not known yet."""
        s = squash(plain(text))
        if after_wake(text, self.cfg["wake"], self.taught()) == "":
            self.teaching.append("")
            note = "I know that one"
        elif not 3 <= len(s) <= 24 or len(plain(text)) > len(plain(self.cfg["wake"])) + 3 or bad_wake(text):
            note = "that can't be it, say only the wake word"
        else:
            self.teaching.append(s)
            note = "learned"
        self.show("taught", (len(self.teaching), f'I heard "{text.strip(" .!?")}", {note}.'))

    def practice(self):
        if not self.busy:
            self.show("you", "Do the practice test")
            self.begin(PRACTICE)

    def halt(self):
        """Stops at once. The window is free again right away, even if something still needs a moment to end."""
        if not self.busy:
            return
        self.stop.set()
        self.stopped_at = self.number
        self.busy = self.waiting = False
        self.answers.put(None)
        if self.hands:
            self.hands.stop_now()
        self.show("answered", "")
        self.show("ai", "Stopped.")
        self.show("idle", "")

    # ---- used by the agent ----
    def say(self, text, kind="ai"):
        if self.stop.is_set():                  # it was stopped, so nothing more about that task
            return
        self.show(kind, text)
        self.speak(text.aloud() if isinstance(text, questions.Ask) else text)

    def ask(self, question, kind="question", seconds=1800):
        """Waits up to half an hour, so a long job is not lost when the user steps away."""
        while not self.answers.empty():
            self.answers.get()
        if self.stop.is_set():
            return None
        if self.cfg["yolo"]:
            return None if "private" in question else "yes" if "keep going" in question else "No questions now. Decide yourself what fits best."
        self.asked = question
        self.waiting = True                     # before speaking, so a fast answer counts
        self.say(question, kind)
        try:
            return self.answers.get(timeout=seconds)
        except queue.Empty:
            return None
        finally:
            self.waiting = False
            self.show("answered", "")

    def confirm(self, question, may_repeat):
        if self.cfg["yolo"]:
            why = limits.yolo_refuses(question)
            self.show("log", f"YOLO, {'not done, ' + why if why else 'did it without asking'}: {question[:200]}")
            return "no" if why else "yes"
        a = self.ask(question, "confirm all" if may_repeat else "confirm")
        if not a or not is_yes(a):
            return "no"
        return "always" if may_repeat and "always" in plain(a) else "yes"

    # ---- the browser may only be touched from the thread that runs this ----
    def loop(self):
        try:
            self.open_browser()
        except browser.NeedsSetup as e:
            self.show("setup done", "")
            self.show("ai", str(e))
        except Exception as e:
            self.show("error", Trouble("The browser did not open. If this app is already running, close it first.", e))
        while self.running:
            try:
                number, task = self.tasks.get(timeout=0.3)
                if number <= self.stopped_at:
                    continue                    # stopped before it even started
                self.stop.clear()
                if isinstance(task, tuple):     # dictation
                    self.write_down(*task)
                    continue
                if number <= self.stopped_at:   # stopped in this very moment
                    self.stop.set()
                    continue
                self.work(task, number)
            except queue.Empty:
                if self.talk_until and time.time() > self.talk_until:
                    self.talk_over(quiet=not self.talking)
                if self.unread:
                    self.read_ahead()
                self.watch()
        if self.browser:
            self.browser.close()

    def read_ahead(self):
        """Lets the AI read its instructions while nothing is going on, so the first task starts faster."""
        brain = self.cfg.get("engine")
        if not self.hands or not brain or self.busy:
            self.unread = not self.hands is None and bool(brain) and self.unread
            return
        if not (getattr(brain, "way", None) and brain.alive()):
            return
        self.unread = False
        try:
            import hands
            rules = hands.rules(not self.by_hand, self.cfg["questions"], self.cfg["manner"])
            brain.ask([{"role": "system", "content": rules}, {"role": "user", "content": "Ready?"}], None, most=1, patience=120, halt=self.agent.hurry, slot=1)
        except Exception as e:                  # only a head start, nothing depends on it
            self.show("log", f"reading ahead: {e!r}"[:200])

    def write_down(self, what, value):
        try:
            self.hands.quick(lambda pc: pc.type_here(value) if what == "type" else pc.untype(value))
        except Exception as e:
            self.show("aside", f"I could not type that: {str(e)[:160] or type(e).__name__}")

    def watch(self):
        """Between tasks: when a button shows up that one of the user's rules names, the AI has a look at it."""
        brain = self.cfg.get("engine")
        if time.time() < self.next_watch or not self.cfg["watch"] or self.paused or self.stop.is_set() or not self.browser or \
                brain and not (brain.way and brain.alive()):
            return
        self.next_watch = time.time() + 1.5
        rules = notes("my_rules.txt", 2000)
        try:
            said = self.agent.watch(rules) if rules else None
            if said:
                self.show("aside", said)
        except Exception as e:                  # not worth bothering the user, it tries again a bit later
            self.next_watch = time.time() + 20
            self.show("log", f"watching: {e!r}"[:400])

    def forget(self):
        """A new chat: nothing from earlier tasks is sent to the AI any more. What it learned stays."""
        for x in (self.agent, self.hands):
            if x:
                x.talk, x.last_result, x.before = None, None, []
        if self.hands:
            self.hands.meanwhile, self.hands.touched = [], []
        self.last_used = ("web", 0.0)

    def open_browser(self):
        if self.reopen and self.browser:        # the settings changed
            self.browser.close()
            self.browser = self.agent.browser = None
        self.reopen = False
        if self.by_hand:
            return
        if self.cfg.get("browser_now") == "":
            raise browser.NeedsSetup("To use your browser I need \"Use the whole PC\", it is in Settings, General. Turn it on and start me again.")
        self.wait_for_setup()
        if self.browser is None or not self.browser.alive():
            if self.browser:
                self.browser.close()
            self.browser = self.agent.browser = None
            self.browser = self.agent.browser = self.make_browser()

    def wait_for_setup(self):
        """The user's own browser has to be told once to let us in. Goes on by itself when that is done."""
        c = self.cfg
        if not c["own_browser"] or self.browser and self.browser.alive():
            return
        name, told, end = c.get("browser_now") or "brave", False, time.time() + 600
        while self.running and not self.stop.is_set() and c["own_browser"]:
            try:
                browser.debug_address(browser.data_folder(name), name)
                self.show("setup done", f"Connecting. Press Allow in {name.capitalize()} if it asks.")
                return
            except browser.NeedsSetup as e:
                if not told:
                    self.show("setup", name)
                    told = True
                if time.time() > end:
                    raise e
            time.sleep(1)
        self.show("setup done", "")

    def work(self, task, number=0):
        stay_awake(True)
        used = result = None
        try:
            if self.reopen:
                self.open_browser()
            if self.hands:
                self.hands.web = None if self.by_hand else self.on_web
            if task is UNDO:
                self.show("log", "TASK: undo")
                said, task = self.hands.undo()
                if not task:
                    if said and not self.stop.is_set():
                        self.show("note", said)
                    return
                self.show("step", "Taking it back")
            elif self.hands and task is not PRACTICE:
                self.show("log", f"TASK ({'spoken' if self.spoken else 'typed'}): {task[:300]}")
                self.hands.spoken = self.spoken
                self.hands.web_open = None if self.by_hand else self.open_page
                self.agent.about, self.agent.rules = notes("about_me.txt", 2500), notes("my_rules.txt", 2000)
                task = self.clear_up(task)
                if task is None or self.stop.is_set():
                    return
                said = self.hands.obvious(task)
                if self.stop.is_set():
                    return
                if said:
                    if said.startswith("I closed nothing") and len(instant.read(task) or ()) == 1:
                        self.missed = time.time()
                    self.show("note", self.manner.dress(said) if self.cfg["manner"] else said)
                    self.agent.before = (self.agent.before + [(task, said)])[-4:]
                    return
            if self.by_hand and task is not PRACTICE and quick(task):
                said = self.do_quick(quick(task))
                if said and not self.stop.is_set():
                    self.show("note", said)
                return
            if self.by_hand and task is PRACTICE:
                self.agent.about = self.agent.rules = ""
                self.hands.quick(lambda pc: pc.open(("url", (HERE / "practice.html").as_uri(), "")))
                self.say(self.hands.work("Do the practice test in this browser window. Press Start, answer every question on every page, "
                                         "submit it, and tell me the score.") or "Stopped.")
                return
            if task is not PRACTICE and not quick(task) and self.where(task) == "pc":
                self.agent.about, self.agent.rules = notes("about_me.txt", 2500), notes("my_rules.txt", 2000)
                used, result = self.hands, self.hands.work(task)
                self.say(result or "Stopped.")
                return
            self.open_browser()
            if task is PRACTICE:
                self.browser.open_practice()
                self.say(self.agent.run("Do the practice test on this page. Press Start, answer every question on every "
                                        "page, submit it, and tell me the score."))
                return
            fast = quick(task)
            if fast:
                self.browser.use_open_tab(task)
                try:
                    self.show("note", self.browser.do(fast).capitalize())
                except browser.Refused as e:
                    self.say(str(e).capitalize())
                return
            self.browser.use_open_tab(task)
            hints = list(self.hands.hints) if self.hands else []
            self.agent.about, self.agent.rules = notes("about_me.txt", 2500), notes("my_rules.txt", 2000)
            if self.hands:
                self.hands.hints = []
            used, result = self.agent, self.agent.run("\n".join([task] + hints))
            self.say(result)
        except browser.NeedsSetup as e:
            self.show("setup done", "")
            self.show("ai", str(e))
        except agent.ModelProblem as e:
            if self.stop.is_set():
                return
            t = trouble(str(e), "The AI is not working right now. Try again, or close the app and open it again.")
            self.speak(str(t))
            self.show("error", t)
        except Exception as e:
            if self.stop.is_set():
                return
            t = trouble(e, "Something went wrong there. Try it again, or say it a bit differently.")
            self.speak(str(t))
            self.show("error", t)
        finally:
            stay_awake(False)
            if self.number == number or not number:     # else there is a new task already
                was, self.busy = self.busy, False
                if was:
                    self.show("idle", "")
                    if self.talking or self.cfg["converse"]:
                        self.open_ears()
        if used:
            self.last_used = ("pc" if used is self.hands else "web", time.time())
        if used and self.running:
            try:
                for x in used.look_back(result) or []:
                    self.show("log", f"learned: {x}")
            except Exception as e:
                self.show("log", f"looking back: {e!r}"[:300])


def notes(name, most):
    """What the user wrote in a text box in the settings."""
    path = HERE / name
    return path.read_text(encoding="utf-8-sig", errors="replace").strip()[:most] if path.exists() else ""


def load():
    path = HERE / "config.json"
    return {**DEFAULTS, **(json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {})}


def save(cfg, **new):
    path = HERE / "config.json"
    old = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    path.write_text(json.dumps({**old, **new}, indent=2, ensure_ascii=False), encoding="utf-8")
    cfg.update(new)


def pick_browser(cfg):
    """Returns (name, path). Both are empty for the browser that Windows opens links in, whatever that is. It then works in its window
    like a person would. Raises ValueError with a readable reason."""
    if cfg["browser_path"]:                     # for a portable copy
        path = Path(cfg["browser_path"])
        if path.name.lower() not in ("brave.exe", "chrome.exe") or not path.is_file():
            raise ValueError("browser_path in config.json must point to brave.exe or chrome.exe.")
        return cfg["browser"] if cfg["browser"] in browser.BROWSERS else "chromium", str(path)
    found = browser.find_browsers()
    if not found or cfg["browser"] == "default":
        return "", ""
    name = cfg["browser"] if cfg["browser"] in found else next(iter(found))
    return name, found[name]
