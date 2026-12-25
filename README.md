<p align="center">
  <img src="assets/icon.png" width="80" alt="">
</p>

<h1 align="center">Study Companion</h1>

<p align="center">
  Drag a box around text on your screen. It reads it back to you, one highlighted word at a time,<br>
  while a quiet soundscape plays underneath.
</p>

<p align="center">
  <a href="https://github.com/Eviee556/Study-Companion/releases/latest">Download for Windows</a> ·
  <a href="#run-from-source">Run from source</a> ·
  <a href="#using-your-own-voice-server">Use your own voice</a>
</p>

<p align="center">
  <img src="docs/screenshots/reading.png" width="880" alt="The reading view: a passage on a centred page with the current word highlighted, and the player docked along the bottom">
</p>

A lot of study material is stuck inside images: lecture slides, scanned chapters, PDFs that won't let
you select anything. Copying text out of those is slow, and reading a screen for hours wears you
down. The app does the whole chain in one step: you snip, it recognises the text, tidies it up and
starts reading.

Everything runs on your machine. Text recognition uses the OCR that already ships with Windows, and
the default voices are your installed Windows voices. Nothing is uploaded unless you point the app at
a voice server of your own.

## The layout

The window is a reading desk. A slim bar along the top holds the name, the three pages (Read, Library,
Settings) and three text buttons: Sound, Snip and Mini player.

- **Read.** The text sits on a centred page, with the source, word count and estimated time on one
  quiet line under the title. The player is a thin bar docked at the bottom: transport buttons, a
  scrubber with the words left, and the reading speed.
- **Sound.** The Sound button opens a drawer on the right with the focus modes, binaural beats,
  ambience and the focus timer, laid out as plain lists. A small filled square marks what is playing.
- **Library** lists everything you've read as rows. **Settings** puts each group of options beside
  its heading.

<p align="center">
  <img src="docs/screenshots/sound.png" width="880" alt="The Sound drawer open on the right of the reading page">
</p>

## How it works

Press `Ctrl` `Alt` `S` in any app and drag over some text. Or use Win+Shift+S like you normally
would: the app notices the image on the clipboard and reads it. A moment later the words appear in the
reader and the voice starts.

- Click any word to jump to it. `←` and `→` skip by sentence.
- Words you have already heard fade out, so your eyes stay on the part you're at.
- Speed goes from 0.5× to 2.5×. Font, size, line spacing and line length are all adjustable.
- The tidy-up step rejoins lines that were broken by the page layout and words hyphenated across a
  line, and leaves headings and lists alone.
- You can also drop in an image or a `.txt` file, or open one with `Ctrl` `O`.

### The soundscape

Six focus modes set a binaural beat and a background texture together. Click one to start, click it
again to stop.

| Mode | Beat | Background |
|---|---|---|
| Deep focus | Beta, 16 Hz | Brown noise |
| Calm study | Alpha, 10 Hz | Rain |
| Review | Alpha, 8.5 Hz | Soft pad |
| Creative flow | Theta, 6 Hz | Stream |
| Unwind | Theta, 5 Hz | Ocean |
| Sleep prep | Delta, 2.5 Hz | Pink noise |

If you'd rather build your own, the beat can be any frequency from 1 to 45 Hz with its own carrier
tone and volume, and the background can be mixed separately. Nothing is a recording: both are
synthesised live, and they duck automatically while the voice is speaking.

### Around the edges

- A focus timer in the Pomodoro style. It can start the soundscape with each session and pause the
  voice on breaks.
- A library of everything you've snipped, with thumbnails, your reading position, search and pinning.
- A small always-on-top mini player that shows the words as they're spoken.
- It lives in the system tray, so the hotkeys keep working when the window is closed.
- Three themes: Paper (the default, warm off-white with an oxblood accent), Ink (the same page with a blue accent) and Night (warm near-black). The accent, desk, page and ink colours can each be changed. The spoken word is the only bright colour in any theme.

<p align="center">
  <img src="docs/screenshots/night.png" width="430" alt="The Night theme">
  <img src="docs/screenshots/library.png" width="430" alt="The library">
  <img src="docs/screenshots/settings.png" width="430" alt="The settings page">
</p>

## Download

Get `StudyCompanion-windows.zip` from the [latest release](https://github.com/Eviee556/Study-Companion/releases/latest),
unzip it anywhere and run `Study Companion.exe`. You don't need Python.

## Run from source

You need Windows 10 or 11 and Python 3.11 or newer. 3.12 is the safe choice, because the optional
fallback OCR doesn't install on later versions.

```bat
git clone https://github.com/Eviee556/Study-Companion.git
cd Study-Companion
run.bat
```

The first launch creates a local `.venv` and installs the dependencies. To do it by hand:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-ocr.txt -r requirements-fallback.txt
python run.py
```

To build the exe yourself, run `build.bat`. It writes `dist\Study Companion\Study Companion.exe`; copy
the whole folder. The GitHub workflow does the same on every push to `main`, and pushing a tag like
`v2.2.0` publishes a release.

## Shortcuts

Anywhere in Windows:

| Keys | Action |
|---|---|
| `Ctrl` `Alt` `S` | Snip and read |
| `Ctrl` `Alt` `P` | Play or pause |
| `Ctrl` `Alt` `V` | Read the clipboard |
| `Ctrl` `Alt` `M` | Mini player |

Inside the app:

| Keys | Action |
|---|---|
| `Space` | Play or pause |
| `←` `→` | Previous or next sentence |
| `Ctrl` `V` | Paste and read |
| `Ctrl` `E` | Edit the text |
| `Esc` | Stop |

The global shortcuts can be changed in Settings.

## Using your own voice server

Windows voices work but can sound flat. If you run a text-to-speech server, such as Chatterbox or
anything that speaks the OpenAI `/v1/audio/speech` format, you can use it instead. Go to
Settings → Voice → My studio API and fill in:

| Field | Example |
|---|---|
| Server URL | `http://localhost:8000` |
| Endpoint | `/v1/audio/speech` |
| API key | Optional. Sent as `Authorization: Bearer …` and as `X-API-Key` |
| Voice | Whatever name your server expects |

The app posts `{"model", "input", "voice", "response_format": "wav"}` one sentence at a time, and
fetches the next sentence while the current one plays so there's no gap.

## If something goes wrong

- **"No text found" or an OCR error.** In Windows Settings, open Time & language → Language & region
  and check that English is installed with the *Optical character recognition* feature.
- **Voices sound robotic.** Windows Settings → Time & language → Speech → Add voices.
- **A crash or odd behaviour.** Errors are written to `%APPDATA%\StudyCompanion\crash.log`. Attach it
  to an issue.

## How the code is laid out

```
run.py                      entry point
studycompanion/
  app.py                    startup, single instance, crash log
  main_window.py            top bar, reading page and player, drawer, capture flow, tray, mini player
  reader.py                 text view with word highlight and click-to-jump
  speech.py                 Windows voices and the studio API engine
  ocr.py                    Windows OCR or RapidOCR, on a background worker
  capture.py                screen region picker (multi-monitor, high DPI)
  audio.py                  real-time binaural beat and ambience synthesis
  panels.py                 sound drawer: focus modes, beats, ambience, timer
  pages.py                  library and settings
  text.py                   OCR clean-up, tokenising, sentence chunks
  theme.py icons.py brand.py widgets.py    the visual system
  platform_win.py           global hotkeys, dark title bar
StudyCompanion.spec         PyInstaller recipe
.github/workflows/build.yml Windows build and release
```

## About binaural beats

The research is mixed. Treat them as a pleasant background, not a guarantee. Keep the volume low, use
headphones, and don't listen while driving. If you have epilepsy or a heart condition, ask a doctor
first.

## License

[MIT](LICENSE). Made by Charlize Pauli.
