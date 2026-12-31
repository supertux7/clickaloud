# Clickaloud (Beta)

**Tell your Windows PC what to do.** You say it or type it, and an AI on your own PC clicks, types and browses for you.

![Clickaloud asking before it submits a practice test, and its settings](docs/screenshot.png)

- **It runs on your PC**, with Windows 10 or 11. No account, no monthly fee, no cloud AI.
- **It uses your normal programs and any browser**, like Edge, Firefox or LibreWolf, with its own pointer, so your mouse mostly stays yours.
- **Small requests happen at once.** "Volume 40", "pause the video" or "open Steam" do not wait for the AI. Everything else is up to the AI, and you can switch the quick ones off.
- **It knows your screens.** "Move Steam to the left monitor" or "open YouTube on the right monitor".
- **It asks when it matters.** "What should I open for Minecraft?" Pick one, and it remembers that. You choose how much it asks.
- **It checks its work.** Before it says a longer task is done, it looks if every part really happened, and tells you if not.
- **It knows what "it" is.** "Open Minecraft", "move it to the right", "close it".
- **It learns your PC.** It remembers what worked, what you told it to remember, and what you told it was wrong.
- **Your own shortcuts.** "Make a shortcut called gaming mode that opens Steam and Discord." And "undo that" takes the last thing back.
- **Talk normally.** Say "let's talk" and you don't need the wake word until you say "that's all".
- **It types what you say.** Say "start dictation" and talk into any text box.
- **It follows your rules**, like "always press Skip on a YouTube video".
- **Two designs, any color.** Round and blue, or black with flat tiles. Pick your accent color in the settings.
- **You stay in charge.** It asks before it sends, deletes, buys, installs or changes something. One shortcut stops it at once.

Things you can say:

> browser, open YouTube and find lofi music
>
> browser, close the YouTube tab and open Steam
>
> browser, how full is my drive?
>
> browser, open Notepad and write a poem about rain

"browser" is the word that wakes it up. You can pick another one.

The flat design, with any accent color you like:

![The flat black design with tiles next to the chat](docs/flat.png)

## Be careful with it

Clickaloud is in beta, and **the AI can be wrong**. It really clicks and types on your PC, signed in as you.

- Watch it while it works, and check anything important.
- A bad web page can try to trick an AI. Stop it if it does something you did not ask for.
- **YOLO mode** turns the questions off. Deleted files normally go to the recycle bin, but sent messages and commands can't always be undone.
- It is built to stay away from passwords, wallets and bank sites, but no filter is perfect. You can lock more places in the settings.

It comes without any warranty, see the [license](LICENSE).

## What you need

| | |
|---|---|
| Windows | 10 or 11, 64-bit |
| Memory | about 32 GB, or 16 GB with the smaller AI |
| Graphics card | 8 GB or more |
| Free space | 40 GB, or 12 GB with the smaller AI, best on an SSD |

## Install

1. Download the Setup file from the [newest release](../../releases/latest) and open it.
2. Windows warns about it, because the file is not signed yet. Choose **More info**, then **Run anyway**. If you would rather not trust a file, you can read the code here and [build it yourself](#build-it-yourself).
3. Setup asks which AI you want and where to keep it. The first time you open Clickaloud, it downloads that.

| AI | Download | |
|---|---|---|
| **Qwen4 35B** (recommended) | 33 GB | Better and smarter overall |
| Ornith 1.5 9B, 4-bit | about 7 GB | Smaller and lighter, but makes more mistakes |

You can change the AI or move the files later, in Settings, AI.

To update, run the new Setup. Your settings and the AI files are kept. To remove it, use Installed apps in the Windows settings.

## Shortcuts

| Keys | What happens |
|---|---|
| Ctrl+Alt+S | stop the task |
| Ctrl+Alt+M | microphone on or off |
| Ctrl+Alt+H | hide or show the window |

There is more in the [manual](installer/README.txt).

## What goes over the internet

Your voice, your screen and your tasks are handled on your PC. The app downloads its parts and the AI when you set it up. After that, only the websites and programs it uses for you go online, the same as when you use them yourself.

## Build it yourself

On Linux with `nsis` and `gcc-mingw-w64`:

```
bash installer/build.sh
```

That makes `ClickaloudSetup-VERSION.exe`. The app is plain Python in [`app`](app), and `gui.py` starts it.

## Found a problem?

Open an [issue](../../issues) and say what you asked for and what it did. `log.txt` in the app folder helps, but **read it first and take out private things**, because it contains what you said and what was on the screen.

## Credits

- AI: [Qwen4 35B](https://huggingface.co/Qwen) by Qwen (Apache 2.0), packed by [Unsloth](https://huggingface.co/unsloth), or [Ornith 1.5 9B](https://huggingface.co/bartowski/Ornith-1.5-9B-GGUF) by Ornith AI (MIT), packed by bartowski, run by [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT)
- Speech: [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Apache 2.0), with the Parakeet TDT 0.6B v2 model by NVIDIA (CC BY 4.0) and the Kokoro voices (Apache 2.0)
- Window: Qt for Python (LGPL). Browser control: Playwright (Apache 2.0)
- Font: Figtree (SIL Open Font License)

Clickaloud itself is under the [GPL 3.0](LICENSE).

**Made by [supertux7](https://github.com/supertux7) together with Claude Opus 5.6**, an AI model by [Anthropic](https://www.anthropic.com), which wrote most of the code.
