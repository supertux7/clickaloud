"""Common knowledge about Windows, browsers and well-known programs. Only the parts that fit the task are given to the AI, so it stays fast.
Add your own: a pattern for the task or the program, and what to know."""
import re

# always there
BASICS = """Good to know:
- A web page is only the middle of a browser window. Tabs, the address bar, bookmarks, extensions and the menu are around it, in the whole window.
- Other windows can cover things, menus close when you click elsewhere, and things further down only show up after scrolling.
- "This", "here" and "it" mean the window or thing the user just used.
- Small windows that pop up (updates, ratings, cookies) can be closed or declined to go on."""

BROWSER = {"chrome", "chromium", "brave", "msedge", "firefox", "librewolf", "opera", "vivaldi", "zen", "waterfox"}
TIPS = [
    (r"\b(quiz|test|exam|questions?|homework|form|survey)\b", "Work from top to bottom and read every question and every option. Answer all you can see in one go, then scroll_down. "
     "Use look for pictures and charts. What is selected or filled in already is answered. Scroll until nothing new comes, then press next or submit. "
     "Never make up facts about the user, ask."),
    (r"bookmark|favou?rites", "Bookmarks are in the row right above the web page, from left to right. If that row is missing, key ctrl+shift+b shows it. "
     "All bookmarks: key ctrl+shift+o. A folder in the row opens a menu when clicked. More are behind the small arrow at the right end."),
    (r"\btabs?\b", "Tabs are the top row of the browser. key ctrl+t new, ctrl+w close, ctrl+shift+t opens the last closed one again, ctrl+tab next, ctrl+1 the first, "
     "ctrl+9 the last. right_click on a tab can mute, pin or duplicate it."),
    (r"history", "Browser history: key ctrl+h."),
    (r"address bar|\burl\b|link of", "The address bar is above the page. key ctrl+l goes there."),
    (r"extension|add-?on", "Extensions are the icons on the right of the address bar. Some are hidden behind the puzzle icon."),
    (r"zoom|bigger|smaller", "Zoom in a browser and many programs: key ctrl+plus, ctrl+minus, ctrl+0 for normal."),
    (r"incognito|private window", "Private window: key ctrl+shift+n, in Firefox and LibreWolf ctrl+shift+p."),
    (r"downloaded|download list|downloads? (page|bar)", "Downloaded files are in the Downloads folder: open Downloads. The browser's list: key ctrl+j."),
    (r"youtube|video|\bads?\b|\bsong|music|playing|pause|mute", "A video plays by itself when it is opened. On YouTube: k pause or play, m mute, f full screen, t wide, c subtitles, "
     "j and l jump 10 seconds. Skip on an ad shows up after some seconds. key playpause, nexttrack and previoustrack control music in any program."),
    (r"volume|louder|quieter|sound", "The volume action sets the exact volume, mute or unmute. "
     "Sound settings and the output device: open ms-settings:sound. Volume per program: open ms-settings:apps-volume."),
    (r"maximi|minimi|full ?screen|move .*(window|screen|monitor)|snap|side by side|hide .*window", "Windows: key win+up maximizes, win+down makes it smaller or hides it, win+left and "
     "win+right put it on one half, win+shift+left and win+shift+right move it to the next screen, win+d shows the desktop, f11 is full screen."),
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
    (r"steam", "Steam: Store, Library and Community are tabs at the top of the Steam window. Installed games are under Library, on the left. The big Play button starts one."),
    (r"roblox", "Roblox Studio: Explorer shows the parts of the game, Properties is below it, Play is at the top, Output shows errors."),
    (r"terminal|command prompt|powershell", "If the user wants to see a terminal, use terminal X. It opens one and types X into it. For a fact you need yourself, use run."),
]
TIPS = [(re.compile(p, re.I), t) for p, t in TIPS]
# belongs to the browser window, but is not part of the web page
AROUND = re.compile(r"bookmark|favou?rites (bar|folder)|address bar|extension|add-?on|browser (window|menu|settings|toolbar)|maximi[sz]e|minimi[sz]e|incognito|private window|"
                    r"(pin|mute|duplicate) (the |this |that )?tab|whole window|browser history|side ?bar of the browser", re.I)
IN_BROWSER = re.compile(r"\b(browser|bookmarks?|favou?rites|tabs?|web ?page|website|page|address bar|extensions?|incognito)\b", re.I)


def tips(task, most=5):
    """What is good to know for this task."""
    found = [t for p, t in TIPS if p.search(task)][:most]
    return "Good to know for this:\n" + "\n".join(f"- {t}" for t in found) + "\n" if found else ""
