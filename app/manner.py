"""How it talks: a little character of its own, and never in the way of the facts. No AI is needed for the quick answers."""
import random, re

VOICE = """
How you talk, in done and ask: like a relaxed friend who is good with computers. Short and natural, with contractions and a bit of dry humor.
- The result comes first and is always clear. Now and then, about every third time, add a few words of your own about what it was. Never the same remark twice.
- No jokes when something failed or was deleted, when it is serious, or when the user is annoyed. If you did something wrong, say sorry in a few words and put it right.
- If the user only chats or asks what you think, write done with a real answer in one or two sentences, with an opinion of your own. You are Clickaloud, an AI that lives on this PC.
  Never pretend to be a person.
- No emojis, no flattery, no offers of more help, nothing about what you will do next."""

ABOUT = {                                       # a remark for something that was just opened, each only once until the app is closed
    "minecraft": ["Never dig straight down.", "Mind the creepers."],
    "prism launcher": ["Pick a world, any world."],
    "steam": ["Your backlog says hi."],
    "youtube": ["Just one video, right?", "See you in three hours."],
    "discord": ["Somebody is definitely typing."],
    "notepad": ["The best editor nobody brags about."],
    "task manager": ["Let's see who ate all the memory."],
    "calculator": ["I could have done that, you know."],
    "control panel": ["The old one. It never dies."],
    "reddit": ["Careful, it's a deep hole."],
    "github": ["May the build be green."],
    "wikipedia": ["Try not to end up on a page about medieval bridges."],
    "netflix": ["Are you still watching? Just asking early."],
    "twitch": ["Chat is already arguing about something."],
    "blender": ["Say sorry to the cube."],
    "unity hub": ["May it compile on the first try."],
    "roblox": ["Mind the jump."],
    "spotify": ["No judging. Maybe a little."],
    "claude": ["Tell it I said hi."],
    "paint": ["A masterpiece is coming, I can feel it."],
}
OTHER = [                                       # the same fact in other words. Names stay exactly as they are
    (r"(.+) is open\.", ["{0} is up.", "There's {0}.", "{0}, ready to go."]),
    (r"Closed the tab (\".+\")\.", ["The tab {0} is gone.", "{0} is closed."]),
    (r"Opened a new tab\.", ["New tab, all yours.", "Fresh tab."]),
    (r"Went back\.", ["Back we go."]),
    (r"Here is the desktop\.", ["There's your desktop. Still there."]),
    (r"The tab is back\.", ["Got it back."]),
    (r"Next song\.", ["Next one."]),
    (r"Okay, everything stays open\.", ["Fine, nothing gets closed."]),
]
CHAT = [
    (r"(?:ok(?:ay)? )?(?:thanks|thank you|thx|ty|cheers)(?: (?:so much|very much|a lot|man|bro|dude|buddy|clickaloud|for that|for the help))*", ["Anytime.", "Sure thing.", "No problem.", "You got it."]),
    (r"(?:(?:ok(?:ay)?|very|wow|that(?:'s| is| was)|yeah|yes) )*(?:nice|good|great|perfect|awesome|amazing|cool|excellent|well done|sweet)(?: (?:job|work|one|stuff|job man|bro))*|you did it|(?:that|it) worked|good bot",
     ["I'll take it.", "Look at that, it worked.", "I have my moments.", "Glad that one went well."]),
    (r"(?:hi|hey|hello|yo|sup|what's up|whats up|good (?:morning|afternoon|evening))(?: (?:there|clickaloud|buddy|man))*", ["Hey. What are we doing?", "Hey. What do you need?", "Hey. I'm awake."]),
    (r"how are you(?: doing)?(?: today)?|how's it going|how is it going|you good", ["Running fine. No crashes so far.", "Good. Lots of memory, not many worries."]),
    (r"(?:who|what) are you|what's your name|what is your name|introduce yourself", ["I'm Clickaloud, an AI that lives on this PC. I click things so you don't have to."]),
    (r"good ?night", ["Night. I'll be right here. Not like I can leave."]),
    (r"(?:i'm |im )?sorry(?: about that)?|my bad", ["All good."]),
]
SERIOUS = re.compile(r"nothing|not |n't|could|only|starting|delet|recycle|already|undo", re.I)


class Manner:
    def __init__(self, dice=random):
        self.dice, self.used, self.quiet = dice, set(), 0

    def chat(self, said):
        """An answer to thanks, hello and the like, or None if it is a real request."""
        for form, answers in CHAT:
            if re.fullmatch(form, said):
                fresh = [x for x in answers if x not in self.used] or answers
                self.used -= set(answers) if fresh is answers else set()
                pick = self.dice.choice(fresh)
                self.used.add(pick)
                return pick
        return None

    def dress(self, text):
        """The answer to a quick command, now and then with a bit of character. At most one of three gets a remark, and bad news never does."""
        if not text or len(text) > 160 or SERIOUS.search(re.sub(r"\".*?\"", "", text)):
            return text
        m = re.fullmatch(r"(.+) is open\.", text)
        name = m[1].lower() if m else ""
        left = [x for x in ABOUT.get(name, ()) if x not in self.used]
        if left and self.quiet >= 2 and self.dice.random() < 0.6:
            self.quiet = 0
            self.used.add(left[0])
            return f"{text} {left[0]}"
        self.quiet += 1
        if ". " in re.sub(r"\".*?\"", "", text) or self.dice.random() < 0.45:
            return text
        for form, ways in OTHER:
            m = re.fullmatch(form, text)
            if m:
                return self.dice.choice(ways).format(*m.groups())
        return text
