"""What it learned from using this PC: ways that worked, facts, lessons from mistakes, where buttons lead, and which buttons need
the real mouse. Plain text in one file, so it can be read and changed by hand."""
import json, re, threading, time

import limits

VAGUE = re.compile(r"^\W*(no|nope|not|again|wrong)\b|^\W*(?:\w+ ){1,2}(it|that|this|them|one)\W*$", re.I)
FOLLOW = re.compile(r"^\W*(?:you|stop|now|ok(?:ay)?|good|thanks|i|but|so)\b|\b(this|that) (tab|window|one)\b|\b(just|only) (this|that|the)\b|\bremember\b|\bmemor(y|ies)\b|\b(keep going|go on|continue|try again|(did ?n.?t|not|have ?n.?t) (\w+ ){0,3}yet|other (\w+ ){0,2}(window|screen|monitor)|(separate|seperate|different) (item|one|thing|program)|from the start menu|still (not|has ?n.?t|did ?n.?t)|instead|this time)\b", re.I)      # only makes sense after the task before
SHAKY = re.compile(r"^(window|close|screen|maximize|minimize)( w?\d+)$|^click_at\b|\[\d+\]|^\w+ \d+$")       # numbers and places are different every time
STOP = set("""a about after again all also an and any are as at be because been but by can could did do does for from get go got had has have he
her here him his how i if in into is it its just know let like me more my no not now of on one or our out really she should so some tell than that
the them then there these they this to too up us was we well were what when where which who why will with would yes you your okay please thanks
want make open click find use put""".split())
PASSING = re.compile(r"\[\d+\]|\bw\d\b|\b(is|are) (now |currently |already |still )?(open|visible|showing|shown|loaded|logged|displayed|selected|running|playing)\b|"
                     r"currently|successful|right now|\bjust\b|has been|have been|was (closed|opened|clicked)|the user (asked|wants|said)|not on the main screen", re.I)
WRONG = re.compile(r"^\W*(no|nope|wrong|that'?s (not|wrong)|that is (not|wrong)|not (that|what|the)|you (did|clicked|opened|typed|got) (the |it )?(wrong|not)|you (did ?n.?t|have ?n.?t|never|forgot)|.*\bmess(ed|ing)?\b.*\bup|it (did ?n.?t|has ?n.?t|is ?n.?t|was ?n.?t)|"
                   r"it did ?n.t work|did ?n.t work)\b", re.I)
REFLECT = """The task is over. {end}
Look back at what you did. Write down only what would make you faster or safer next time on this PC, for tasks like this one.
facts: lasting things about this PC or a program or website, like where a setting or folder is. At most 2, one short sentence each.
lesson: if something did not work, what to do right away instead, in one short sentence that also makes sense without this talk.
Nothing that is only true right now, no numbers in brackets, nothing personal or secret. Most tasks teach nothing new, then leave it empty.
Answer only with JSON: {{"facts": [], "lesson": ""}}"""
SHAPE = {"type": "object", "additionalProperties": False, "required": ["facts", "lesson"],
         "properties": {"facts": {"type": "array", "maxItems": 2, "items": {"type": "string"}}, "lesson": {"type": "string"}}}


def content_words(text):
    return list(dict.fromkeys(w for w in re.findall(r"[a-z0-9]+", text.lower().replace("'", "")) if len(w) > 2 and w not in STOP))


class Learned:
    def __init__(self, path, drives=()):
        self.path, self.drives, self.lock = path, drives, threading.RLock()
        self.d = {"ways": [], "facts": [], "lessons": [], "places": {}, "mouse": [], "told": []}
        self.last = None                        # (the last finished task, when), for "no, that was wrong"
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            self.d.update({k: old[k] for k in self.d if isinstance(old.get(k), type(self.d[k]))})
            self.d["ways"] = [x for x in self.d["ways"] if 1 < len(x["steps"]) <= 10 and self.lasting(x["task"], x["steps"])]
            self.d["lessons"] = [x for x in self.d["lessons"] if not re.search(r"but (?:key|click menu item \"System\"|click_at)", x["text"])]      # keys and window menus are no lasting lesson
            self.d["facts"] = [f for f in self.d["facts"] if not PASSING.search(f["text"])]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            path.replace(path.with_name(f"{path.stem}-unreadable-{int(time.time())}.json"))

    @staticmethod
    def lasting(task, steps):
        """Would these steps still be right next week? "Close it" or "window 3" mean something else every time."""
        return bool(content_words(task)) and len(task) <= 90 and not VAGUE.search(task) and not FOLLOW.search(task) and not any(SHAKY.search(s) for s in steps)

    def tell(self, text):
        """Something the user wants it to remember. It is always known from then on."""
        text = " ".join(text.split()).strip(" .")[:240]
        if len(text) < 3 or not self.fine(text):
            return False
        with self.lock:
            self.d["told"] = [x for x in self.d["told"] if self.like(text, x["text"]) < 0.8 and x["text"].lower() != text.lower()][-39:] + [{"text": text, "at": int(time.time())}]
            self.save()
        return True

    def forget(self, text=""):
        """Takes back what fits best, or the last thing. Returns it."""
        with self.lock:
            every = [(k, x) for k in ("told", "facts", "lessons") for x in self.d[k]] if text else [("told", x) for x in self.d["told"]]
            if not every:
                return ""
            kind, best = max(every, key=lambda e: self.like(text, e[1]["text"])) if text else every[-1]
            if text and self.like(text, best["text"]) < 0.3:
                return ""
            self.d[kind].remove(best)
            self.save()
            return best["text"]

    def clear(self):
        """Forgets everything it found out by itself. What the user told it stays."""
        with self.lock:
            for k, x in self.d.items():
                if k != "told" and isinstance(x, (list, dict)):
                    x.clear()
            self.save()

    def told(self):
        return [x["text"] for x in self.d["told"]]

    def save(self):
        with self.lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)

    def fine(self, text):
        return not limits.SECRET.search(text) and not limits.closed(text, self.drives) and not re.search(r"password|passcode|\bpin\b", text, re.I)

    @staticmethod
    def like(a, b):
        """How much two sentences are about the same, 0 to 1."""
        a, b = {x[:6] for x in content_words(a)}, {x[:6] for x in content_words(b)}
        return len(a & b) / max(1, min(len(a), len(b))) * (len(a & b) / max(1, len(a | b))) ** 0.5 if a and b else 0

    def count(self):
        return len(self.d["ways"]) + len(self.d["facts"]) + len(self.d["lessons"]) + len(self.d["told"])

    def add(self, kind, text, about=""):
        """kind: facts or lessons. Returns True if it is new and worth keeping."""
        text = " ".join(str(text).split())[:220]
        with self.lock:
            if len(text) < 14 or not self.fine(text) or PASSING.search(text):
                return False
            same = [f for f in self.d[kind] if self.like(text, f["text"]) > 0.75]
            if same:
                same[0]["at"] = int(time.time())
                self.save()
                return False
            self.d[kind] = (self.d[kind] + [{"text": text, "app": about, "at": int(time.time())}])[-150:]
            self.save()
            return True

    def pick(self, kind, task, app="", most=5):
        found = [(self.like(task, f["text"] + " " + f["app"]) + (0.25 if app and app in f["app"] else 0), i, f["text"]) for i, f in enumerate(self.d[kind])]
        return [t for s, _, t in sorted(found, reverse=True)[:most] if s >= 0.2]

    def facts_for(self, task, app="", most=5):
        return self.pick("facts", task, app, most)

    def intro(self, task):
        """Everything it knows that may help with this task."""
        ways, facts, lessons = self.ways_for(task), self.facts_for(task), self.pick("lessons", task)
        mine = self.told()
        mine = mine if len(mine) <= 14 else list(dict.fromkeys(sorted(mine, key=lambda x: -self.like(task, x))[:8] + mine[-6:]))
        return (("The user told you to remember:\n" + "\n".join(f"- {x}" for x in mine) + "\n" if mine else "") + "".join(f"This worked before for \"{x['task']}\". Do it the same way if it fits, and leave out what is not needed:\n" + "\n".join(f"  {s}" for s in x["steps"]) + "\n" for x in ways) +
                ("What you know about this PC:\n" + "\n".join(f"- {x}" for x in facts) + "\n" if facts else "") +
                ("Learned from mistakes:\n" + "\n".join(f"- {x}" for x in lessons) + "\n" if lessons else "")), ways

    def way(self, task, steps):
        """Remembers how a finished task was done. A shorter way replaces a longer one."""
        steps = [s for i, s in enumerate(steps) if not i or s != steps[i - 1]][:14]
        if not 2 <= len(steps) <= 10 or not self.lasting(task, steps) or not all(map(self.fine, steps + [task])):
            return False
        self.last = (task, time.time())
        with self.lock:
            for x in self.d["ways"]:
                if self.like(task, x["task"]) > 0.85:
                    x["good"] += 1
                    x["at"] = int(time.time())
                    if len(steps) <= len(x["steps"]):
                        x["task"], x["steps"] = task[:200], steps
                    self.save()
                    return False
            self.d["ways"] = sorted(self.d["ways"] + [{"task": task[:200], "steps": steps, "good": 1, "bad": 0, "at": int(time.time())}],
                                    key=lambda x: x["at"])[-120:]
            self.save()
            return True

    def ways_for(self, task):
        found = sorted(((self.like(task, x["task"]), x["good"] - 2 * x["bad"], i) for i, x in enumerate(self.d["ways"])), reverse=True)
        return [self.d["ways"][i] for s, g, i in found[:2] if s > 0.34 and g > -2]

    def failed(self, ways, much=1):
        with self.lock:
            for x in ways:
                x["bad"] += much
            self.d["ways"] = [x for x in self.d["ways"] if x["bad"] < 3 + x["good"]]
            self.save() if ways else None

    def heard(self, text):
        """The user speaks right after a task. "No, that's wrong" means that way was not good."""
        last, self.last = self.last, None
        if last and time.time() - last[1] < 120 and WRONG.search(text):
            self.failed([x for x in self.d["ways"] if self.like(last[0], x["task"]) > 0.85], 3)
            self.add("lessons", f"For \"{last[0][:90]}\" the first try was wrong, the user said: {text[:110]}", last[0][:60])
            return True
        return False

    def place(self, app, name, new):
        """Pressing this button in this program showed these things."""
        new = [x for x in new if self.fine(x)][:7]
        if len(new) < 2 or not 1 < len(name) < 40 or not self.fine(name):
            return
        with self.lock:
            here = self.d["places"].setdefault(app, {})
            here.pop(name, None)
            here[name] = new
            for k in list(here)[:-40]:
                del here[k]
            for k in list(self.d["places"])[:-60]:
                del self.d["places"][k]
            self.save()

    def places_for(self, app, task):
        here = self.d["places"].get(app) or {}
        best = sorted(here, key=lambda k: -self.like(task, k + " " + " ".join(here[k])))[:5]
        return [f"\"{k}\" leads to: {', '.join(here[k])}" for k in best]

    def needs_mouse(self, key, add=False):
        with self.lock:
            if add and key not in self.d["mouse"]:
                self.d["mouse"] = (self.d["mouse"] + [key])[-200:]
                self.save()
            return key in self.d["mouse"]

    def reflect(self, talk, model, end, about=""):
        """Lets the AI look back at a task that is over. model(messages, shape) may return '' if there is no time."""
        try:
            raw = model(talk.all({"role": "user", "content": REFLECT.format(end=end)}), SHAPE)
            d = json.JSONDecoder(strict=False).raw_decode(raw[raw.index("{"):])[0]
            out = [f for f in (d.get("facts") or [])[:2] if self.add("facts", f, about)]
            return out + ([d["lesson"]] if d.get("lesson") and self.add("lessons", d["lesson"], about) else [])
        except (ValueError, AttributeError, TypeError, KeyError):
            return []
