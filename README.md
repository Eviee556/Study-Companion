<p align="center">
  <img src="docs/media/banner.png" width="100%" alt="Study Companion: the reading view in the Paper and Night themes, with the Sound drawer open beside it">
</p>

<p align="center">
  A Windows app that reads on-screen text aloud and highlights each word as it is spoken.<br>
  Snip a slide, a scan or a PDF page, or copy an image, and it starts reading.
</p>

<p align="center">
  <a href="https://github.com/Eviee556/Study-Companion/releases/latest"><b>Download</b></a> &nbsp;·&nbsp;
  <a href="#run-from-source">Run from source</a> &nbsp;·&nbsp;
  <a href="#using-your-own-voice-server">Your own voice</a>
</p>

<br>

<table align="center">
  <tr>
    <td width="560" align="center">
      <img src="docs/media/highlight.gif" width="540" alt="The spoken word highlighted in yellow as it moves through a paragraph, with earlier words dimmed">
    </td>
    <td width="300" valign="middle">
      <b>Follow along</b><br><br>
      The word being spoken is highlighted. Words already heard fade back, so your eyes stay on the part you are at. Click any word to jump to it.
    </td>
  </tr>
  <tr>
    <td width="560" align="center">
      <img src="docs/media/sound.gif" width="540" alt="Opening the Sound drawer and switching between the six focus modes">
    </td>
    <td width="300" valign="middle">
      <b>Sound</b><br><br>
      Open the Sound drawer and pick a focus mode. Each one sets a binaural beat and a background texture together.
    </td>
  </tr>
  <tr>
    <td width="560" align="center">
      <img src="docs/media/themes.gif" width="540" alt="Switching between the Paper, Ink and Night themes">
    </td>
    <td width="300" valign="middle">
      <b>Three themes</b><br><br>
      Paper, Ink and Night. The accent, desk, page and ink colours can each be changed in Settings. The spoken word is the only bright colour in any theme.
    </td>
  </tr>
</table>

## Controls

Sliders are drawn to match the page: a hairline track, an ink fill, a slim bar handle and tick marks. The handle takes the accent colour on hover and while dragging, and a dotted ring shows keyboard focus. The reading player uses the same slider for the position scrubber and the speed.

<p align="center">
  <img src="docs/media/controls.png" width="860" alt="Sliders in the Sound drawer, the reading settings and the player bar">
</p>

## Why it exists

A lot of study material is stuck inside images: lecture slides, scanned chapters, PDFs that will not let you select anything. Copying text out of those is slow, and reading a screen for hours wears you down. Study Companion does the whole chain in one step. You snip, it recognises the text, tidies it up and starts reading.

## How it works

<p align="center">
  <img src="docs/media/flow.svg" width="860" alt="Snip or copy, then Windows OCR, then tidy text, then read aloud with highlight, with the soundscape playing underneath">
</p>

Press `Ctrl` `Alt` `S` in any app and drag over some text. Or use Win+Shift+S as you normally would: the app notices the image on the clipboard and reads it. A moment later the words appear in the reader and the voice starts.

- Click any word to jump to it. `←` and `→` skip by sentence.
- Speed goes from 0.5× to 2.5×. Font, size, line spacing and line length are adjustable.
- The tidy-up step rejoins lines broken by the page layout and words hyphenated across a line. It leaves headings and lists alone.
- You can also drop in an image or a `.txt` file, or open one with `Ctrl` `O`.

### Privacy and offline

Text recognition uses the OCR that ships with Windows, and the default voices are your installed Windows voices. Both run on your machine. Nothing is uploaded unless you point the app at a voice server of your own, and then only the text it is about to speak is sent, to the address you entered.

## Focus modes

Click a mode to start it, and click it again to stop. Each sets a binaural beat and a background texture.

| Mode | Beat | Background |
|---|---|---|
| Deep focus | Beta, 16 Hz | Brown noise |
| Calm study | Alpha, 10 Hz | Rain |
| Review | Alpha, 8.5 Hz | Soft pad |
| Creative flow | Theta, 6 Hz | Stream |
| Unwind | Theta, 5 Hz | Soft pad |
| Sleep prep | Delta, 2.5 Hz | Pink noise |

To build your own, the beat can be any frequency from 1 to 45 Hz with its own carrier tone and volume, and the background is mixed separately. Nothing is a recording: both are synthesised live, and they duck automatically while the voice is speaking.

## What is in it

<table align="center">
  <tr>
    <td width="300" align="center" valign="top">
      <img src="docs/media/tile-snip.png" width="280" alt="The snip overlay over the reading page"><br>
      <b>Snip and read</b><br>
      <sub>Drag over any region of the screen</sub>
    </td>
    <td width="300" align="center" valign="top">
      <img src="docs/media/tile-tidy.png" width="280" alt="The Capture settings with the Tidy text option ticked"><br>
      <b>Tidy text</b><br>
      <sub>Broken lines and hyphens joined</sub>
    </td>
    <td width="300" align="center" valign="top">
      <img src="docs/media/tile-highlight.png" width="280" alt="A paragraph with the current word highlighted"><br>
      <b>Word highlight</b><br>
      <sub>Click a word to jump to it</sub>
    </td>
  </tr>
  <tr>
    <td width="300" align="center" valign="top">
      <img src="docs/media/tile-sound.png" width="280" alt="The Sound drawer listing the six focus modes"><br>
      <b>Focus soundscape</b><br>
      <sub>Beats and ambience, with a focus timer</sub>
    </td>
    <td width="300" align="center" valign="top">
      <img src="docs/media/tile-library.png" width="280" alt="The library listing saved readings with thumbnails"><br>
      <b>Library</b><br>
      <sub>Search, pin and resume where you stopped</sub>
    </td>
    <td width="300" align="center" valign="top">
      <img src="docs/media/tile-mini.png" width="280" alt="The mini player and the system tray menu"><br>
      <b>Mini player and tray</b><br>
      <sub>Stays on top, keeps hotkeys alive</sub>
    </td>
  </tr>
</table>

Also in the box:

- A Pomodoro-style focus timer. It can start the soundscape with each session and pause the voice on breaks.
- A library of everything you have snipped, with thumbnails, your reading position, search and pinning.
- A system tray icon, so the global hotkeys keep working when the window is closed.

## Download

Get `StudyCompanion-windows.zip` from the [latest release](https://github.com/Eviee556/Study-Companion/releases/latest), unzip it anywhere and run `Study Companion.exe`. You do not need Python.

## Run from source

You need Windows 10 or 11 and Python 3.11 or newer. 3.12 is the safe choice, because the optional fallback OCR does not install on later versions.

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

To build the exe yourself, run `build.bat`. It writes `dist\Study Companion\Study Companion.exe`; copy the whole folder. The GitHub workflow does the same on every push to `main`, and pushing a tag like `v2.2.0` publishes a release.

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

Windows voices work but can sound flat. If you run a text-to-speech server, such as Chatterbox or anything that speaks the OpenAI `/v1/audio/speech` format, you can use it instead. Go to Settings → Voice → My studio API and fill in:

| Field | Example |
|---|---|
| Server URL | `http://localhost:8000` |
| Endpoint | `/v1/audio/speech` |
| API key | Optional. Sent as `Authorization: Bearer …` and as `X-API-Key` |
| Voice | Whatever name your server expects |

The app posts `{"model", "input", "voice", "response_format": "wav"}` one sentence at a time, and fetches the next sentence while the current one plays so there is no gap.

## If something goes wrong

- **"No text found" or an OCR error.** In Windows Settings, open Time & language → Language & region and check that English is installed with the *Optical character recognition* feature.
- **Voices sound robotic.** Windows Settings → Time & language → Speech → Add voices.
- **A crash or odd behaviour.** Errors are written to `%APPDATA%\StudyCompanion\crash.log`. Attach it to an issue.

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
docs/media/                 images used in this README
```

## About binaural beats

The research is mixed. Treat them as a pleasant background, not a guarantee. Keep the volume low, use headphones, and do not listen while driving. If you have epilepsy or a heart condition, ask a doctor first.

## License

[MIT](LICENSE). Made by Charlize Pauli.
