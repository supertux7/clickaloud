"""What the AI's hands may not do, or have to ask about first. Decided here in plain code, never by the AI."""
import re

# Never opened, read, typed into or shown to the AI.
CLOSED = re.compile(
    r"\bwallet|seed ?phrase|recovery phrase|private key|\.env\b|id_rsa|id_ed25519|\.ssh\b|\.gnupg|\.(?:pem|pfx|p12|kdbx|ppk|key)\b|"
    r"\blogin data\b|logins\.json|key4\.db|\bexodus\b|\belectrum\b|metamask|\bledger live\b|\btrezor\b|\bphantom\b|"
    r"bitwarden|keepass|1password|lastpass|proton ?pass|\bbitlocker\b|manage-bde|credential manager|cmdkey|vaultcmd|dpapi|protecteddata|"
    r"\blsass\b|sekurlsa|get-credential|get-clipboard", re.I)
MONEY = re.compile(r"(^|[./ ])(paypal|venmo|cash\.app|zellepay|wise|revolut|coinbase|binance|kraken|robinhood|fidelity|schwab|chase|wellsfargo|"
                   r"bankofamerica|capitalone|citi|americanexpress|discover)\.(com|co|org|net|app)|online banking", re.I)
# Turning protection off is not something to do by voice.
GUARD = re.compile(r"mppreference|windefend|defender|disablerealtime|netsh\s+advfirewall|netfirewall|enablelua|"
                   r"consentprompt|executionpolicy\s+(?!-scope\s+process)|\bruntime\s*broker\b.*disable|amsi", re.I)
EXTRA = []                                      # more words for closed places, and the app's own folder, set at the start
SERIOUS = re.compile(r"\b(buy|pay|order|purchase|check ?out|donate|bid|transfer|withdraw|deposit|delete|remove|erase|empty|format|reset|wipe|discard|"
                     r"uninstall|install|update now|authori[sz]e|create account|sign ?up|register|book|reserve|subscribe|shut ?down|restart|"
                     r"end task|don.t save|overwrite|replace|run anyway|merge|push|force)\b", re.I)
RISKY = re.compile(r"\b(send|post|publish|reply|comment|share|tweet|unsubscribe|submit|accept|agree|allow|place|apply|log ?out|"
                   r"sign ?out|follow|join|call|turn in|hand in|disconnect|unpair|block)\b", re.I)
HARMLESS = re.compile(r"^\W*(next|previous|prev|back|forward|cancel|close|search|show|hide|no|reject|reject all|decline|refresh|reload|new tab|new folder|"
                      r"open|view|sort|play|pause|options|share this window|comments|show comments|format painter|(text |page )?format(ting)?|"
                      r"calls|installed( apps)?|updates?|windows update|reset zoom|restart later|empty|orders)\W*$", re.I)
VAGUE = re.compile(r"^\W*(ok|okay|yes|continue|proceed|next|finish|confirm|do it|apply|allow|run|save|start)\W*$", re.I)
CHATS = {"discord", "whatsapp", "telegram", "slack", "teams", "ms-teams", "signal", "messenger", "outlook", "olk", "hxoutlook", "thunderbird", "skype",
         "zoom", "steam", "steamwebhelper", "element"}
TERMINALS = {"cmd", "powershell", "powershell_ise", "pwsh", "windowsterminal", "conhost", "openconsole", "wt", "regedit", "mmc", "diskpart", "wsl", "bash", "mintty",
             "alacritty", "wezterm-gui"}
# Names people use for a terminal. All of them mean: a terminal the user can see.
TERMINAL = re.compile(r"^\W*(?:(?:the|a|an|new|my|windows|microsoft)\s+)*(terminal|cmd|command ?(?:prompt|line)|powershell|pwsh|wt|console)(?:\.exe)?(?:\s+(?:window|app))?\W*$", re.I)
SHOWN = re.compile(r"\b(terminals?|cmd|command ?(?:prompt|line)|powershell|console)\b", re.I)
PROGRAMS = (".exe", ".bat", ".cmd", ".ps1", ".msi", ".msix", ".appx", ".vbs", ".js", ".jse", ".wsf", ".scr", ".com", ".reg", ".jar", ".py", ".pyw",
            ".lnk", ".hta", ".cpl", ".msc", ".inf", ".url", ".appinstaller", ".sh")
# In YOLO mode nothing is asked. These are then not done at all, because a mistake would cost money or everything on a disk.
MONEY_BUTTON = re.compile(r"\b(buy|pay|order|purchase|check ?out|donate|bid|transfer|withdraw|deposit|subscribe|book|reserve)\b", re.I)
WIPE = re.compile(r"format-volume|clear-disk|remove-partition|initialize-disk|\bdiskpart\b|\bformat(\.com)?\s+[a-z]:|cipher\s+/w|vssadmin|bcdedit|systemreset|"
                  r"clear-recyclebin|(remove-item|\brm\b|\bdel\b|\brd\b|\brmdir\b|\berase\b|\bri\b)[^|;\n]*?[\s\"'](?:[a-z]:\\?|~|\$home|\$env:userprofile|[a-z]:\\(?:windows|users|program files[^\\]*|"
                  r"programdata)(?:\\[^\\\s\"']+)?)\\?\*?[\"']?(?=\s|$|[|;])", re.I)
SECRET = re.compile(r"\b(sk|pk|ghp|gho|xox[bp]|AKIA)[-_A-Za-z0-9]{16,}|\b\d(?:[ -]?\d){12,18}\b|\b\d{3}-\d{2}-\d{4}\b|password (is|:)", re.I)
ALONE = {"delete", "shift+delete", "ctrl+d", "ctrl+shift+delete", "ctrl+enter", "alt+s", "win+l"}
START = {"win", "windows", "ctrl+escape", "ctrl+esc"}
NEVER = {"win+r", "win+x", "ctrl+alt+delete", "ctrl+alt+del", "win+shift+s"}


def closed(text, drives=()):
    """Is this place, window or command off limits?"""
    text = text or ""
    if CLOSED.search(text) or any(x.lower() in text.lower() for x in EXTRA):
        return True
    for d in drives:
        d = re.escape(d.strip(":\\ "))
        if re.search(rf"(?<![a-z0-9]){d}:(?=[\\/\s\"'`;,|)*]|$)|/mnt/{d}\b|driveletter[\s:]+[\"']?{d}\b|localdisk \({d}:\)|-name\s+[\"']?{d}\b", text, re.I):
            return True
    return False


def yolo_refuses(question):
    """'' if YOLO mode may just do it, else the reason why not."""
    if question.startswith("Should I delete"):          # only to the recycle bin, and never the important folders
        return ""
    if question.startswith("Should I run this command?"):
        return "it could wipe a disk or a whole folder" if WIPE.search(question) else ""
    m = re.search(r"\"([^\"]*)\"", question)
    return "it spends money" if MONEY_BUTTON.search(m[1] if m else question) else ""


# ---- deleting ----
DELETES = re.compile(r"(?:^|[|;{(&]\s*|\n\s*)(?:remove-item|ri|rm|del|erase|rd|rmdir)\b", re.I)


def one_delete(cmd):
    """The place, if the command only deletes one file, folder or pattern. That then goes to the recycle bin instead."""
    m = re.fullmatch(r"\s*(?:remove-item|ri|rm|del|erase|rd|rmdir)((?:\s+(?:\"[^\"]*\"|'[^']*'|[^\s\"';|&{}()<>,]+))+)\s*;?\s*", cmd, re.I)
    if not m:
        return ""
    places, skip = [], False
    for x in re.findall(r"\"[^\"]*\"|'[^']*'|\S+", m[1]):
        if skip:
            skip = False
        elif re.fullmatch(r"-(erroraction|ea)", x, re.I):
            skip = True
        elif re.fullmatch(r"-(path|literalpath|recurse|r|force|fo|confirm:\$false|rf|fr)|/[sqf]", x, re.I):
            continue
        elif x[0] == "-":
            return ""
        else:
            places.append(x.strip("\"'"))
    return places[0] if len(places) == 1 and (re.match(r"[a-z]:[\\/]|~|\$|%", places[0], re.I)) else ""


# ---- PowerShell ----
SAFE = {"select-object", "select", "where-object", "where", "?", "sort-object", "sort", "measure-object", "measure", "group-object", "group", "format-table", "ft",
        "format-list", "fl", "format-wide", "out-string", "convertto-json", "convertto-csv", "convertfrom-json", "test-path", "test-connection", "test-netconnection",
        "resolve-path", "split-path", "join-path", "compare-object", "select-string", "sls", "foreach-object", "foreach", "%", "write-output", "echo", "whoami", "hostname",
        "systeminfo", "tasklist", "ver", "ping", "gci", "dir", "ls", "gc", "cat", "type", "gi", "gp", "gps", "ps", "gsv", "pwd", "get-startapps", "resolve-dnsname",
        "if", "else", "gcim", "gwmi", "nvidia-smi", "tracert", "nslookup", "netstat", "getmac"}
READS = {"get-content", "gc", "cat", "type", "select-string", "sls"}
LISTS = {"get-childitem", "gci", "dir", "ls"}
# places every PC has. Other variables could hold a key.
PLACES = re.compile(r"\$\{?env:(?:userprofile|localappdata|appdata|programfiles(?:\(x86\))?|programdata|public|temp|tmp|windir|systemroot|systemdrive|homepath|homedrive|username|computername)\}?(?![\w(])", re.I)
SEEK = re.compile(r"\b(search|find|filter|look ?up|address|url|go to)\b", re.I)
MATH = re.compile(r"\[(?:math|datetime|timespan)\]::\w+|\[(?:int|int64|long|double|string|datetime|version|pscustomobject|ordered)\]", re.I)


def harmless(cmd):
    """True only for commands that clearly just look. Everything else needs a yes first."""
    s = MATH.sub(" $m ", PLACES.sub("PLACE", cmd))
    bare = re.sub(r"'[^']*'|\"[^\"$`]*\"", " $q ", s)
    if re.search(r"[>`&]|::|\[[a-z]|\$\(|\.\s*[a-z_]\w*\s*\(|\benv:|<#|#>|--%", bare, re.I) or '"' in bare or "'" in bare:
        return False
    if re.search(r"(^|\s)-(outfile|filepath|asjob|computername|cimsession|wait|tail)\b", bare, re.I):
        return False
    if re.search(r"(^|\s)-(recurse|r|force|depth)\b", bare, re.I):      # listing the names in a folder and what is below is fine, reading all of that is not
        firsts = [x.split()[0].lower() for x in re.split(r"[|;{}()\n]", bare) if x.split()]
        if firsts[0] not in LISTS or any(x in READS for x in firsts) or any(re.search(r"-(recurse|r|force|depth)\b", x, re.I) and x.split()[0].lower() not in LISTS
                                                                            for x in re.split(r"[|;{}()\n]", bare) if x.split()):
            return False
    for first in re.findall(r"(?:=|\bin\b)\s*([a-z][\w\-.]*)", bare, re.I):      # $x = command, foreach ($x in command)
        if first.lower() not in SAFE and not re.fullmatch(r"get-[a-z0-9]+", first, re.I):
            return False
    for part in re.split(r"[|;{}()\n]|,\s*(?=@)", bare):
        w = part.split()
        if not w:
            continue
        w = w[2:] if len(w) > 2 and w[0].startswith("$") and w[1] == "=" else w
        first = w[0].lower() if w else "$"
        first = re.sub(r"^(@|n(ame)?|e(xpression)?|l(abel)?)=?", "", first) if re.match(r"^(@|n=|e=|name=|expression=|l=|label=)", first) else first
        if not first or re.match(r"^[$\d\-+*/=,@]|^\.[a-z]\w*$", first):
            continue
        if first == "ipconfig" and [x.lower() for x in w[1:]] in ([], ["/all"]):
            continue
        if first in ("nvidia-smi", "systeminfo", "whoami", "hostname", "ver") and any(x[0] in "-/" and "query" not in x and "format" not in x for x in w[1:]):
            return False
        if first in ("foreach-object", "%") and len(w) > 1:                 # could call a method by its name
            return False
        if first not in SAFE and not re.fullmatch(r"get-[a-z0-9]+", first):
            return False
        if first in READS and re.search(r"[*?\[]|\$(?!q\b)", part):     # it must be clear which file is read
            return False
    return True


# ---- windows ----
def question(action, el, win, text=""):
    """'' if it can just be done, else the question for the user. el and win are dicts, or None."""
    el, win = el or {}, win or {}
    name, role, app = (el.get("name") or "")[:90], el.get("role", ""), (win.get("app") or "").lower()
    where = win.get("title") or app or "this window"
    if action in ("click", "double_click", "click_at"):
        label = name or (text if action == "click_at" else "")
        if VAGUE.match(label) and (m := SERIOUS.search(win.get("words", "") or where)):
            return f"Should I press \"{label}\"? The window \"{where[:60]}\" is about: {m.group(0).lower()}."
        if HARMLESS.match(label) or role in ("list item", "tree item", "tab", "data item"):
            return ""
        if (SERIOUS.search(label) or RISKY.search(label)) and len(label) < 70 and role not in ("text box", "document"):
            return f"Should I press \"{label}\" in {where[:60]}?"
        return ""
    if action in ("type_enter", "key"):
        if SEEK.search(name) and role != "document" and (action == "type_enter" or text.lower().strip() in ("enter", "return")):
            return ""                           # a search is not a message
        key = text.lower().replace(" ", "").replace("del", "delete").replace("deleteete", "delete") if action == "key" else "enter"
        if key in ALONE:
            return f"Should I press {key} in {where[:60]}?"
        if key == "delete":
            return f"Should I press delete in {where[:60]}?"
        if key == "enter" and (app in CHATS or role == "document" or el.get("lines")):
            return f"Should I send this in {where[:60]}?" + (f" \"{text[:200]}\"" if action == "type_enter" else "")
    return ""
