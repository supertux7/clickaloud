"""Tiny requests, done at once without the AI: "volume 40", "pause the video", "scroll down a bit", "open Steam". Everything else belongs to the AI, see simple().
read(text) turns the words into steps, or gives None when it is not completely clear. The user's own shortcuts may use all of them."""
import re

import limits
import programs
import screens

UNDO = re.compile(r"(?:undo|take back|reverse|revert)(?: (?:that|it|this|the last (?:thing|one|step|action)|what you (?:just )?did))?|(?:take|put) (?:that|it) back|bring (?:that|it) back")
SITES = {"youtube": "youtube.com", "google": "google.com", "gmail": "mail.google.com", "reddit": "reddit.com", "twitch": "twitch.tv", "netflix": "netflix.com",
         "github": "github.com", "wikipedia": "wikipedia.org", "amazon": "amazon.com", "twitter": "x.com", "instagram": "instagram.com", "facebook": "facebook.com",
         "tiktok": "tiktok.com", "roblox": "roblox.com", "chatgpt": "chatgpt.com", "claude": "claude.ai", "google maps": "maps.google.com", "maps": "maps.google.com",
         "google drive": "drive.google.com", "google docs": "docs.google.com", "ebay": "ebay.com", "stack overflow": "stackoverflow.com", "duckduckgo": "duckduckgo.com",
         "bing": "bing.com", "pinterest": "pinterest.com", "hugging face": "huggingface.co", "disney plus": "disneyplus.com", "hulu": "hulu.com",
         "youtube music": "music.youtube.com", "spotify": "open.spotify.com", "discord": "discord.com/app"}
FOLDERS = {"downloads", "documents", "pictures", "videos", "music", "desktop"}
COUNT = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
         "1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "5th": 5, "top": 1, "ten": 10, "seven": 7, "eight": 8, "nine": 9}
ALSO = {"vs code": "visual studio code", "vscode": "visual studio code", "file explorer": "file explorer", "explorer": "file explorer", "calc": "calculator", "windows settings": "settings",
        "obs": "obs studio", "edge": "microsoft edge", "chrome": "google chrome", "word": "word", "epic games": "epic games launcher", "epic": "epic games launcher"}
BROWSER = r"librewolf|firefox|chromium|chrome|vivaldi|waterfox|brave|edge|opera|zen"
OPEN = r"(?:open(?: up)?|launch|start(?: up)?|pull up|bring up|fire up|load up)"
GO = r"(?:go(?: back)? to|switch(?: back)?(?: over)? to|take me(?: back)? to|show me|change to|jump to)"
THE = r"(?:the |this |that |my |your |our )?"
VIDEO = r"(?:video|clip|movie|episode|stream|youtube video|vid)"
MUSIC = r"(?:music|song|track|spotify|playlist)"
POLITE = re.compile(r"^(?:(?:please|now|then|and|so|ok|okay|hey|um|uh|well|just|also|alright|(?:can|could|would|will) you|go ahead and|i want you to|i need you to|"
                    r"i(?:'d| would) like you to|you can|let's|lets|try to|quickly|quick) )+")
TAIL = re.compile(r"(?: (?:please|now|for me|real quick|quickly|again please|thanks|thank you|right now|then|okay|ok))+$")
# These are complete the moment they are said, so the ears do not have to wait for more.
SURE = {"tab close", "tab new", "tab next", "tab last", "tab again", "tab all", "page back", "page forward", "page reload", "video", "media", "volume", "mute it", "move", "keys", "size", "scroll", "scroll on"}


HEARD = {"opened": "open", "closed": "close", "typed": "type", "clicked": "click", "played": "play", "searched": "search", "started": "start", "launched": "launch", "moved": "move", "paused": "pause",
         "muted": "mute", "unmuted": "unmute", "scrolled": "scroll", "pressed": "press", "maximized": "maximize", "minimized": "minimize", "turned": "turn"}


def heard_wrong(text):
    """The ears often write "opened notepad and typed something" for "open Notepad and type something"."""
    m = re.match(r"\W*(\w+)\b(?! captions?)", text)
    if not m or m[1].lower() not in HEARD:
        return text
    return re.sub(rf"(^\W*|\b(?:and|then) )({'|'.join(HEARD)})\b", lambda q: q[1] + HEARD[q[2].lower()], text, flags=re.I)


def clean(text):
    t = text.lower().replace("\u2019", "'").strip()
    # "stop and just drag it to main": while nothing is running that stop is only a way to begin
    t = re.sub(r"^(?:(?:ok(?:ay)?|no|nope|stop|wait|hey)\b[\s,.!]*(?:and\b|just\b|now\b|then\b|so\b)?[\s,.!]*)+(?=\S+\s+\S)(?!(?:the|this|that|playing|it|my|all|what|scrolling|listening|dictat|thanks)\b)", "", t) if not t.startswith("stop the") else t
    t = re.sub(r"\b(?:just |only |left )*(?:click|press|grab)?(?: and| on)* ?hold(?:ing)?(?: down)?(?: the)?(?: left)?(?: mouse(?: button)?| click| on(?: to)?)*(?: and| then)* (?=drag)", "", t)
    t = re.sub(r"\s+(?:by |while |with )?(?:(?:click|press|hold|grab)\w*(?: and| on)*(?: the| it| down| tab| click| mouse| window)* )+(?:and )?drag\w*.*$", "", t)
    t = re.sub(r"[,;!?\u2026]+(?=\s|$)|\.(?=\s|$)", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" \"'")
    t = POLITE.sub("", t + " ").strip()
    return TAIL.sub("", t).strip()


def number(w):
    return int(w) if w and w.isdigit() else COUNT.get(w or "", 0)


def one(t):
    """One request as (what, value), or None."""
    def m(p):
        return re.fullmatch(p, t)
    # ---- tabs ----
    if m(rf"(?:close|exit|x out|get rid of|kill)(?: out)?(?: of)? (?:the|this|that|my|a|our)? ?(?:current |open |browser )?tab(?: (?:you|i|we) (?:just )?(?:opened|made|are on|am on|'m on)| i'm on| i'm in| you're on| i am on)?"):
        return "tab close", ""
    if r := m(r"(?:close|get rid of) (?:all|every)(?: of)?(?: the| my| those)? (.{2,40}?) tabs?"):
        return ("tab all", r[1]) if r[1] not in ("other", "open", "browser", "of") else None
    if r := m(rf"(?:close|exit|x out|get rid of|kill)(?: out)?(?: of)? {THE}(.{{2,40}}?) tab(?: (?:in|on) (?:the |my )?(?:{BROWSER}|browser))?"):
        return ("tab close", r[1]) if r[1] not in ("other", "last", "first", "next", "previous", "second", "duplicate", "right", "left", "old") and " tab" not in r[1] else None
    if r := m(rf"(?:open )?(?:up )?(?:a |another )?(?:new|empty|fresh|blank) tab (?:in|on) (?:the |my )?({BROWSER})(?: browser| window)?|open (?:a|another) tab (?:in|on) (?:the |my )?({BROWSER})(?: browser| window)?"):
        return "tab new", r[1] or r[2]
    if m(r"(?:open )?(?:up )?(?:a |another )?(?:new|empty|fresh|blank) tab(?: (?:on|in) (?:this|here|(?:the|my|this) (?:browser|window)))?|new tab|open (?:a|another) tab"):
        return "tab new", ""
    if m(r"(?:go to |switch to )?(?:the )?next tab|switch tabs?|change tabs?"):
        return "tab next", ""
    if m(r"(?:go (?:back )?to |switch (?:back )?to )?(?:the )?(?:previous|last|other) tab"):
        return "tab last", ""
    if m(r"(?:reopen|re-open|restore|bring back|open|undo closing|undo close)(?: up)? (?:the |that |my )?(?:last |closed |last closed |recently closed )?tab(?: (?:again|back|(?:i|you) (?:just )?closed))+|"
         r"(?:reopen|re-open|restore|bring back) (?:the |that |my )?(?:last |closed |last closed )?tab|bring (?:the|that) tab back"):
        return "tab again", ""
    if (r := m(r"open(?: up)? (?:a |an |another )(?:new )?([\w ]{3,30}?) (?:tab|page)")) and r[1] in SITES:
        return "open", r[1]
    if r := m(rf"{GO} {THE}(.{{2,40}}?) tab"):
        return "tab go", r[1]
    # ---- which window or screen ----
    if r := m(rf"(?:close|minimi[sz]e|hide|send|put) {THE}([\w .+#-]{{2,30}}?)(?: window)?(?:(?:,? but| and)?(?: still)? (?:keep|leave) (?:it )?(?:open |running |alive |on )*(?:in|on) (?:the |my )?(?:system )?tray| (?:in)?to (?:the |my )?(?:system )?tray)"):
        return "close", r[1]
    if r := m(rf"(?:close|exit|quit)(?: out of| down)? {THE}(?:(.{{2,30}}?) )?(?:windows?|program|app|one|thing)? ?(?:that(?:'s| is) |which is )?(?:on|from|in) (?:the |my )?({screens.SCREEN}|{screens.SIDE})"):
        name = re.sub(r"^(?:current|open|front|top|whole|entire)$|(?:^| )(?:windows?|program|app|one|thing)$|^(?:it|this|that)$", "", r[1] or "").strip()
        return ("close on", f"{name}\n{r[2]}") if not re.search(r"\b(?:all|every|everything|both|tabs?|and|then|but|not)\b", t) else None
    if r := m(r"(?:close|exit|quit) (?:the |my )?((?:far )?(?:left|right|main)) (?:window|one)"):
        return "close on", f"\n{r[1]}"
    if r := m(rf"(?:click|press|tap)(?: on)? {THE}({BROWSER})(?: window| browser)?"):
        return "go window", r[1]
    put, to = r"(?:move|put|drag|send|throw|bring|shift|pull)(?: (?:just|only))?", rf"(?: over| back)? (?:to|on|onto|in) (?:the |my )?({screens.SCREEN}|{screens.SIDE})"
    if r := m(rf"{put} (?:the |this |that |my )?(.{{0,40}}? )?tab(?: only)?{to}"):
        name = (r[1] or "").strip()
        return "move tab", f"{'' if name in ('current', 'one', 'open') else name}\n{r[2]}"
    if r := m(rf"{put} (?:the )?(?:whole |entire )?(?:window|one|thing) (?:on|from) (?:the )?({screens.SCREEN}|{screens.SIDE}){to}|{put} (?:the )?((?:far )?(?:left|right|main)) (?:window|one){to}"):
        return "move", f"@{r[1] or r[3]}\n{r[2] or r[4]}"
    if r := m(rf"{put} (it|this|that|them)(?: ?window)?{to}"):
        return "move", f"{'~it' if 'window' not in t.split(' to ')[0] else ''}\n{r[2]}"
    if r := m(rf"{put} {THE}(?:whole |entire )?(.{{0,40}}?)(?: ?window)?{to}"):
        name = "" if r[1].strip() in ("", "current", "open", "program", "app") else r[1].strip()
        return ("move", f"{name}\n{r[2]}") if not re.search(r"\b(?:tabs?|files?|folder|mouse|cursor|icons?|taskbar|slider|text|video|picture|and|then)\b", name) else None
    if r := m(rf"{OPEN} {THE}(.{{2,40}}?) (?:on|in|at) (?:the |my )?({screens.SCREEN})"):
        return "open on", f"{r[1]}\n{r[2]}"
    if r := m(rf"{OPEN} {THE}(.{{2,40}}?) (?:in|on) (?:the |my )?(other |second )?(?:(?:{BROWSER}) )?(?:browser )?window(?: (?:with|that has|which has|where) (?:the |my )?(.+?)(?: tabs?)?(?: is)?(?: open| in it| on it)?)?"):
        return ("open in", f"{r[1]}\n{'other' if r[2] else ''}\n{r[3] or ''}") if r[2] or r[3] else None
    # ---- the page ----
    if m(r"(?:go )?back(?: (?:a|one) page| to the (?:last|previous) page)?|previous page"):
        return "page back", ""
    if m(r"(?:go )?forward(?: (?:a|one) page)?"):
        return "page forward", ""
    if m(rf"(?:refresh|reload)(?: {THE}(?:page|tab|site|website|browser))?"):
        return "page reload", ""
    # ---- scrolling ----
    if r := m(r"(?:keep scrolling|scroll slowly|auto ?scroll|keep going)(?: (down|up))?(?: slowly)?(?: (?:until|till) i (?:say|tell you to) stop)?|scroll (down|up) (?:slowly|(?:until|till) i (?:say|tell you to) stop)"):
        return "scroll on", ("up" if "up" in (r[1], r[2]) else "down") + (" slow" if "slow" in t else "")
    if r := m(r"(?:scroll|go|jump)(?: all the way| back)*(?: (?:up|down))?(?: all the way)? (?:to )?the (?:very )?(top|bottom|end|start|beginning)(?: of (?:the|this) (?:page|list|window))?"):
        return "scroll", ("up" if r[1] in ("top", "start", "beginning") else "down") + " 99"
    if r := m(r"scroll all the way (up|down)|scroll (up|down) all the way"):
        return "scroll", f"{r[1] or r[2]} 99"
    if r := m(r"scroll (?:down |up )?(?:until you (?:see|find)|to|till you see) (?:the )?(.{3,60})"):
        return "scroll to", r[1]
    if r := m(r"(?:keep )?scroll(?:ing)?(?: (?:it|the page|this))?(?: (down|up))?(?: (a bit|a little|a little bit|a tiny bit|slightly|some|more|some more|a bit more|a little more|further|a lot|a lot more|again|(\w+) (?:times|pages?|screens?)))?|page (down|up)"):
        n = number(r[3]) if r[3] else 0
        if r[3] and not n:
            return None
        way, how = r[1] or r[4] or "down", r[2] or ""
        return "scroll", f"{way} " + (str(min(n, 30)) if n else "0.3" if re.search(r"bit|little|slight", how) else "3" if "lot" in how else "1")
    # ---- videos and music ----
    if m(rf"(?:un ?pause|resume|continue)(?: (?:playing )?{THE}(?:{VIDEO}|it))?|play(?: (?:it|this|that|{THE}{VIDEO}(?: (?:(?:that's|that is|which is|i have|right there) )?(?:up |open |right )*(?:on|in) (?:the|my) (?:screen|page|browser|tab))?(?: that's (?:open|up))?))?|(?:hit|press|click)(?: on)? (?:the )?play(?: button)?|start (?:the|this|that) {VIDEO}"):
        return "video", "play"
    if m(rf"(?:pause|stop)(?: playing)? (?:{THE}{VIDEO}|it)|pause|(?:hit|press|click)(?: on)? (?:the )?pause(?: button)?|stop playing") and t != "stop it":
        return "video", "pause"
    if r := m(rf"(?:play|open|click(?: on)?|watch|put on|start) (?:the )?(\w+) {VIDEO}(?: (?:on|in) (?:the|this|my) (?:screen|page|list|browser|tab))?"):
        return ("video", str(number(r[1]))) if number(r[1]) else ("video", "play") if r[1] in ("a", "any", "some") else None
    if m(rf"(un)?mute {THE}{VIDEO}"):
        return "video", "unmute" if t.startswith("un") else "mute"
    if m(r"(?:(?:click|press|hit)(?: on)? )(?:the )?live(?: button)?|(?:go|jump|skip|get|catch up)(?: back| ahead)?(?: to)? (?:the )?live(?: (?:broadcast|stream|part|button))?"):
        return "video", "live"
    if r := m(r"(un ?)?mute (?:it|this|that)"):
        return "mute it", "unmute" if r[1] else "mute"
    if m(rf"skip(?: {THE}(?:ads?|commercial|advertisement))?|(?:hit|press|click)(?: on)? (?:the )?skip(?: ads?)?(?: button)?"):
        return "video", "skip"
    if m(rf"(?:next|skip (?:this|to the next)|play the next|go to the next) {VIDEO}"):
        return "video", "next"
    if m(rf"(?:make (?:it|{THE}{VIDEO}) |go |put (?:it|{THE}{VIDEO}) (?:in|on) )?full ?screen(?: (?:it|{THE}{VIDEO}))?(?: mode)?"):
        return "video", "full screen"
    if m(r"(?:exit|leave|get out of|close|stop|end) full ?screen(?: mode)?"):
        return "keys", "escape"
    if m(rf"(?:pause|stop|play|resume|unpause) {THE}{MUSIC}"):
        return "media", "playpause"
    if m(rf"(?:play |go to )?(?:the )?next {MUSIC}|skip (?:the |this |that )?{MUSIC}"):
        return "media", "nexttrack"
    if m(rf"(?:play |go to |go back to )?(?:the )?(?:previous|last) {MUSIC}"):
        return "media", "previoustrack"
    # ---- sound ----
    if r := m(r"(?:set |turn |put |change )?(?:the |my )?(?:volume|sound)(?: up| down)?(?: (?:to|at))? (\d{1,3})(?: ?%| percent)?|(?:turn|set) it (?:up|down)? ?to (\d{1,3})(?: ?%| percent)?"):
        return "volume", r[1] or r[2]
    if m(rf"mute(?: (?:it|{THE}(?:sound|volume|pc|computer|audio)|everything))?"):
        return "volume", "mute"
    if m(rf"un ?mute(?: (?:it|{THE}(?:sound|volume|pc|computer|audio)|everything))?"):
        return "volume", "unmute"
    if m(r"(?:turn (?:the |my )?(?:volume|sound|it) up|turn up (?:the |my )?(?:volume|sound)|volume up|louder|make it louder)(?: (?:a bit|a little|more|a lot))?"):
        return "volume", "+30" if "lot" in t else "+10"
    if m(r"(?:turn (?:the |my )?(?:volume|sound|it) down|turn down (?:the |my )?(?:volume|sound)|volume down|quieter|make it quieter)(?: (?:a bit|a little|more|a lot))?"):
        return "volume", "-30" if "lot" in t else "-10"
    # ---- windows ----
    if r := m(rf"(maximi[sz]e|minimi[sz]e|restore|make)(?: {THE}(.{{2,30}}?))?(?: (?:window|browser window|full size|bigger))?"):
        name = r[2] or ""
        name = "" if name in ("window", "it", "this", "that", "program", "app") else name
        name = "~it" if re.search(r"\b(?:it|that)\b", t) and not name else name
        if r[1] == "make" or name in ("everything", "all windows", "all"):
            return ("keys", "win+d") if r[1].startswith("minimi") else None
        return "size", ("maximize" if r[1][:2] == "ma" else "minimize" if r[1][:2] == "mi" else "restore") + " " + name
    if m(r"(?:show|go to) (?:me )?(?:the |my )?desktop|(?:minimi[sz]e|hide) (?:everything|all(?: the| my)?(?: open)? windows)"):
        return "keys", "win+d"
    if m(r"zoom in(?: (?:a bit|a little|more))?"):
        return "keys", "ctrl+plus"
    if m(r"zoom out(?: (?:a bit|a little|more))?"):
        return "keys", "ctrl+minus"
    if m(r"(?:reset (?:the )?zoom|normal zoom|zoom (?:back )?to normal)"):
        return "keys", "ctrl+0"
    if r := m(r"(?:press|hit) (?:the )?(escape|space|space ?bar|tab|f5|f11|page up|page down|home|end|up arrow|down arrow|left arrow|right arrow)(?: key| button)?"):
        return "keys", r[1].replace(" arrow", "").replace("space bar", "space").replace("spacebar", "space").replace(" ", "")
    if m(r"(?:take|make|get|grab)(?: me)? a screen ?shot(?: of (?:the|my|this) (?:screen|window))?|screen ?shot"):
        return "screenshot", ""
    if m(r"(?:close|dismiss|get rid of|exit|skip|x out|hide|clear)(?: out)?(?: of)? (?:the|this|that|these|those) (?:\w+ )?(?:pop ?-?ups?|dialog(?: box)?|message|notification|banner|tour|overlay|cookie (?:banner|notice|message))(?: window)?"):
        return "popup", ""
    if m(r"(?:close|exit|quit|shut)(?: out of| down)? (?:it|that|that window|that program|that app|that game)(?: again| now)?"):
        return "close it", ""
    if m(r"(?:close|exit|quit|shut)(?: out of| down)? (?:this|the window|this window|this program|this app|the (?:current|front) window)"):
        return "close this", ""
    if r := m(r"close the window \"(.+?)\"?"):
        return "close window", r[1]
    if r := m(r"(?:re-?open|bring back|open back up|restore) (?:the |my |that )?(.{2,60}?)(?: (?:again|back up|you (?:just )?closed|i (?:just )?closed))*|open (?:the |my |that )?(.{2,60}?) (?:you|i) (?:just )?closed(?: again)?"):
        name = r[1] or r[2]
        return "bring back", "" if name in ("it", "that", "last one", "last thing", "window", "program") else name
    if r := m(rf"(?:close|exit|quit)(?: out of| down)? {THE}([\w .+#-]{{2,30}}?)(?: (?:window|app|program|application))?"):
        return "close", r[1]
    # ---- searching and opening ----
    if r := m(r"(?:search|look)(?: on| in)? youtube for (.+)|(?:search for|search|look up|find) (.+?) (?:on|in) youtube"):
        return "youtube", r[1] or r[2]
    if r := m(r"google (?!chrome|docs|drive|maps)(.{2,})|(?:search|look on) (?:the )?(?:web|internet|google|online) for (.+)|(?:search for|search|look up) (.+?) (?:on|in|with) (?:the )?(?:web|internet|google|online)"):
        return "search", r[1] or r[2] or r[3]
    if r := m(rf"{GO} {THE}(.{{2,50}})"):
        return "go", r[1]
    if r := m(rf"{OPEN} {THE}(.{{2,60}})"):
        return "open", r[1]
    if r := m(r"visit (\S+\.\S+)"):
        return "open", r[1]
    return None


def help_text(wake):
    """What it can do, in a few lines."""
    return f"""Say "{wake}" and then what you want, or just type it. For example:
- **Programs and games:** open Minecraft, close Steam, maximize Notepad
- **Browser:** new tab, close the YouTube tab, search for cat videos, play the second video, scroll to the comments
- **Files:** open my downloads, make a folder called School, find my resume
- **Windows:** volume 40, dark mode, take a screenshot, what's my IP address
- **Longer jobs:** do this quiz, write a poem in Notepad, sort my desktop into folders
- **Talking:** "let's talk" and I keep listening, "start dictation" and I type what you say
- **Made a mistake?** undo that, or stop

If something can mean different things, I ask. "remember that..." and "make a shortcut called..." work too."""


EVERY = re.compile(r"^(?P<do>.{4,220}?)[\s.,;:]+(?:and )?(?:please )?(?:always )?(?:remember|save|keep|store) (?:that|this|it)(?: (?:in|to|into) (?:your |the |my )?(?:memor(?:y|ies)|mind))?"
                   r"(?:[, ]+(?:for |and do (?:that|it|this) )?(?:every ?time|whenever|when|each time|always when|if) i (?:say|ask(?: you)?(?: to)?|tell you to|type) [\"']?(?P<name>.{3,60}?)[\"']?)?[.! ]*$", re.I | re.S)


def to_keep(text):
    """"close Discord but keep it in the tray. remember that for every time I say close Discord" -> (what to do now, the words it belongs to). None if nothing is to be kept."""
    m = EVERY.match(text.strip())
    return (m["do"].strip(" ,;"), (m["name"] or "").strip(" .\"'")) if m and (m["name"] or re.search(r"\bmemor", text, re.I)) else None


def typed(text):
    """"type hello there" gives the words as they were said. Not for "type my name" or "type a poem", that is for the AI."""
    r = re.match(r"\W*(?:(?:please|now|then|and|can you|just)\s+)*(?:type|type out)\s*[:,]?\s+(.+)$", text.strip(), re.I | re.S)
    if not r or re.match(r"(a|an|some|something|anything|my|the|it|this|that|in|into|out|what|your|whatever|random|\d+)\b", r[1], re.I) or re.search(r"\b(in|into|on) (the|my|a|notepad|word|discord)\b", r[1], re.I):
        return None
    words = r[1].strip()
    return words[:-1] if words.endswith(".") and len(re.findall(r"[.!?]", words)) == 1 and len(words.split()) < 7 else words


def read(text):
    """[(what, value)] or None."""
    words = typed(text)
    if words:
        return [("type", words)]
    t = clean(text)
    if not t or len(t) > 260:
        return None
    whole = one(t)
    if whole and whole[0] in ("close", "move", "move tab", "close window") and ("tray" in t or whole[0] != "close"):
        return [whole]
    if whole and whole[0] in ("search", "youtube", "scroll to"):       # "google cats and dogs" is one thing
        return [whole] if not re.search(r"\band (?:open|click|play|find|tell|then)\b", t) else None
    if whole and not re.search(r"\b(?:and|then)\b", t):
        return [whole] if fine(whole) else None
    out, verb = [], ""
    for part in re.split(r"\s*(?:,|\band then\b|\bthen\b|\band also\b|\band\b)\s*", re.sub(r"\s+", " ", re.sub(r"[,;](?=\s)", " and ", text.lower().replace("\u2019", "'")))):
        part = clean(part)
        if not part:
            continue
        step = one(part) or (one(f"{verb} {part}") if verb else None)
        if not step or not fine(step):
            return None
        if step[0] == "go":
            step = ("open", step[1])
        verb = {"open": "open", "close": "close"}.get(step[0], "")
        out.append(step)
    if len(out) > 1 and any(x[0] in ("search", "youtube", "scroll to", "scroll on") for x in out[:-1]):
        return None                             # the next step then depends on what comes up
    out = [x for i, x in enumerate(out) if not (x[0] == "tab new" and i + 1 < len(out) and out[i + 1][0] in ("open", "search", "youtube"))]     # those open one anyway
    return out if 0 < len(out) <= 12 else None


def fine(step):
    """Is the name really only a name, or is there more to it?"""
    what, value = step
    if what == "open" and value[:1] == '"':
        return True
    if what in ("open", "go") and re.fullmatch(rf"(?:{'|'.join(FOLDERS)}) folder", value):
        return True
    if what == "tab close" and re.fullmatch(r"blank|empty|new|unused", value):
        return True
    if what in ("open", "go", "close", "tab go", "tab close"):
        value = value.replace("file explorer", "explorer")
        return not re.search(r"\b(?:it|this|that|them|one|ones|something|file|folder|newest|latest|last|first|second|other|every|all|start menu|terminal|cmd|powershell|command|named|called|"
                             r"which|where|who|if|when|video|link|page with|results?|settings? for|my own|new|bookmarks?|two|three|four|five|\d+ (?:new|tabs?))\b|\bfrom\b|\bto\b|\bfor\b", value)
    return True


# One of these alone can only mean one thing. Closing, moving and everything with a name that has to be found is for the AI, because it can look.
CERTAIN = {"tab new", "tab next", "tab last", "tab again", "page back", "page forward", "page reload", "scroll", "scroll on", "video", "media", "volume", "mute it", "keys", "screenshot", "open", "close window"}


def simple(steps):
    """Is this so small and clear that the AI is not needed?"""
    return bool(steps) and len(steps) == 1 and steps[0][0] in CERTAIN and not (steps[0][0] == "video" and steps[0][1].isdigit())


def hint(steps):
    """What it understood, for the AI to use or not. Only where the AI often takes a detour."""
    out = []
    for what, value in steps[:4]:
        x = value.split("\n")
        if what == "move tab":
            out.append(f"move_tab {x[1]} {x[0]}".strip())
        elif what == "tab close":
            out.append(f"close_tab {value}".strip())
        elif what == "open on" and x[0]:
            out.append(f"open {x[0]}, then move {x[1]}")
        elif what == "scroll to":
            out.append(f"scroll_to {value}")
        elif what == "youtube":
            from urllib.parse import quote_plus
            out.append(f"open https://www.youtube.com/results?search_query={quote_plus(value)}")
        elif what == "bring back":
            out.append("open it again with its address or path from the list of what was closed lately")
    return "; ".join(out)


def sure(text):
    """Can this be done before the user is really done talking?"""
    steps = read(text)
    return simple(steps) and steps[0][0] in SURE and not (steps[0][0] in ("scroll", "size", "volume") and re.search(r"\b(?:to|the)$", clean(text)))


# ---- doing it ----
def window_name(x):
    """A window with a name people know: "This PC" alone says little."""
    return (x["title"] + (" (File Explorer)" if x["app"] == "explorer" and "explorer" not in x["title"].lower() else "")).replace("|", "/")[:80]


def proper(name):
    """youtube -> YouTube"""
    return {x.lower(): x for x in ("YouTube", "GitHub", "ChatGPT", "TikTok", "DuckDuckGo", "eBay", "PayPal", "LinkedIn", "Stack Overflow", "YouTube Music", "Hugging Face", "Google Maps", "Google Drive",
                                   "Google Docs", "Disney Plus")}.get(name.lower()) or name[:1].upper() + name[1:]


def exact_app(pc, name):
    """The program, only if there is no doubt."""
    mine = programs.picked(name, pc.menu)
    if mine:
        return mine
    want = " ".join(re.findall(r"[a-z0-9+#]+", name.lower()))
    want = ALSO.get(want, want)
    names = [(" ".join(re.findall(r"[a-z0-9+#]+", title.lower())), title, app) for title, app in pc.menu]
    hit = next((x for x in names if x[0] == want or x[0].replace(" ", "") == want.replace(" ", "")), None)
    if not hit and len(want) > 2:               # "vmware" is VMware Workstation Pro, if that is the only one
        more = [x for x in names if re.match(rf"{re.escape(want)}\b", x[0]) and not re.search(r"uninstall|help|readme|website|documentation|manual|updater|private browsing|safe mode", x[0])]
        hit = min(more, key=lambda x: len(x[0])) if len({x[0] for x in more}) == 1 else None
    return (hit[1], hit[2]) if hit else programs.other(name, pc.menu)


def plan(pc, what, value):
    """Looks up what open would start, before anything is done. None if it is not clear."""
    name, browser = value.strip(), ""
    m = re.fullmatch(rf"(.+?) (?:in|on|with|using) (?:the |my )?(?:microsoft )?({BROWSER})(?: browser)?", name)
    if m:
        name, browser = m[1], m[2]
    web = re.search(r" (?:website|site|web ?page|homepage)$", name)
    m = re.fullmatch(r"\"(.+?)\"?", name)          # the exact name, after the user was asked
    if m:
        app = programs.exact(m[1], pc.menu)
        return (("app", app, ""), "", app[0]) if app and not limits.closed(app[0]) else None
    name = re.sub(r"^(?:the |a |my )|(?: (?:website|site|web ?page|app|program|application|game|browser|folder|homepage))+$", "", name).strip()
    if browser:
        if name in ("new tab", "tab", "window", "new window"):
            return None
    elif not web and (app := exact_app(pc, name)):
        if limits.closed(app[0]):
            return None
        return ("app", app, ""), "", app[0]
    if name in FOLDERS and not browser:
        return pc.plan_open(name.capitalize()), "", name.capitalize()
    site = SITES.get(name) or SITES.get(name.replace(" ", "")) or (name.replace(" dot ", ".") if re.fullmatch(r"[\w-]+(?:\.[\w-]+)*(?:\.| dot )[a-z]{2,12}(?:/\S*)?", name) and pc.is_site(name.replace(" dot ", ".")) else "")
    if site:                                    # money sites and closed places are refused in there
        return pc.plan_open("https://" + site), browser, name if name in SITES else site
    return None


def run(hands, pc, steps):
    """Does the steps. Returns what to say, or None if the AI should do it instead, but only before anything was done."""
    plans, said = {}, []
    for i, (what, value) in enumerate(steps):
        if what in ("open", "go", "open on", "open in"):       # looked up before anything is done
            if what == "go":
                continue
            try:
                plans[i] = plan(pc, "open", value.split("\n")[0])
            except Exception as e:              # off limits, or not there. The AI tells the user why
                hands.log(f"hands: {what} {value}: {e}")
                return None
            if not plans[i] or plans[i][0][2]:
                return None
    for i, (what, value) in enumerate(steps):
        hands.check()
        try:
            done = do(hands, pc, what, value, plans.get(i))
        except hands.Stop:
            raise
        except Exception as e:                  # no such tab, no video, a program that did something odd
            hands.check()
            hands.log(f"hands: not that easy, {what} {value}: {e}")
            done = None
        if done is None:
            if said:
                hands.half = "Already done of this: " + ", ".join(said) + "."
            return None
        said.append(done[0].upper() + done[1:])
    return ". ".join(x.rstrip(".") for x in said) + "."


def close_tab(hands, pc, name, every):
    """Closes exactly the tab that is meant. If that is not clear, the user picks. It never guesses."""
    if not name or every:
        return pc.close_tab(name, every)
    try:
        return pc.close_tab(name)
    except hands.Stop:
        raise
    except Exception as e:
        names, why = getattr(e, "names", None), str(e)
        if not names and "no tab called" not in why:
            raise
    if not names:
        pc.use_front()
        if not pc.in_browser():
            pc.use_front(__import__("knows").BROWSER)
        names = [x[2] for x in pc.tabs()] if pc.in_browser() else []
        ask = f"I don't see anything called \"{name}\". Which tab should I close?"
    else:
        ask = "Which one should I close?"
    hit = hands.pick(ask, names) if names else None
    if not hit:
        return f"I closed nothing, because I don't see \"{name}\"" if "don't see" in ask else "okay, everything stays open"
    try:
        return pc.close_tab(exactly=hit)
    except hands.Stop:
        raise
    except Exception as e:                      # never on to the AI from here
        return f"I could not close it: {str(e)[:120]}"


def do(hands, pc, what, value, ready):
    """One step. None or an exception means the AI has to look at it."""
    import knows
    if what in ("tab close", "tab all", "tab go"):
        if what == "tab go":
            return pc.go_tab(value)
        return close_tab(hands, pc, value, what == "tab all")
    if what.startswith(("tab", "page")):
        pc.use_front(knows.BROWSER)
        if what == "tab new" and value:
            found = [x for x in pc.windows() if x["app"] == value and not x["closed"]]
            if not found:
                return None
            pc.target = found[0]["hwnd"]
        if not pc.in_browser():
            return None
        key, done = {"tab new": ("ctrl+t", "opened a new tab"), "tab next": ("ctrl+tab", "switched the tab"), "tab last": ("ctrl+shift+tab", "switched the tab"),
                     "tab again": ("ctrl+shift+t", "the tab is back"), "page back": ("alt+left", "went back"), "page forward": ("alt+right", "went forward"),
                     "page reload": ("f5", "reloaded the page")}[what]
        pc.key(key)
        back = {"tab new": "ctrl+w", "tab next": "ctrl+shift+tab", "tab last": "ctrl+tab", "tab again": "ctrl+w", "page back": "alt+right", "page forward": "alt+left"}.get(what)
        if back:
            pc.can_undo("it is as before", lambda h=pc.target: pc.shortcut_in(h, back))
        return done
    if what in ("scroll", "scroll on", "scroll to"):
        pc.use_front()
        if not pc.target:
            return None
        if what == "scroll to":
            return pc.scroll_to(value)
        way = 1 if value.startswith("up") else -1
        if what == "scroll on":
            return pc.keep_scrolling(way, "slow" in value)
        return pc.scroll(way, 0, float(value.split()[1]))
    if what == "video":
        pc.use_front(knows.BROWSER)
        return pc.video(value)
    if what == "media":
        pc.key(value)
        return {"playpause": "done", "nexttrack": "next song", "previoustrack": "previous song"}[value]
    if what == "mute it":                       # the video, or the whole PC
        import sound
        if value == "mute" or not sound.volume(None, None)[1]:
            pc.use_front(knows.BROWSER)
            if pc.in_browser():
                try:
                    return pc.video(value)
                except hands.Stop:
                    raise
                except Exception as e:
                    hands.log(f"hands: {value} it: {e}")
        return pc.volume(value)
    if what == "move tab":
        name, where = value.split("\n")
        if not name:
            hands.that(pc)
        return pc.move_tab(where, name)
    if what == "move":
        name, where = value.split("\n")
        if name[:1] == "@":
            pc.target = pc.on_screen(name[1:])
        elif name == "~it":
            hands.that(pc)
        elif name:
            found = pc.open_window(name)
            h = found[0]["hwnd"] if len(found) == 1 else pc.browser_window(name) if not found else None
            if not h:
                return None
            pc.target = h
        else:
            pc.use_front()
        return pc.move(where) if pc.target else None
    if what == "open on":
        name, where = value.split("\n")
        plan_, browser, called = ready
        there = pc.on_screen(where, knows.BROWSER) if plan_[0] == "url" and not browser else None
        out = pc.open(plan_, there) if there else pc.open(plan_)
        hands.opened(plan_, pc)
        if not pc.target or out.startswith("started it"):
            return f"{proper(called)} is starting, but I could not move it yet"
        said = pc.move(where)
        return f"{proper(called)} is open on the {said.split(' the ')[1].replace(' already', '')}"
    if what == "open in":
        name, other, has = value.split("\n")
        h = pc.browser_window(has, bool(other))
        if not h or ready[0][0] != "url":
            return None
        pc.open(ready[0], h)
        hands.opened(ready[0], pc)
        return f"{proper(ready[2])} is open in that window"
    if what == "close on":
        name, where = value.split("\n")
        found = pc.seen_on(where, name)
        if not found:
            return f"I closed nothing, because I don't see {'any window' if not name else name} on that screen"
        if len(found) > 1:
            names = {window_name(x): x for x in found}
            hit = hands.pick("Which one should I close?", list(names))
            if not hit:
                return "okay, everything stays open"
            found = [names[hit]]
        return pc.close_window(found[0]["hwnd"])
    if what == "go window":
        found = pc.open_window(value)
        if not found:
            return None
        import winapi
        pc.target = found[0]["hwnd"]
        winapi.front(pc.target)
        return f"here is {proper(value)}"
    if what == "volume":
        if value[0] in "+-":
            import sound
            now = sound.volume(None, None)[0]
            value = str(max(0, min(100, int(now) + int(value))))
        return pc.volume(value)
    if what == "keys":
        if value != "win+d":
            pc.use_front(knows.BROWSER if value.startswith("ctrl") else ())
            if not pc.target:
                return None
        pc.key(value)
        return {"win+d": "here is the desktop", "ctrl+plus": "zoomed in", "ctrl+minus": "zoomed out", "ctrl+0": "the zoom is normal again"}.get(value, f"pressed {value}")
    if what == "screenshot":
        pc.use_front()
        return pc.screenshot()
    if what == "size":
        how, _, name = value.partition(" ")
        if name == "~it":
            hands.that(pc)
        elif name:
            found = pc.open_window(name)
            if not found:
                return None
            pc.target = found[0]["hwnd"]
        else:
            pc.use_front()
        return pc.size(how) if pc.target else None
    if what == "popup":
        pc.use_front()
        out = pc.popup() if pc.target else ""
        return "it is closed" if out.startswith("pressed \"") else None
    if what == "close it":
        return hands.close_last(pc)
    if what == "close this":
        pc.use_front()
        return pc.close_window(pc.target) if pc.target else None
    if what == "close window":
        same = [x for x in pc.windows() if not x["closed"] and x["title"].lower().rstrip("\u2026").startswith(value.rstrip("\u2026")[:60])]
        return pc.close_window(same[0]["hwnd"]) if len(same) == 1 else None
    if what == "bring back":
        return pc.bring_back(value)
    if what == "close":
        found = pc.open_window(value)
        if len(found) > 1:
            hit = hands.pick("Which window should I close?", [window_name(x) for x in found])
            found = [x for x in found if window_name(x) == hit][:1]
            if not found:
                return "okay, everything stays open"
        if found:
            return pc.close_window(found[0]["hwnd"])
        return close_tab(hands, pc, value, False)      # maybe it is a tab. The AI never gets to guess what to close
    if what == "go":                            # an open tab, an open window, or else open it
        try:
            return pc.go_tab(value)
        except hands.Stop:
            raise
        except Exception:
            pass
        found = pc.open_window(value)
        if found:
            import winapi
            pc.target = found[0]["hwnd"]
            if winapi.user32.IsIconic(pc.target):
                winapi.user32.ShowWindowAsync(pc.target, 9)
            winapi.front(pc.target)
            return f"here is {found[0]['title'][:60]}"
        ready = plan(pc, what, value)
        if not ready or ready[0][2]:
            return None
        what = "open"
    if what in ("open", "search", "youtube"):
        from urllib.parse import quote_plus
        browser = ""
        if what == "open":
            ready, browser, name = ready
        else:
            name = f"results for {value}"
            ready = ("url", ("https://www.youtube.com/results?search_query=" if what == "youtube" else hands.cfg["search"]) + quote_plus(value), "")
        if ready[0] == "url" and hands.web_open and not browser:       # the browser window of its own
            hands.outside(hands.web_open, ready[1])
            hands.trace.append(f"open {ready[1]} in the browser")
            return f"{proper(name)} {'are' if name.startswith('results') else 'is'} open"
        if browser:
            pc.use_browser(browser)
        out = pc.open(ready)
        hands.opened(ready[0], pc)
        if out.startswith("started it, but"):
            return f"{name} is starting"
        return f"{proper(name)} {'are' if name.startswith('results') else 'is'} open"
    if what == "type":
        return pc.type_here(value)
    return None
