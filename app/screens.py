"""Names for the screens, like people say them: left, right, main, top. screens is the list from winapi.screens(), the main one first."""
import re

WORDS = r"(?:(?:far|top|bottom|upper|lower) )?(?:left|right|top|bottom|upper|lower|main|primary|middle|center|centre|first|second|third|fourth|other|next|leftmost|rightmost|\d)(?:[ -]?(?:hand|most))?(?: side)?"
SIDE = r"(?:far )?(?:left|right|main)(?: side)?"         # "move it to the left", without the word screen
SCREEN = rf"{WORDS} (?:monitor|screen|display)"
NAMED = re.compile(rf"\b({WORDS}) (?:monitor|screen|display)\b|\b(?:monitor|screen|display) (?:number )?(\d|one|two|three|four)\b|\b(?:monitor|screen|display)s? (?:on|to|at) (?:the |my )?(left|right|top|bottom)\b", re.I)
COUNT = {"first": 1, "one": 1, "second": 2, "two": 2, "third": 3, "three": 3, "fourth": 4, "four": 4}


def names(screens):
    """["main", "left", "right", "far right"], in the same order."""
    if len(screens) < 2:
        return ["main"] * len(screens)
    main = next((s for s in screens if s["main"]), screens[0])
    out, sides = {id(main): "main"}, {"left": [], "right": [], "top": [], "bottom": []}
    for s in screens:
        if s is main:
            continue
        x, y = s["left"] + s["width"] / 2, s["top"] + s["height"] / 2
        side = "left" if x < main["left"] else "right" if x > main["left"] + main["width"] else "top" if y < main["top"] + main["height"] / 2 else "bottom"
        sides[side].append((s, x, y))
    for side, found in sides.items():
        across = side in ("top", "bottom")
        found.sort(key=lambda q: q[1] if across else -q[1] if side == "left" else q[1])        # the nearest one first
        if not across and len(found) == 2 and abs(found[0][1] - found[1][1]) < min(found[0][0]["width"], found[1][0]["width"]) / 2:       # above each other
            for (s, *_), n in zip(sorted(found, key=lambda q: q[2]), ("top", "bottom")):
                out[id(s)] = f"{n} {side}"
            continue
        for i, (s, *_) in enumerate(found):
            out[id(s)] = (f"{side} {('left', 'right')[i] if len(found) == 2 else i + 1}" if len(found) > 1 else side) if across else side if i == 0 else f"far {side}" if i == 1 else f"{side} {i + 1}"
    return [out[id(s)] for s in screens]


def of(box, screens):
    """The number of the screen that has the middle of this box, from 0."""
    x, y = box[0] + box[2] / 2, box[1] + box[3] / 2
    for i, s in enumerate(screens):
        if s["left"] <= x < s["left"] + s["width"] and s["top"] <= y < s["top"] + s["height"]:
            return i
    return min(range(len(screens)), key=lambda i: abs(screens[i]["left"] + screens[i]["width"] / 2 - x) + abs(screens[i]["top"] + screens[i]["height"] / 2 - y), default=0)


def pick(text, screens, now=0):
    """The number of the screen that is meant with these words, from 0. None if there is no such screen. now: the one it is on."""
    t = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    t = " ".join(re.sub(r"\b(the|my|monitor|screen|display|hand|side|number|on|to|at)\b", " ", t).split())
    have, n = names(screens), len(screens)
    if t in have:
        return have.index(t)
    t = t.replace("upper", "top").replace("lower", "bottom").replace("above", "top").replace("below", "bottom").replace("up", "top").replace("down", "bottom")
    if t in have:
        return have.index(t)
    if t in ("main", "primary", "middle", "center", "centre"):
        return have.index("main") if "main" in have else 0
    if t.isdigit() or t in COUNT:
        i = int(t) if t.isdigit() else COUNT[t]
        return i - 1 if 0 < i <= n else None
    if t in ("other", "next"):
        return (now + 1) % n if n > 1 else None
    by_x = sorted(range(n), key=lambda i: screens[i]["left"] + screens[i]["width"] / 2)
    if n > 1 and "left" in t:
        return next((i for i, x in enumerate(have) if x.endswith("left") and "far" not in x and "far" not in t), by_x[0])
    if n > 1 and "right" in t:
        return next((i for i, x in enumerate(have) if x.endswith("right") and "far" not in x and "far" not in t), by_x[-1])
    for side in ("top", "bottom"):
        if side in t:
            return next((i for i, x in enumerate(have) if x.startswith(side)), None)
    return None


def named(text):
    """The words for a screen in this request, or ''."""
    m = NAMED.search(text)
    return next(x for x in m.groups() if x) if m else ""
