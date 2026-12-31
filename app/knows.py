"""Common knowledge about Windows, browsers and well-known programs. Only the parts that fit the task are given to the AI, so it stays fast.
Add your own: a pattern for the task or the program, and what to know."""
import re

# always there
BASICS = """How Windows works:
- A program is a window, or several. Only one window is in front, but you can work in any of them. Closed to the tray still means closed.
- A window has its title and the minimize, maximize and close buttons at the top right. Menus and the ... or gear button hold what you can not see.
- A small window on top (a question, update, rating, cookies, sign in) blocks what is behind it. Answer or close it first, with No, Later, Reject or X.
- Menus close when you click elsewhere. Things further down only show up after scrolling. Greyed out things can not be pressed yet.
- In File Explorer click selects and double_click opens. In lists of games, songs and files it is the same.
- Settings of Windows are fastest with open ms-settings:..., files and facts are fastest with run.
How browsers work:
- Top row: the tabs, each is one page, the selected one is showing. Below: back, reload and the address bar. Then maybe bookmarks. The web page is only the middle.
- To visit a website use open, it makes a new tab by itself. Never click into the address bar for that. If the site is open in a tab already, use tab X.
- A click on a link changes the page, so what you saw before is gone. Going back: key alt+left. A page that looks empty is still loading, look again.
- Search boxes: type_enter. Results that say Ad or Sponsored are not what the user wants.
- On YouTube a [N] video is a link that plays that video, its name ends with its length. A channel name only opens the channel. The newest video of a
  channel: open the channel, press the tab Videos, then the first video. A video plays by itself once it is open. Skip shows up on ads after some seconds.
Keys that work almost everywhere: ctrl+f find, ctrl+z undo, ctrl+s save, ctrl+w close tab, ctrl+shift+t open it again, escape close a menu or leave full screen, f5 reload."""

BROWSER = {"chrome", "chromium", "brave", "msedge", "firefox", "librewolf", "opera", "vivaldi", "zen", "waterfox"}
TIPS = [
    (r"\b(quiz|test|exam|questions?|homework|form|survey)\b", "Work from top to bottom and read every question and every option. Answer all you can see in one go, then scroll_down. "
     "Use look for pictures and charts. What is selected or filled in already is answered. Scroll until nothing new comes, then press next or submit. "
     "Never make up facts about the user, ask."),
    (r"bookmark|favou?rites", "Bookmarks are in the row right above the web page, from left to right. If that row is missing, key ctrl+shift+b shows it. "
     "All bookmarks: key ctrl+shift+o. A folder in the row opens a menu when clicked. More are behind the small arrow at the right end."),
    (r"\btabs?\b", "close_tab X closes a tab by its name and tab X goes to it, both also in other browser windows. key ctrl+t new, ctrl+shift+t opens the last closed one again. "
     "right_click on a tab can mute, pin or duplicate it."),
    (r"history", "Browser history: key ctrl+h."),
    (r"address bar|\burl\b|link of", "The address bar is above the page. key ctrl+l goes there."),
    (r"extension|add-?on", "Extensions are the icons on the right of the address bar. Some are hidden behind the puzzle icon."),
    (r"zoom|bigger|smaller", "Zoom in a browser and many programs: key ctrl+plus, ctrl+minus, ctrl+0 for normal."),
    (r"incognito|private window", "Private window: key ctrl+shift+n, in Firefox and LibreWolf ctrl+shift+p."),
    (r"\bdownload(?!s\b|ed\b| folder)", "A download is only done when the file is in the Downloads folder. Click the link of the file itself, like something.exe or .zip, or a button that says Download. "
     "If a Save As window opens, press Save. On GitHub: the page of the project, Releases, then under Assets of the newest release the Setup .exe or .zip. If only the line Assets shows, "
     "click it to open the list. Source code is not the program."),
    (r"downloaded|download list|downloads? (page|bar)", "Downloaded files are in the Downloads folder: open Downloads. The browser's list: key ctrl+j."),
    (r"youtube|video|\bads?\b|\bsong|music|playing|pause|mute", "The video action plays, pauses, mutes, skips and picks videos. On YouTube also: key t wide, c subtitles, j and l jump 10 seconds. "
     "key playpause, nexttrack and previoustrack control music in any program."),
    (r"volume|louder|quieter|sound", "The volume action sets the exact volume, mute or unmute. "
     "Sound settings and the output device: open ms-settings:sound. Volume per program: open ms-settings:apps-volume."),
    (r"maximi|minimi|full ?screen|move .*(window|screen|monitor)|snap|side by side|hide .*window", "Windows: maximize and minimize are actions. key win+left and "
     "win+right put it on one half, move left, move right or move main puts it on another screen, win+d shows the desktop, f11 is full screen."),
    (r"close|quit|exit", "To close a window use close N with its number, several in one answer. Some programs then stay next to the clock, that counts as closed. Only if a program hangs: run Stop-Process -Name program"),
    (r"task manager|process|hangs|frozen|not responding|using .*(memory|cpu)", "run is best for this: Get-Process shows programs, Stop-Process -Name x ends one. "
     "Windows Explorer (the taskbar and desktop) is called explorer, run Stop-Process -Name explorer -Force and Windows starts it again by itself."),
    (r"\bnotepad\b|\bword\b|write|text|document", "In an editor type adds text at the cursor. To replace everything: key ctrl+a, then type. key ctrl+s saves."),
    (r"dark mode|light mode|theme|accent", "Dark mode and colors: open ms-settings:colors. Themes: open ms-settings:themes"),
    (r"wallpaper|background", "Desktop background: open ms-settings:personalization-background"),
    (r"resolution|refresh rate|\bhz\b|monitor|display|brightness|night light|hdr", "Screens, resolution, order, HDR and scaling: open ms-settings:display. "
     "Refresh rate: open ms-settings:display-advanced. Night light: open ms-settings:nightlight"),
    (r"bluetooth|controller|headphones|headset", "Bluetooth devices: open ms-settings:bluetooth"),
    (r"wi-?fi|internet|network|\bip\b|vpn", "Network: open ms-settings:network. IP address: run ipconfig"),
    (r"ipv ?[46]|\badapter|ethernet|\blan\b|\bdns\b|network connection", "IPv4 and DNS of a network cable: open ms-settings:network-ethernet, of Wi-Fi: open ms-settings:network-wifi. There it is under IP assignment, with a button Edit. "
     "open network connections shows the old list of adapters, but its Properties window runs as administrator, so you can not click in there."),
    (r"uninstall|installed (apps|programs)", "Installed programs: open ms-settings:appsfeatures"),
    (r"start ?up|autostart|starts? with windows", "Programs that start with Windows: open ms-settings:startupapps"),
    (r"windows update|update windows", "Windows Update: open ms-settings:windowsupdate"),
    (r"default (browser|app|program)", "Default programs: open ms-settings:defaultapps"),
    (r"notification|do not disturb|focus", "Notifications: open ms-settings:notifications"),
    (r"microphone|\bmic\b|camera|privacy", "Which microphone is used: open ms-settings:sound. If programs may use it: open ms-settings:privacy-microphone or ms-settings:privacy-webcam"),
    (r"mouse|cursor|pointer", "Mouse: open ms-settings:mousetouchpad"),
    (r"sleep|power|battery|turn off the screen", "Power and sleep: open ms-settings:powersleep"),
    (r"storage|disk|drive|disk space|\bfull\b(?! ?screen)", "Free space: run Get-PSDrive -PSProvider FileSystem. What uses it: open ms-settings:storagesense"),
    (r"specs|graphics card|\bgpu\b|\bcpu\b|processor|\bram\b|memory", "Facts about this PC: run Get-CimInstance with Win32_Processor, Win32_VideoController or Win32_PhysicalMemory"),
    (r"files?|folders?|explorer|rename|copy|move|zip|pictures|documents", "In File Explorer double_click opens, a click only selects. The path is in the bar at the top. key f2 renames, ctrl+c and "
     "ctrl+v copy, ctrl+x moves, ctrl+shift+n makes a folder, ctrl+z undoes, alt+up goes one folder up. For many files at once run is faster. "
     "The user's folders are Desktop, Documents, Downloads, Pictures, Videos and Music. find looks through all of them."),
    (r"recycle bin|trash|deleted", "Deleted files are in the Recycle Bin on the desktop. They can be restored there."),
    (r"screenshot|screen shot", "The screenshot action saves the whole screen in Pictures\\Screenshots. If the user wants a certain window or page in it, open that first."),
    (r"desktop icon|on (my|the) desktop", "key win+d shows the desktop. Its files are in the Desktop folder, so open works for them too."),
    (r"taskbar|tray|clock|hidden icons|start menu", "The taskbar is at the edge of the screen. Icons next to the clock can be hidden behind a small arrow. open starts programs without the start menu."),
    (r"clipboard|copied|paste", "key ctrl+c copies, ctrl+v pastes, win+v shows what was copied before."),
    (r"emoji", "key win+. opens the emoji list."),
    (r"print|pdf", "key ctrl+p prints. Save as PDF is one of the printers there."),
    (r"undo|mistake|accident", "key ctrl+z undoes the last thing in most programs."),
    (r"search in|find in|find the word", "key ctrl+f searches inside a page or document."),
    (r"discord", "Discord: servers are on the far left, channels next to them, people on the right. Mute, deafen and settings are at the bottom left. ctrl+k jumps to a channel or person."),
    (r"spotify", "Spotify: ctrl+k searches. double_click on a song plays it. The green round button plays a whole playlist or album."),
    (r"minecraft", "Minecraft Java starts from a launcher: the Minecraft Launcher, Prism Launcher, MultiMC or CurseForge. open Minecraft opens the one that is there. Then pick the "
     "version or instance and press Play or Launch, or double_click the instance. minecraft.net is only the website."),
    (r"\b(game|games|play|launch)\b", "open NAME starts an installed game right away, no matter if it is from Steam or not. A game takes up to a minute until its window shows up. If it says it is starting, that is enough."),
    (r"steam", "Steam: Store, Library and Community are tabs at the top of the Steam window. Installed games are under Library, on the left. The big Play button starts one."),
    (r"roblox(?!.*studio)|murder mystery|blox", "The Roblox app: Home shows the games played last under Continue, the search box is at the top. Click a game, then its big blue or green button with the "
     "triangle starts it. It has no numbers, so use look and click_at. A tour or message in front of it: popup, or click its X or Got it."),
    (r"roblox.*studio|studio.*roblox", "Roblox Studio: Explorer shows the parts of the game, Properties is below it, Play is at the top, Output shows errors."),
    (r"terminal|command prompt|powershell", "If the user wants to see a terminal, use terminal X. It opens one and types X into it. For a fact you need yourself, use run."),
]
TIPS = [(re.compile(p, re.I), t) for p, t in TIPS]
# belongs to the browser window, but is not part of the web page
AROUND = re.compile(r"bookmark|favou?rites (bar|folder)|address bar|extension|add-?on|browser (window|menu|settings|toolbar)|maximi[sz]e|minimi[sz]e|incognito|private window|"
                    r"(pin|mute|duplicate) (the |this |that )?tab|whole window|browser history|side ?bar of the browser", re.I)
IN_BROWSER = re.compile(r"\b(browser|bookmarks?|favou?rites|tabs?|web ?page|website|page|address bar|extensions?|incognito)\b", re.I)


def tips(task, most=5, web=False):
    """What is good to know for this task. web: for the part that only works inside web pages, it has other actions."""
    found = [t for p, t in TIPS if p.search(task) and not (web and re.match("close_tab X|The video action|Windows:", t))][:most]
    return "Good to know for this:\n" + "\n".join(f"- {t}" for t in found) + "\n" if found else ""
