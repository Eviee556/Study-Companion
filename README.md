<p align="center">
  <img src="assets/icon.png" width="96" alt="Study Companion icon">
</p>

<h1 align="center">Study Companion</h1>

<p align="center">
  Snip any text on your screen and hear it read aloud, word by word, with binaural beats and a calm ambience underneath.
</p>

<p align="center">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-2b2f45">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%20%E2%80%93%203.14-2b2f45">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-e2893b">
</p>

<p align="center">
  <img src="docs/screenshots/reading.png" width="860" alt="Reading workspace">
</p>

---

## Why

Reading from a screen is tiring, and books, PDFs and slides often lock their text inside images. Study Companion turns any part of the screen into spoken text in one step. There is no copying and no pasting. It also plays a focus soundscape underneath while you study.

## Features

### Capture
- **Snip & read.** Press <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>S</kbd> anywhere, drag over the text, and it starts reading.
- **Works with Win + Shift + S.** Any image copied to the clipboard (Snipping Tool, ShareX, Win+Shift+S) is detected, converted to text and read automatically.
- **Offline text recognition.** Uses the built-in Windows OCR engine, with an optional bundled fallback. Nothing is uploaded.
- **Tidy text.** Rejoins lines broken by the page layout and words hyphenated across lines, and keeps headings and lists intact.
- Drag and drop image or `.txt` files, or open an image with <kbd>Ctrl</kbd>+<kbd>O</kbd>.

### Reading
- The spoken word is highlighted and words already read fade out.
- **Click any word** to jump there. <kbd>←</kbd> / <kbd>→</kbd> skip by sentence.
- Speed from 0.5× to 2.5×.
- Voices: your Windows voices (free, offline), or **your own TTS server**: Chatterbox or any OpenAI-compatible `/v1/audio/speech` endpoint.
- Adjustable reading font, size, line spacing and line length.

### Focus soundscape
- **Focus modes** set the beat and the ambience in one click:

  | Mode | Beat | Ambience |
  |---|---|---|
  | Deep Focus | Beta 16 Hz | Brown noise |
  | Calm Study | Alpha 10 Hz | Rain |
  | Review | Alpha 8.5 Hz | Soft pad |
  | Creative Flow | Theta 6 Hz | Stream |
  | Unwind | Theta 5 Hz | Ocean |
  | Sleep Prep | Delta 2.5 Hz | Pink noise |

- **Binaural beats:** Delta, Theta, Alpha, Beta and Gamma bands, a fine 1–45 Hz slider, and adjustable carrier tone and volume.
- **Ambience:** Soft Pad, Rain, Ocean, Brown noise, Pink noise and Stream, all generated live with no audio files.
- The soundscape dips automatically while the voice is speaking.

### Study tools
- **Focus timer** (Pomodoro style, adjustable). It can start the soundscape with each focus session and pause the voice on breaks.
- **Library:** every snip is saved with a thumbnail and your reading position. You can search, pin and delete entries.
- **Mini player:** a small always-on-top strip that shows the current words.
- Runs in the **system tray**, so hotkeys and clipboard snips keep working in the background.
- Themes: Midnight Amber, Deep Navy, Forest Library, Lavender Dusk and Paper, plus custom colours.

<p align="center">
  <img src="docs/screenshots/mini-player.png" width="420" alt="Mini player">
</p>

## Download

Grab the latest `StudyCompanion-windows.zip` from the **Releases** page, unzip it, and run `Study Companion.exe`. Python is not required.

## Run from source

Requires Windows 10/11 and Python 3.11 or newer (**3.12 recommended**).

```bat
git clone https://github.com/<your-username>/study-companion.git
cd study-companion
run.bat
```

The first launch creates a local `.venv` and installs the dependencies.

Manual setup:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-ocr.txt -r requirements-fallback.txt
python run.py
```

## Build the .exe

```bat
build.bat
```

The app is written to `dist\Study Companion\Study Companion.exe`. Copy the whole folder wherever you like.

GitHub Actions also builds it automatically. Every push to `main` produces a downloadable artifact, and pushing a tag such as `v2.0.2` publishes a release.

## Keyboard shortcuts

| Global (any app) | |
|---|---|
| <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>S</kbd> | Snip & read |
| <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>P</kbd> | Play / pause |
| <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>V</kbd> | Read the clipboard |
| <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>M</kbd> | Mini player |

| In the app | |
|---|---|
| <kbd>Space</kbd> | Play / pause |
| <kbd>←</kbd> <kbd>→</kbd> | Previous / next sentence |
| <kbd>Ctrl</kbd>+<kbd>V</kbd> | Paste & read |
| <kbd>Ctrl</kbd>+<kbd>E</kbd> | Edit text |
| <kbd>Esc</kbd> | Stop |

You can change the global shortcuts in Settings.

## Using your own voice server

Go to Settings → Voice → **My studio API**:

| Field | Example |
|---|---|
| Server URL | `http://localhost:8000` |
| Endpoint | `/v1/audio/speech` |
| API key | optional, sent as `Authorization: Bearer …` and `X-API-Key` |
| Voice name | whatever your server expects |

The app sends `POST {"model", "input", "voice", "response_format": "wav"}` one sentence chunk at a time, and fetches the next chunk while the current one plays.

## Troubleshooting

- **No text found / OCR error.** Open Windows Settings → Time & language → Language & region and make sure English is installed with *Optical character recognition*.
- **Want more natural voices?** Open Windows Settings → Time & language → Speech → *Add voices*.
- **Something went wrong?** Errors are written to `%APPDATA%\StudyCompanion\crash.log`. Please attach it to an issue.

## Project structure

```
run.py                      entry point
studycompanion/
  app.py                    startup, single-instance, crash log
  main_window.py            window, capture/clipboard flow, tray, mini player
  reader.py                 text view with word highlight and click-to-jump
  speech.py                 Windows voices + studio API engine
  ocr.py                    Windows OCR / RapidOCR, background worker
  capture.py                screen region selector (multi-monitor, high-DPI)
  audio.py                  real-time binaural + ambience synthesis
  panels.py                 focus modes, binaural, ambience, focus timer
  pages.py                  library and settings pages
  text.py                   OCR clean-up, tokenising, sentence chunks
  theme.py  icons.py  brand.py  widgets.py    design system
  platform_win.py           global hotkeys, dark title bar
StudyCompanion.spec         PyInstaller recipe
.github/workflows/build.yml Windows build + release
```

## A note on binaural beats

Research on binaural beats is mixed. Treat them as a pleasant background aid rather than a guarantee. Keep the volume low, use headphones, and don't use them while driving. If you have epilepsy or a heart condition, check with a doctor first.

## License

[MIT](LICENSE)
