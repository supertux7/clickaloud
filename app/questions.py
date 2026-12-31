"""Short questions before it starts, when a request can mean different things: which launcher, which music app, what the poem is about.
Decided here in plain code, so it takes no time. What the user picks for a kind of program is remembered, so it asks that only once."""
import difflib, json, re
from pathlib import Path

import instant
import limits
import programs

YOU_PICK = "You pick"
EVERY = "ask every time"                        # stands where else the picked program is
ANY = re.compile(r"(?:you|just) (?:pick|choose|decide)(?: (?:one|for me|something))?|(?:i )?(?:don't|do not|dont) (?:care|mind|know)|doesn't matter|does not matter|whatever|whichever|any(?:thing|one| of them)?|"
                 r"surprise me|up to you|no idea|either(?: one)?|random|something")
DROP = re.compile(r"(?:never ?mind|forget (?:it|about it)|cancel(?: (?:it|that))?|stop|none(?: of (?:them|those|these))?|nothing|don't|no(?: thanks)?|leave it)")
OPEN = r"(?:open(?: up)?|start(?: up)?|launch|run|play|bring up|pull up|go to|load(?: up)?)"
WEB = " in the browser"


class Ask(str):
    """A question with answers to pick from. It is still a normal text for everything that does not know about that."""
    options = ()

    def __new__(cls, text, options=()):
        me = super().__new__(cls, text)
        me.options = tuple(options)
        return me

    def aloud(self):
        """How it is said."""
        known = [x for x in self.options if x != YOU_PICK]
        if not known or len(known) > 5:
            return str(self)
        return f"{self} {', '.join(known[:-1])}{', or ' if len(known) > 2 else ' or ' if len(known) > 1 else ''}{known[-1]}?"


def group(key, label, ask, trigger, names, web=(), generic=""):
    return {"key": key, "label": label, "ask": ask, "trigger": re.compile(trigger, re.I), "names": names, "web": web, "generic": re.compile(generic, re.I) if generic else None}


# Things that several programs can do. names: what may be installed. web: works without a program.
GROUPS = [
    group("minecraft", "the Minecraft launcher", "What should I open for Minecraft?",
          rf"\b{OPEN}\b[^.]*\bminecraft\b(?!\.net|\S*\.\w| (?:website|site|web ?page|videos?|wiki|music|song|trailer|movie|server|folder|mods?|screenshots?|worlds?))", programs.ALSO["minecraft"],
          (), rf"(?:{OPEN}) (?:the (?:game )?|my )?minecraft(?: java(?: edition)?)?(?: launcher| game)?"),
    group("music", "your music app", "Where should I play music?",
          r"\b(?:play|put on|start|turn on|listen to|hear)\b (?:me )?(?:some|a bit of|any|my) (?:music|songs?|tunes|playlists?)\b(?! video)|\bput on music\b|\blisten to music\b|\bopen my music(?: app| player)?\b",
          ["spotify", "apple music", "feishin", "youtube music", "tidal", "deezer", "amazon music", "supersonic", "jellyfin media player", "plexamp", "foobar2000", "musicbee", "winamp", "aimp",
           "qobuz", "soundcloud"], ["YouTube"], rf"(?:{OPEN}) my music(?: app| player)?"),
    group("message", "the app for messages", "In which app should I send it?",
          r"\b(?:send|write|shoot)\b(?: \w+){0,3} (?:message|dm|text)\b|(?:^|\b(?:and|then) )(?:message|text|dm) (?!box|file|document|editor|field|size|color)(?:my |to )?\w+",
          ["discord", "whatsapp", "telegram", "telegram desktop", "slack", "microsoft teams", "signal", "messenger", "element", "phone link"], []),
    group("email", "your email", "Where is your email?",
          r"\b(?:check|open|read|write|send|show|reply|answer|delete|look (?:at|through)|new|unread|do i have)\b[^.]*\b(?:e-?mails?|inbox)\b(?! (?:address|field|box|button))", ["outlook", "outlook (new)", "outlook classic", "thunderbird", "proton mail", "mailbird", "em client", "mail"], ["Gmail", "Outlook"],
          rf"(?:{OPEN}|check|show me|read) (?:my |the )?(?:e-?mails?|inbox)"),
    group("notes", "your notes app", "Which app should I use for notes?",
          r"\b(?:take|make|write|open|add|create|start|jot down)\b (?:a |an |some |my |me a |another )?(?:quick |new |short )?notes?\b(?! ?pad)", ["obsidian", "onenote", "notion", "sticky notes", "joplin", "evernote",
                                                                                                                       "standard notes", "logseq", "simplenote", "notepad"], [], rf"(?:{OPEN}) my notes(?: app)?"),
    group("code", "your code editor", "Which editor should I use for code?",
          r"\b(?:code|coding|programming) (?:editor|program|app)\b|\bmy (?:ide|editor)\b", ["visual studio code", "cursor", "vscodium", "zed", "pycharm", "pycharm community edition", "intellij idea",
                                                                                          "visual studio 2022", "visual studio 2026", "sublime text", "notepad++", "webstorm", "rider", "neovide", "windsurf"], [],
          rf"(?:{OPEN}) (?:my |the |a )?(?:(?:code|coding|programming) (?:editor|program|app)|ide|editor)"),
    group("browser", "your browser", "Which browser do you want?", rf"\b{OPEN} (?:my|the|a) (?:web ?|internet )?browser\b",
          ["librewolf", "firefox", "google chrome", "brave", "chromium", "microsoft edge", "opera", "opera gx", "vivaldi", "zen", "zen browser", "waterfox", "arc"], [],
          rf"(?:{OPEN}) (?:my|the|a) (?:web ?|internet )?browser"),
    group("picture editor", "your picture editor", "Which program should I use for pictures?",
          r"\b(?:edit|crop|resize|rotate|retouch|draw on|cut out)\b[^.]*\b(?:photo|picture|image|pic|logo)s?\b|\b(?:photo|picture|image) (?:editor|editing program)\b",
          ["adobe photoshop", "gimp", "krita", "paint.net", "affinity photo", "affinity photo 2", "affinity", "photopea", "paint", "photos"], [], rf"(?:{OPEN}) (?:my |the |a )?(?:photo|picture|image) editor"),
    group("video editor", "your video editor", "Which program should I use for videos?",
          r"\b(?:edit|cut|trim|render)\b[^.]*\b(?:video|clip|footage)s?\b|\bvideo editor\b", ["davinci resolve", "adobe premiere pro", "capcut", "kdenlive", "shotcut", "clipchamp", "microsoft clipchamp",
                                                                                            "vegas pro", "filmora", "openshot"], [], rf"(?:{OPEN}) (?:my |the |a )?video editor"),
    group("3d", "your 3D program", "Which 3D program should I use?",
          r"\b(?:cad|3d) (?:program|app|software|modell?ing program)\b|\b(?:make|model|design|create)\b[^.]*\b3d (?:model|print|object|part)\b",
          ["autodesk fusion", "autodesk fusion 360", "fusion 360", "fusion", "freecad", "blender", "solidworks", "onshape", "openscad", "sketchup", "plasticity"], ["Tinkercad"],
          rf"(?:{OPEN}) (?:my |the |a )?(?:cad|3d) (?:program|app|software)"),
    group("documents", "the app for documents", "Where should I write it?",
          r"\b(?:write|start|create|make|type(?: up)?)\b (?:me )?(?:a|an|my|the) (?:\w+ ){0,2}(?:essay|letter|report|document|resume|cv|cover letter|article)\b",
          ["word", "libreoffice writer", "onlyoffice", "wps office", "notepad"], ["Google Docs"]),
    group("spreadsheet", "the app for tables", "Where should I make the table?",
          r"\b(?:make|create|start|open)\b (?:me )?(?:a|an|my) (?:\w+ ){0,2}(?:spreadsheet|excel sheet|budget table)\b", ["excel", "libreoffice calc", "onlyoffice"], ["Google Sheets"]),
    group("slides", "the app for presentations", "Where should I make the presentation?",
          r"\b(?:make|create|start)\b (?:me )?(?:a|an|my) (?:\w+ ){0,2}(?:presentation|slide ?show|slide deck|power ?point)\b", ["powerpoint", "libreoffice impress"], ["Google Slides"]),
    group("calendar", "your calendar", "Which calendar do you use?", r"\b(?:check|open|show|add|put|what is|what's|look at)\b[^.]*\bcalendar\b|\b(?:add|make|create) (?:an |a )?(?:appointment|event)\b",
          ["outlook", "outlook (new)", "calendar", "proton calendar", "thunderbird"], ["Google Calendar"], rf"(?:{OPEN}|check|show me) (?:my |the )?calendar"),
    group("record", "the program for recordings", "What should I record with?", r"\brecord(?:ing)?\b[^.]*\b(?:screen|game(?:play)?|clip)\b|\bscreen record", ["obs studio", "sharex", "medal", "nvidia app",
                                                                                                                  "amd software: adrenalin edition", "game bar", "xbox game bar", "snipping tool"], []),
]
BY_KEY = {g["key"]: g for g in GROUPS}
SITE = {"YouTube": "youtube.com", "Gmail": "mail.google.com", "Outlook": "outlook.live.com", "Google Docs": "docs.google.com", "Google Sheets": "sheets.google.com",
        "Google Slides": "slides.google.com", "Google Calendar": "calendar.google.com", "Tinkercad": "tinkercad.com"}
MAKE = r"(?:write|make|create|compose|come up with|give me|tell me)(?: me| us)?"

# Something is missing: (what was said, the question, answers to pick from, how the whole request then sounds). {0} is what was said, {a} the answer.
MISSING = [
    (rf"(?:play|open|start|launch) (?:a|some|any|my) games?|(?:let's|i want to|i wanna) (?:play|game)(?: (?:a game|something))?|play something", "Which game?", "games", "open {a}"),
    (r"(?:play|watch|find|open|show|put on)(?: me)? (?:a|some|any|another) (?:youtube )?(?:videos?|movies?|shows?)(?: on youtube)?|(?:play|watch|put on) something(?: on youtube)?|"
     r"(?:go (?:on|to) youtube|open youtube) and (?:play|watch|find|open|put on) (?:a|some|any) videos?",
     "What kind of video?", ["Something funny", "Gaming", "Music", "Something to learn"], "search YouTube for: {a}. Then play the first video that fits and is not an ad"),
    (r"(?:search|look|google)(?: up)?(?: for)?(?: something)?(?: (?:up|on google|on the web|online))?|do a (?:web |google )?search", "What should I search for?", [], "search the web for {a}"),
    (rf"(?:(?:open|start) (?:notepad|word|a document) and )?{MAKE} (?:a|an|another) (?:\w+ )?(poem|story|essay|song|speech|report|letter|joke|article|paragraph|summary|rap|haiku|script)", "What should it be about?",
     [], "{0} about {a}"),
    (r"(?:send|write)(?: someone| somebody)? (?:a|an) (?:message|dm|text|e-?mail)|(?:message|text|e-?mail) (?:someone|somebody|a friend)", "Who is it for, and what should it say?", [], "{0}. For whom and what it says: {a}"),
    (r"(?:make|create|add)(?: me)? (?:a|another|new)(?: new)? folder(?: (?:on|in) (?:my |the )?\w+)?", "What should the folder be called?", [], "{0} called \"{a}\""),
    (r"(?:make|create)(?: me)? (?:a|another|new)(?: new)? (?:text )?(?:file|document)(?: (?:on|in) (?:my |the )?\w+)?", "What should be in it?", ["Leave it empty"], "{0}. What is in it: {a}"),
    (r"(?:install|download|get)(?: me)? (?:something|a (?:program|game|app)|an app|some (?:apps?|programs?|games?))", "What should I get?", [], "download and install {a}"),
    (r"(?:change|set)(?: up)? (?:my|the) (?:desktop )?(?:wallpaper|background)(?: picture)?", "What should it be?", ["One of my pictures", "A plain color", "Open the settings"], "{0}. The user wants: {a}"),
    (r"(?:set|start|make)(?: me)? (?:a |an )?(?:timer|alarm)", "For how long, or for what time?", ["5 minutes", "10 minutes", "30 minutes", "1 hour"], "{0} for {a}"),
    (r"(?:remind me|set (?:a |me a )?reminder)", "What should I remind you of, and when?", [], "set a reminder in the Windows clock or calendar: {a}"),
    (r"(?:change|set|adjust) (?:the |my )?(?:volume|sound)", "How loud, from 0 to 100?", ["20", "50", "80"], "set the volume to {a}"),
    (r"(?:change|switch) (?:the |my |to )?(?:windows )?(?:theme|colou?r mode|dark mode or light mode)", "Dark or light?", ["Dark", "Light"], "turn on {a} mode in the Windows settings"),
    (r"close (?:everything|all(?: of)?(?: my| the)? (?:windows|programs|apps)|all of (?:it|them))", "Really all of it? Programs with unsaved work will ask you first.", ["Close all of it", "All but my browser"],
     "{0}. The user wants: {a}"),
    (r"(?:clean(?: up)?|tidy(?: up)?|organi[sz]e|sort) (?:up )?(?:my |the )?(?P<where>desktop|downloads?(?: folder)?|documents|pictures|files|pc|computer)(?: up)?", "How should I tidy it up?",
     ["Sort into folders by kind", "Put old files into one folder", "Only tell me what is in there"], "{0}: {a}. Delete nothing"),
    (r"(?:move|rename|copy|delete|remove|open|send|share) (?:a|some|the|my) (?:file|folder|document|picture|photo)s?", "Which one?", [], "{0}. Which one: {a}"),
    (r"(?:uninstall|remove) (?:a|some) (?:programs?|apps?|games?)", "Which one?", [], "uninstall {a}"),
    (r"(?:fix|repair) (?:it|this|my (?:pc|computer)|the problem)|help(?: me)?(?: with something)?|(?:do|try) something|i need help", "What is it about?", [], "{0}. It is about: {a}"),
    (r"(?:translate|summari[sz]e)(?: (?:something|a text))?", "What should I take?", ["What is on the screen", "The page in my browser"], "{0}: {a}"),
    (r"(?:take|do) (?:a|my) (?:quiz|test)", "Which one, and where is it?", ["The one on the screen"], "do the quiz: {a}"),
]
MISSING = [(re.compile(p), q, o, t) for p, q, o, t in MISSING]
NUMBER = {"first": 1, "1st": 1, "one": 1, "second": 2, "2nd": 2, "two": 2, "third": 3, "3rd": 3, "three": 3, "fourth": 4, "4th": 4, "four": 4, "fifth": 5, "5th": 5, "five": 5, "sixth": 6, "six": 6}


def simple(text):
    return " ".join(re.findall(r"[a-z0-9+#.']+", str(text).lower().replace("\u2019", "'"))).strip(". ")


def match(said, options):
    """Which of the answers was meant, or None."""
    t = re.sub(r"^(?:um |uh |the |use |with |in |on |i want |let's use |let's take |take |just |go with |please |my |that one |a )+|(?: please| one| app| program)+$", "", simple(said))
    known = [x for x in options if x != YOU_PICK]
    names = {x: simple(x.replace(WEB, "")) for x in known}
    if not t:
        t = simple(said)
    for x, n in names.items():
        if t in (n, simple(x)):
            return x
    if t in ("last", "last one") and known:
        return known[-1]
    n = int(t) if t.isdigit() else NUMBER.get(re.sub(r"^number ", "", t), 0)
    if 0 < n <= len(known) and t not in names.values():
        return known[n - 1]
    inside = [x for x, n in names.items() if n and (re.search(rf"\b{re.escape(n)}\b", t) or len(t) > 2 and re.search(rf"\b{re.escape(t)}", n))]
    if len(inside) == 1:
        return inside[0]
    if "browser" in t:
        web = [x for x in known if x.endswith(WEB)]
        if len(web) == 1:
            return web[0]
    joined = t.replace(" ", "")
    inside = [x for x, n in names.items() if len(joined) > 3 and joined in re.sub(r"[ .]", "", n)]       # "beam ng" is BeamNG.drive
    if len(inside) == 1:
        return inside[0]
    best = max(names, key=lambda x: difflib.SequenceMatcher(None, joined, names[x].replace(" ", "")).ratio(), default=None)
    return best if best and difflib.SequenceMatcher(None, joined, names[best].replace(" ", "")).ratio() >= 0.7 else None


class Picks:
    """What the user picked, in a small file: {"minecraft": "Prism Launcher"}."""

    def __init__(self, path):
        self.path = path
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.seen = {str(k): list(v) for k, v in (data.pop("_seen", None) or {}).items()}
            self.all = {str(k): str(v) for k, v in data.items()}
        except (OSError, ValueError, AttributeError, TypeError):
            self.all, self.seen = {}, {}
        self.tell()

    def tell(self):
        programs.PICKED = {k: v for k, v in self.all.items() if k in programs.ALSO and v != EVERY}

    def set(self, key, value, seen=()):
        """seen: what there was to pick from. If there is more one day, it asks again."""
        if value and value != EVERY and self.all.get(key) == EVERY:
            return                              # he wants to be asked every time, so an answer counts only once
        if value:
            self.all[key], self.seen[key] = value, list(seen)
        else:
            self.all.pop(key, None)
            self.seen.pop(key, None)
        self.tell()
        try:
            self.path.write_text(json.dumps({**self.all, "_seen": self.seen}, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    @staticmethod
    def label(key):
        return BY_KEY[key]["label"] if key in BY_KEY else f"\"{key[5:]}\"" if key.startswith("open ") else key


def always_ask(text):
    """"When I say open Minecraft always ask", "ask which Minecraft every time I say open". Gives "minecraft", or ''."""
    t = re.sub(r"[\"'\u201c\u201d`]", "", str(text).lower().replace("\u2019", "'"))
    t = re.sub(r"\bevery ?time\b|\beach time\b", "whenever", " ".join(re.sub(r"[,.!?:;]+(?=\s|$)", " ", t).split()))
    t = re.sub(r"^(?:(?:please|can you|could you|no|ok|okay|and|remember(?: that| to)?) )+", "", t)
    if not re.search(r"\bask\b", t) or re.search(r"\b(?:don't|dont|do not|never|stop|not) ask\b", t):
        return ""
    says = r"(?:i|the user) (?:says?|types?|asks?(?: you)?(?: to)?|tells? you to|wants?(?: you)? to|opens?)"
    m = re.match(rf"(?:when(?:ever)?|if) {says} (?:to )?(?:(?:open(?: up)?|start|launch|play|run) )?(.{{2,30}}?) (?:then |please |you should |you )*(?:always )?ask\b", t) or \
        re.search(rf"\bask\b(?: me| the user)?(?: about| for)?(?: (?:which|what)(?: (?:one|version|kind|type)(?: of)?)?)? (?!(?:to|me|when|whenever|if)\b)([a-z0-9][\w .+-]{{1,30}}?)(?: (?:i mean|to open|i want|it is|version|launcher|app|program|one))* (?:always|whenever|when)\b", t) or \
        re.search(rf"\bask\b.*\b(?:whenever|when|if) {says} (?:to )?(?:(?:open(?: up)?|start|launch|play|run) )?(.{{2,30}})$", t) or \
        re.match(r"always ask(?: me)? (?:which|what|about|for)(?: one)?(?: of)? (.{2,30}?)(?: (?:to open|i mean|i want|version|launcher))*$", t)
    name = re.sub(r"^(?:the |my |me |which |what |open |start )+| (?:please|again|first|to open)$", "", m[1]).strip() if m else ""
    return "" if name in ("", "it", "that", "me", "one", "first", "before", "question", "questions", "you", "something", "open") else name


def set_always(name, picks, menu):
    """From now on it asks each time. Returns what to say, or None if there is nothing to pick from."""
    g = kind_of(name)
    key, options = (g["key"], there(g, menu)) if g else (f"open {programs.plain(name)}", related(name, menu))
    if len(options) < 2:
        return None
    picks.set(key, EVERY, options)
    return f"Okay, I'll ask every time: {', '.join(options[:-1])} or {options[-1]}."


def nickname(text, menu):
    """""Minecraft" from the start menu is legacy Minecraft": (the program, what he calls it), or None."""
    t = re.sub(r"[\"\u201c\u201d]", "", " ".join(text.split())).strip(" .!'")
    m = re.fullmatch(r"(?:no,? |ok(?:ay)?,? |the |so )*(.{2,40}?)(?:,? (?:the one )?(?:from|in|on) the start menu)? (?:is|=|means) (?:called |what i call |really |actually |just )?(?:the |my )?(.{3,40})", t, re.I)
    if not m:
        return None
    a, b = programs.exact(m[1], menu), programs.exact(m[2], menu)
    if bool(a) == bool(b):
        return None
    hit, name = (a[0], m[2]) if a else (b[0], m[1])
    # only a name for it, not "Discord is slow": it shares a word with the program, or he says "means"
    if not set(programs.plain(name).split()) & set(programs.plain(hit).split()) and not re.search(r" (?:means|=|is called|is what i call) ", f" {t} ", re.I) or len(name.split()) > 4:
        return None
    if re.search(r"\b(?:not|open|closed|running|broken|slow|bad|good|better|cool|fun|the best|installed|in|on|too|so|very|still|already|gone|missing|loading|frozen)\b", name, re.I):
        return None
    return hit, name


def still_good(picks, key, options, menu):
    """What was picked before, if it is still there and nothing new came that the user did not get to see."""
    old = picks.all.get(key)
    if not old or not (old in options or any(n == old for n, _ in menu)):
        return None
    new = set(options) - set(picks.seen.get(key, ())) - {old}
    return None if new else old


def there(g, menu):
    """The programs of this group that are installed, with the names they have on this PC, and what works in the browser."""
    out, have = [], {programs.plain(n).replace(" ", ""): n for n, _ in reversed(menu)}
    for x in [g["key"]] * (g["key"] in g["names"]) + g["names"]:        # one that is really called that comes first
        n = have.get(programs.plain(x).replace(" ", ""))
        if n and n not in out and not limits.closed(n):
            out.append(n)
    return out[:7] + [f"{x}{WEB}" for x in g["web"]]


def named(g, task):
    """Did the user already say with what?"""
    t = f" {simple(task)} "
    every = [programs.plain(x) for x in g["names"]] + [simple(x) for x in g["web"]] + ["browser", "website", "terminal", "powershell", "google drive"]
    return any(x and f" {x} " in t for x in every if x != g["key"] and not (g["key"] == "browser" and x == "browser") and x not in ("mail", "calendar", "photos"))


def kind_of(words, menu=()):
    """The group that somebody means with "my launcher", "music" or "minecraft"."""
    t = simple(words)
    t = re.sub(r"^(?:my |the |which |what )+", "", t)
    for g in GROUPS:
        if t in (g["key"], simple(g["label"]), re.sub(r"^(?:the |your )", "", simple(g["label"]))) or g["key"] in t.split():
            return g
    more = {"launcher": "minecraft", "songs": "music", "messages": "message", "texts": "message", "messaging": "message", "chat": "message", "mail": "email", "emails": "email", "note": "notes", "coding": "code", "editor": "code",
            "pictures": "picture editor", "photos": "picture editor", "images": "picture editor", "videos": "video editor", "cad": "3d", "essays": "documents", "document": "documents",
            "writing": "documents", "tables": "spreadsheet", "spreadsheets": "spreadsheet", "presentations": "slides", "recording": "record"}
    key = next((more[w] for w in t.split() if w in more), None)
    return BY_KEY.get(key)


def change(text, picks, menu):
    """"Use CurseForge for Minecraft", "ask me again about music". Returns what to say, or None if it is about something else."""
    t = instant.clean(text)
    m = re.fullmatch(r"(?:always |from now on )?(?:use|take|open) (.{2,40}?) (?:for|as) (.{2,40}?)(?: (?:from now on|always|by default|again))?", t)
    if m:
        g = kind_of(m[2])
        if g:
            options = there(g, menu)
            hit = match(m[1], options) or next((n for n, _ in menu if programs.plain(n) == programs.plain(m[1])), None)
            if hit and re.fullmatch(r"(?:my |the )?[\w ]{2,24}", m[2]):
                picks.all.pop(g["key"], None)   # also when it was asked every time until now
                picks.set(g["key"], hit, options)
                return f"Okay, {hit} is {g['label']} from now on."
    name = always_ask(text)
    if name:
        said = set_always(name, picks, menu)
        if said:
            return said
    nick = nickname(text, menu)
    if nick:
        picks.set(f"open {programs.plain(nick[1])}", nick[0])
        return f"Got it, \"{nick[1]}\" is {nick[0]}."
    m = re.fullmatch(r"(?:ask me again|ask again|forget|change|reset|forget about)(?: (?:about|for|which|what))?(?: (.{2,50}))", t)
    if m:
        g = kind_of(m[1])
        key = g["key"] if g else next((k for k in picks.all if k.startswith("open ") and k[5:] in m[1]), None)
        if key and key in picks.all:
            old = picks.all[key]
            picks.set(key, None)
            return f"Okay, I forgot that it was {old}. I'll ask you next time." if old != EVERY else "Okay, I won't ask every time any more. Tell me once more, then I remember it."
    return None


def games(menu):
    return [n for n, i in menu if i.startswith(programs.RUN + "steam:")][:6]


SPECIAL = re.compile(r"\b(?:settings?|options|library|page|server|files?|folder|menu|window|tab|tabs|mode|profile|channel|website|site|chat|messages?|documents?|project|level|world|save|mods?|video|music|"
                     r"and|then|with|on|in|from|to|for|about|it|that|this|my own|games|servers|friends|home|search|updates?|news|inbox|calendar|e-?mails?|mail|new|named|called|bar|list|store|download|downloads|account|panel|terminal|cmd|powershell|browser)\b")
SMALL = {"the", "my", "a", "game", "app", "program", "edition", "version", "launcher", "software", "tool", "for", "windows", "microsoft", "player", "studio", "manager", "desktop", "pro", "one"}


def related(name, menu, without=()):
    """Installed programs that share a word with this name, or belong to the same game."""
    words = {x for x in programs.plain(name).split() if len(x) > 2 and x not in SMALL}
    out = [n for n, _ in menu if words & set(programs.plain(programs.spaced(n)).split()) and not programs.NOT.search(n) and not re.search(r"help|readme|website|documentation|manual", n, re.I)]
    out.sort(key=lambda n: (len(n), n))
    for g in GROUPS:
        if g["key"] in words:
            out += there(g, menu)
    return [x for x in dict.fromkeys(out) if x not in without and not limits.closed(x)][:6]


def unknown(name, menu):
    """Is this a name that nothing on this PC clearly has?"""
    if SPECIAL.search(name) or re.search(r"\w\.\w", name) or len(name.split()) > 5:
        return False
    if name in instant.SITES or name.replace(" ", "") in instant.SITES or name in instant.FOLDERS or instant.exact_app(type("Menu", (), {"menu": menu}), name):
        return False
    said = programs.plain(name).split()
    for n, _ in menu:                           # "discord app" is Discord, but "legacy minecraft" is not just Minecraft
        have = programs.plain(n).split()
        if have and set(have) <= set(said) and len(said) > len(have):
            if set(said) - set(have) <= SMALL:
                return False
            return True
    t = programs.plain(name).replace(" ", "")
    return not any(difflib.SequenceMatcher(None, t, programs.plain(n).replace(" ", "")).ratio() >= 0.8 for n, _ in menu)


def not_these(text, menu):
    """("open minecraft", [Prism Launcher]) for "open minecraft, not prism launcher"."""
    m = re.search(r"[\s,.;(]*\b(?:but )?(?:not|except|instead of|other than|without|don'?t use|do not use)(?: (?:the|in|with|from|using|for))? ([\w .+-]{3,40}?)\)?\W*$", text, re.I)
    if not m:
        return text, []
    said = programs.plain(m[1])
    hit = [n for n, _ in menu if programs.plain(n) == said] or [n for n, _ in menu if re.match(rf"{re.escape(said)}\b", programs.plain(n))]
    return (text[:m.start()], hit) if hit else (text, [])


PARTS = re.compile(r"\b(?:device manager|disk management|registry(?: editor)?|control panel|task manager|services|event viewer|camera|calculator|clock|snipping tool|run dialog|start menu|taskbar|action center|"
                   r"group policy|system information|resource monitor|this pc|recycle bin|explorer|bios|store|sound mixer|volume mixer)\b")


def meant_by(said, menu):
    """The programs behind an answer like "i meant minecraft lce" or "it's just minecraft in the start menu"."""
    t = re.sub(r"^(?:(?:no|well|um|uh|oh|ah|i|you|it'?s|its|it is|that'?s|meant?|mean|just|only|called|named|really|a|an|the|my|program|app|game|thing)\b\s*)+", "", instant.clean(said))
    t = re.sub(r"\s*(?:(?:in|on|from) (?:the |my )?start menu|(?:the )?(?:program|app|game))$", "", t).strip()
    hit = programs.exact(t, menu) if t else None
    return ([hit[0]], t) if hit else (related(t, menu) if t else [], t)


def not_there(name, menu, windows):
    """Nothing here is called that and nothing sounds like it."""
    if PARTS.search(name) or len(name.split()) > 3 or not re.search(r"[a-z]{2}", name):
        return False
    try:
        home = Path.home()
        for base in (home / "Desktop", home, home / "Documents", home / "Downloads"):
            if any(x.name.lower() == name or x.stem.lower() == name for x in base.iterdir()):
                return False
    except OSError:
        pass
    words = programs.plain(name).split()
    return not any(all(x in t.lower() for x in words) for t in (windows("") if windows else []))


def find(task, menu, picks, windows=None, much=1, last=""):
    """The questions for this request: [{key, ask, options, use}]. key: remembered under this name, or ''. use(answer) gives (request, hint)."""
    task, without = not_these(task, menu)
    out, t = [], instant.clean(task)
    # "open "minecraft" from the start menu": exactly that one
    m = re.fullmatch(rf"{OPEN} (?:the |my )?(?:\"([^\"]+)\"|(.+?))(?: (?:game|app|program|shortcut|item|one))?(?: (?:that is |that's |which is )?(?:from|in|on|out of|with) (?:the |my )?start menu)?", t)
    if m and (m[1] or t.endswith("start menu") or without):
        name = m[1] or m[2]
        hit = programs.exact(name, menu)
        if hit and hit[0] not in without:
            g = next((g for g in GROUPS if g["key"] == programs.plain(name)), None)
            return [{"key": g["key"] if g else "", "ask": None, "options": there(g, menu) if g else (), "tell": bool(g), "use": lambda a, n=hit[0]: (f"open \"{n}\"", "")}]
    # "it's a separate item in the start menu", right after it opened the wrong thing
    m = re.fullmatch(r"(?:no |nope |but )*(?:it'?s|its|it is|that'?s|there'?s|there is) (?:a |an |its own )?(?:separate|seperate|different|another|other|own)(?: \w+)?(?: (?:item|one|thing|program|app|game|shortcut))?(?: (?:in|from|on) the start menu)?|"
                     r"(?:no |nope |but )*(?:it'?s|its|it is) (?:in|on) the start menu", t)
    before = re.fullmatch(rf"{OPEN} (?:the |my )?(.{{2,50}})", instant.clean(not_these(last or "", menu)[0]))
    if m and before and much:
        options = related(before[1], menu)
        if options:
            return [which(before[1], options, "Which one is it?")]
    m = re.fullmatch(r"(?:no |nope )*(?:it'?s|its|it is) (?:(?:just|only|really|called|named) )+(.{2,40}?)(?: (?:in|on|from) the start menu)?|(?:i mean|i meant)(?: the)? (.{2,40}?)(?: (?:in|on|from) the start menu)?", t)
    if m and before:
        hit = programs.exact(m[1] or m[2], menu)
        if hit:
            return [{"key": f"open {programs.plain(before[1])}", "ask": None, "options": (), "tell": True, "use": lambda a, n=hit[0]: (f"open \"{n}\"", "")}]
    # "no, legacy minecraft", right after it opened the wrong one
    m = re.fullmatch(r"(?:the |my )?([\w .+-]{3,40})", t)
    if m and before and re.match(r"\W*(?:no|nope|not that(?: one)?|wrong(?: one)?)\b", task, re.I) and not re.match(r"(?:open|close|start|click|play|move|stop|that|this|it|not|you|i|go|undo|the other)\b", m[1]):
        name = programs.plain(m[1])
        old, hit = picks.all.get(f"open {name}"), programs.exact(name, menu)
        one = old if old and programs.exact(old, menu) else hit[0] if hit else ""
        if one:
            return [{"key": "", "ask": None, "options": (), "use": lambda a: (f"open \"{one}\"", "")}]
        options = related(name, menu)
        if options and much:
            return [which(name, options, f"Which one is \"{m[1]}\"?")]
    # a name that nothing here has, like "legacy minecraft": the user knows what it is
    m = re.fullmatch(rf"(?:open(?: up)?|start(?: up)?|launch|run|play) (?:the |my )?(.{{3,50}})", t)
    if m:
        old = picks.all.get(f"open {programs.plain(m[1])}")
        if old == EVERY and len(options := related(m[1], menu, without)) > 1:
            return [which(m[1], options, "Which one do you want?")]
        if old and old not in without and programs.exact(old, menu):
            return [{"key": "", "ask": None, "options": (), "use": lambda a: (f"open \"{old}\"", "")}]
        if much and unknown(m[1], menu):
            options = related(m[1], menu, without)
            if options:
                return [which(m[1], options, f"I don't know \"{m[1]}\". Is it one of these?")]
            if menu and re.match(r"(?:open|start|launch|run)\b", t) and not_there(m[1], menu, windows):
                name = m[1]
                return [{"key": "", "ask": f"I can't find a program called \"{name}\". What is it?", "options": ["It's a website", "Search the web for it"], "free": name,
                         "use": lambda a: (f"open the website {name}", "") if a == "It's a website" else (f"search the web for {name}", "") if a.startswith("Search") else
                         (f"open {name}", f"Asked what \"{name}\" is, the user said: {a[:200]}")}]
    if len(t) > 400 or re.match(r"(?:click|press|type|scroll|select|hover|copy|paste|drag|hit|tap|read|what|who|why|how|when|where|is|are|does|did)\b", t):
        return out
    for g in GROUPS:
        if not g["trigger"].search(t) or named(g, t):
            continue
        options = [x for x in there(g, menu) if x not in without]
        old = still_good(picks, g["key"], options, menu)
        if old and old not in without:
            out.append({"key": "", "ask": None, "options": (), "use": lambda a, g=g, old=old: with_program(task, t, g, old)})
        elif len(options) > 1:
            use = lambda a, g=g: with_program(task, t, g, a)
            out.append({"key": g["key"], "ask": g["ask"] if much or picks.all.get(g["key"]) == EVERY else None, "options": options, "use": use})
        elif len(options) == 1:
            out.append({"key": "", "ask": None, "options": (), "use": lambda a, g=g, one=options[0]: with_program(task, t, g, one)})
        elif g["key"] == "minecraft" and menu and much:
            out.append({"key": "", "ask": "I can't find Minecraft or a launcher for it on this PC. What should I do?", "options": ["Open minecraft.net", "Look for it anyway"],
                        "use": lambda a: ("open minecraft.net", "") if a == "Open minecraft.net" else (task, "")})
        break
    if not much:
        return out
    for pattern, ask, options, form in MISSING:
        if pattern.fullmatch(t):
            options = games(menu) if options == "games" else options
            out.append({"key": "", "ask": ask, "options": options, "missing": True, "use": lambda a, form=form: (form.replace("{0}", t).replace("{a}", a), "")})
            break
    if out:
        return out
    m = re.fullmatch(rf"(?:open|start|launch) (?:the |my )?([\w .+#-]{{3,40}})", t)
    if m and not re.search(r"\b(?:and|then|website|site|folder|tab)\b", m[1]):
        name = programs.plain(m[1])
        same = sorted({n for n, _ in menu if re.match(rf"{re.escape(name)}\b", programs.plain(n)) and not programs.NOT.search(n) and
                       not re.search(r"help|readme|website|documentation|manual|private browsing|safe mode", n, re.I)}, key=lambda n: (len(n), n))
        if len(same) > 1 and not any(programs.plain(n) == name for n in same) and name not in instant.ALSO and name not in instant.FOLDERS and not programs.other(name, menu):
            key, old = f"open {name}", picks.all.get(f"open {name}")
            use = lambda a: (f"open \"{a}\"", "")
            out.append({"key": key, "ask": None if old in same else "Which one do you mean?", "options": same[:7], "use": use} if old not in same else
                       {"key": "", "ask": None, "options": (), "use": lambda a: (f"open \"{old}\"", "")})
    m = re.fullmatch(r"(?:close|quit|exit) (?:the |my )?([\w .+#-]{3,30}?)(?: window)?", t)
    if m and windows and not re.search(r"\b(?:and|tab|tabs|all|every|everything|it|this|that)\b", m[1]):
        titles = [x for x in dict.fromkeys(windows(m[1])) if not limits.closed(x)]
        if len(titles) > 1:
            out.append({"key": "", "ask": "Which window should I close?", "options": titles[:5] + ["All of them"],
                        "use": lambda a: (f"close all {m[1]} windows, one by one" if a == "All of them" else f"close the window \"{a}\"", "")})
    return out


NONE = "None of these"


def which(name, options, ask):
    return {"key": f"open {programs.plain(name)}", "ask": ask, "options": options, "none": True,
            "use": lambda a: (f"open \"{a}\"", "") if a else (f"open {name}", f"The user says it is none of these programs: {', '.join(options)}. Do not open those.")}


def with_program(task, t, g, answer):
    """The request once it is clear with what: a cleaner one, or a hint for the AI."""
    site = answer[:-len(WEB)] if answer.endswith(WEB) else ""
    if g["generic"] and g["generic"].fullmatch(t):
        return f"open {SITE[site]}" if site in SITE else f"open \"{answer}\"", ""
    if site:
        return task, f"Use {SITE.get(site, site)} in the browser for this, that is {g['label']}."
    return task, f"Use the program {answer} for this, that is {g['label']}."


def ask_all(task, menu, picks, ask, windows=None, much=1, log=print, last=""):
    """Asks what has to be asked. ask(Ask) gives the answer or None. Returns (request, hints), or (None, what to say) if the user dropped it."""
    hints = []
    for q in find(task, menu, picks, windows, much, last)[:2]:
        if not q["ask"]:
            answer = q["options"][0] if q["options"] else ""
            if q.get("tell") and q["key"]:      # the user said exactly which one
                name = q["use"](answer)[0][6:-1]
                if picks.all.get(q["key"]) not in (name, EVERY):
                    picks.set(q["key"], name, q["options"])
                    hints.append("!" + name)
        else:
            options = list(q["options"])
            said = ask(Ask(q["ask"], options + [NONE if q.get("none") else YOU_PICK]))
            if said is None:
                return None, ""
            t = instant.clean(said)
            if q.get("none") and (said in (NONE, YOU_PICK) or ANY.fullmatch(t) or re.fullmatch(r"(?:no|none|neither)(?: of (?:them|these|those))?(?: one)?", t)):
                task, hint = q["use"]("")
                hints += [hint] if said != YOU_PICK else []
                continue
            if q.get("free") and said not in options:       # they said what it is, so look for that
                found, name = meant_by(said, menu)
                if len(found) > 1:
                    again = ask(Ask("Which of these is it?", found + [NONE]))
                    if again is None:
                        return None, ""
                    found = [x for x in [match(again, found)] if x]
                if found:
                    picks.set(f"open {programs.plain(q['free'])}", found[0], [])
                    task = f"open \"{found[0]}\""
                    hints.append("!" + found[0])
                    continue
            answer = match(said, options) if options else None
            if not answer and DROP.fullmatch(t):
                return None, "Okay, never mind."
            if not answer and (said == YOU_PICK or ANY.fullmatch(t)):
                if q.get("missing"):
                    task, hint = q["use"](options[0] if options else "something you pick yourself")
                    continue
                answer = options[0]
            elif not answer and q["key"]:       # another program that is installed, or something the AI has to understand
                hit = next((n for n, _ in menu if programs.plain(n) == programs.plain(t)), None)
                if hit:
                    picks.set(q["key"], hit, options)
                    answer = hit
                else:
                    hints.append(f"Asked \"{q['ask']}\", the user said: {said[:200]}")
                    continue
            elif not answer:
                answer = said.strip().rstrip(".")
                if limits.SECRET.search(answer):
                    return None, "That looks like something secret, so I leave that to you."
            elif q["key"]:
                if picks.all.get(q["key"]) != EVERY:
                    picks.set(q["key"], answer, options)
                    hints.append("!" + answer)
            log(f"asked: {q['ask']} -> {answer[:120]}")
        task, hint = q["use"](answer)
        if hint:
            hints.append(hint)
    return task, hints
