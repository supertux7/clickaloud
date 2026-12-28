"""One ongoing talk with the AI per task. It only ever adds to the end, so the AI reads just what is new, and it answers in a few
short lines instead of a big block. That is what makes it fast."""
import re

# What each action needs: n a numbered thing, t text, w a window, s a screen, ? means optional
NOTE = "[^\\n<]{1,44}"


def grammar(acts, numbers=(), typeable=None, windows=(), screens=0, progress=False, most=6):
    """The exact form an answer must have. The AI can't even write a number that is not on the screen."""
    def any_of(xs):
        return " | ".join(f'"{x}"' for x in xs)
    typeable = numbers if typeable is None else typeable
    rules, forms = [], []
    if numbers:
        rules.append(f"num ::= {any_of(numbers)}")
    if typeable:
        rules.append(f"box ::= {any_of(typeable)}")
    if windows:
        rules.append(f"win ::= {any_of(windows)}")
    for name, needs in acts.items():
        if needs == "n" and numbers:
            forms.append(f'"{name} " num')
        elif needs == "nt" and typeable:
            forms.append(f'"{name} " box " " text')
        elif needs == "t":
            forms.append(f'"{name} " text')
        elif needs == "t?":
            forms.append(f'"{name}" (" " text)?')
        elif needs == "n?":
            forms.append(f'"{name}"' + (' (" " num)?' if numbers else ""))
        elif needs == "w?":
            forms.append(f'"{name}"' + (' (" " win)?' if windows else ""))
        elif needs == "w" and windows:
            forms.append(f'"{name} " win')
        elif needs == "s" and screens:
            forms.append(f'"{name} " [1-{min(9, screens)}]')
        elif needs == "d?":
            forms.append(f'"{name}" (" " [0-9]{{1,3}})?')
        elif needs == "":
            forms.append(f'"{name}"')
    return "\n".join(['root ::= "# " note "\\n" ' + ('("= " [^\\n]+ "\\n")? ' if progress else "") + f'act ("\\n" act){{0,{most - 1}}}',
                      f"note ::= {NOTE}", "text ::= [^\\n]+", "act ::= " + " | ".join(forms)] + rules) + "\n"


def parse(raw, acts):
    """Returns (note, progress, [{do, n, text}])."""
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip().strip("`").strip()
    note = progress = ""
    out = []
    for line in raw.splitlines():
        line = line.strip()
        if line[:1] == "#":
            note = line[1:].strip()[:120]
        elif line[:2] == "= ":
            progress = line[2:].strip()
        elif line:
            do, _, rest = line.partition(" ")
            if do not in acts:
                raise ValueError(f"there is no action called {do[:30]}")
            needs, n = acts[do], 0
            if needs[:1] in ("n", "w", "s", "d") and needs:
                m = re.match(r"\[?(\d+)\]?\s*", rest)
                if not m and needs not in ("n?", "d?", "w?"):
                    raise ValueError(f"{do} needs a number")
                n, rest = (int(m[1]), rest[m.end():]) if m else (0, "")
            out.append({"do": do, "n": n, "text": rest.strip() if "t" in needs else ""})
    if not out:
        raise ValueError("no action")
    return note, progress, out


class Talk:
    def __init__(self, rules, intro, room=9500):
        """intro: the task and everything that is known. room: about how many word parts fit before it starts a fresh page."""
        self.rules, self.intro, self.room = rules, intro, room
        self.steps, self.new, self.msgs, self.lines, self.key, self.size = [], [], [], [], None, 0

    def next(self, intro, result):
        """Another task in the same talk, so nothing has to be read twice. False if a fresh start is better."""
        self.intro, self.steps, self.new = intro, [], []
        if not self.msgs or self.msgs[-1]["role"] != "assistant" or self.size > self.room * 0.7:
            self.msgs, self.lines, self.key, self.size = [], [], None, 0
            return False
        self.new = [("" if result else "The user stopped you. ") + "That task is over.\n\n" + intro + "\n"]
        return True

    def note(self, text):
        """What an action did."""
        self.steps.append(text)
        self.new.append(text)

    def see(self, key, head, lines, photo=None, hint=""):
        """Shows the screen. Only the changes, if it is still the same window. Returns the messages for the AI."""
        old = set(self.lines)
        fresh = [x for x in lines if x not in old]
        full = not self.msgs or key != self.key or self.size > self.room or \
            sum(map(len, fresh)) > 0.6 * sum(map(len, lines)) + 200
        self.nothing_new = not full and not fresh and len(lines) == len(self.lines)
        if self.size > self.room:
            self.msgs = []
        body = "\n".join(lines)
        if not self.msgs:                       # the first page, or a fresh one after a long job
            steps = self.steps[-18:]
            text = self.intro + "\n\n" + ("Done so far:\n" + "\n".join(f"- {s}" for s in steps) + "\n\n" if steps else "")
            text += f"<screen>\n{head}{body}\n</screen>"
            self.size = len(self.rules) // 4
        else:
            text = "".join(s if s.startswith(("That task", "The user stopped")) else f"- {s}\n" for s in self.new) + "\n"
            if full:
                text += f"<screen>\n{head}{body}\n</screen>\nThis is a new screen, older numbers do not count any more."
            else:
                now = {m[1] for x in lines if (m := re.match(r"\[(\d+)\]", x))}
                gone = [m[1] for x in self.lines if (m := re.match(r"\[(\d+)\]", x)) and m[1] not in now]
                words = [x for x in self.lines if x not in set(lines) and not re.match(r"\[\d+\]", x)][:6]
                text += head + ("New or changed:\n" + "\n".join(fresh) if fresh else "Nothing new, but some things are gone." if gone or words else
                                "Nothing on the screen changed.") + \
                    (f"\nGone: {', '.join(gone[:60])}" if gone else "") + (f"\nGone text: {' / '.join(x[:60] for x in words)}" if words else "")
                text += "\nThe rest is as before." if fresh or gone else ""
        text += f"\n{hint}" if hint else ""
        content = [{"type": "image_url", "image_url": {"url": photo}}, {"type": "text", "text": text}] if photo else text
        self.msgs.append({"role": "user", "content": content})
        self.size += len(text) // 3 + (950 if photo else 0) + 40
        self.lines, self.key, self.new = list(lines), key, []
        return self.all()

    def all(self, *more):
        return [{"role": "system", "content": self.rules}, *self.msgs, *more]

    def answered(self, raw):
        self.msgs.append({"role": "assistant", "content": raw})
        self.size += len(raw) // 3
