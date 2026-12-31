"""What may be closed. Decided here in plain code, never by the AI: only what the user named, and only as many as he said."""
import difflib, re

ASKED = re.compile(r"\b(?:clos(?:e[ds]?|ing)|exit(?:ed)?|quit|shut|kill(?:ed)?|get rid of|x out|terminate)\b(?! captions?)", re.I)
IT = re.compile(r"(?:it|that|this|them|these|those)\b(?=\W*$|\W*(?:in|on|and|but|without|with|now|please|again|too|down|up|out|to|from|for|right|then|don.?t|do|or|real|quick\w*|off|all)\b)", re.I)
MANY = re.compile(r"\b(?:all|every|everything|both|tabs|windows|programs|apps|rest|others)\b", re.I)
NUMBER = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
VERB = re.compile(r"^\W*(?:(?:then|now|also|please)\s+)*(?:open|start|launch|go|play|pause|type|write|search|find|move|put|make|create|click|press|scroll|turn|set|mute|unmute|reopen|tell|show|look|switch|"
                  r"remember|maximi[sz]e|minimi[sz]e|download|leave|keep|don.?t|save|check|read)\b", re.I)
SMALL = {"the", "my", "a", "an", "this", "that", "it", "tab", "tabs", "window", "windows", "page", "program", "app", "game", "please", "now", "just", "only", "one", "browser", "current", "open", "in", "on", "of",
         "with", "from", "for", "out", "down", "up", "to", "and", "then", "all", "every", "both", "other", "others", "last", "first", "you", "i", "me", "website", "site", "video", "stream", "live", "again", "not", "is",
         "close", "exit", "quit", "shut", "kill", "get", "rid", "end", "stop", "which", "are", "was", "said", "single", "right", "left", "main", "screen", "monitor", "but", "so", "singular", "still"}
BLANK = re.compile(r"^(?:new(?: private)? tab|blank(?: page)?|empty(?: tab)?|untitled|about:\w+|start ?page|home ?page|speed dial|(?:mozilla )?firefox|librewolf|chromium|google chrome|brave|vivaldi|opera|microsoft edge|"
                   r"(?:firefox|librewolf|brave) (?:home|start page))$", re.I)
WANTS_BLANK = re.compile(r"\b(?:blank|empty|new|unused)\b(?: \w+)? tabs?\b", re.I)


def part(task):
    """The words behind close: "close discord and steam and open youtube" -> ["discord", "steam"]."""
    out = []
    for m in ASKED.finditer(task):
        rest = re.split(r"[.!?;]\s", task[m.end():])[0]
        rest = re.split(r"\b(?:but|except|without|not|keep|leave|instead)\b", rest, flags=re.I)[0]
        pieces = re.split(r",|\band\b|\bthen\b", rest, flags=re.I)
        out.append(pieces[0])
        for x in pieces[1:]:
            if VERB.match(x) or ASKED.search(x):
                break
            if x.strip():
                out.append(x)
    return out


def spared(task):
    """The words for what has to stay: "close all tabs but keep github" -> ["github"]."""
    out = []
    for m in ASKED.finditer(task):
        rest = re.split(r"[.!?;]\s", task[m.end():])[0]
        for x in re.split(r"\b(?:but|except(?: for)?|without|not|keep|leave|instead of)\b", rest, flags=re.I)[1:]:
            out += [w for w in re.findall(r"[a-z0-9]+", re.split(r"\bthen\b", x)[0].lower()) if w not in SMALL and w not in ("keep", "leave", "tray", "system", "running", "alive") and len(w) > 1]
    return out


def most(task):
    """How many things may be closed for this request."""
    parts = part(task)
    if not parts:
        return 0
    count = 0
    for x in parts:
        n = re.search(r"\b(\d{1,2}|two|three|four|five|six|seven|eight|nine|ten)\b(?= (?:\w+ ){0,3}(?:tabs|windows|programs|apps|things))", x, re.I)
        count += (int(n[1]) if n[1].isdigit() else NUMBER[n[1].lower()]) if n else 40 if MANY.search(x) else 1
    return count


def words(task):
    return [w for x in part(task) for w in re.findall(r"[a-z0-9]+", x.lower()) if w not in SMALL and len(w) > 1]


def is_meant(task, title, app=""):
    """Is this one of the things that the user wants closed? With only "close it" or "the tab" there is no name to compare."""
    if spared(task) and named(spared(task), title, app):
        return False
    want = words(task)
    if WANTS_BLANK.search(" ".join(part(task))):
        want = [w for w in want if w not in ("blank", "empty", "new", "unused")]
        return bool(BLANK.match(title.strip())) or bool(want) and named(want, title, app)
    return not want or bool(MANY.search(" ".join(part(task)))) and not want or named(want, title, app)


def means_it(task):
    """"Close it", also with something behind it that is no name, like "close it and don't save" or "close it in discard"."""
    return any(IT.match(x.strip()) for x in part(task))


def named(want, title, app=""):
    have = re.findall(r"[a-z0-9]+", f"{title} {app}".lower())
    joined = "".join(have)
    return any(len(w) > 2 and w in joined or any(difflib.SequenceMatcher(None, w, h).ratio() >= 0.8 for h in have) for w in want)
