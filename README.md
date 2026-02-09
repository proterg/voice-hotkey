# Voice Hotkey

Press-to-talk voice transcription for any window. Press **Ctrl+F1**, speak, and your words get typed into whatever app is focused.

Uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) for local transcription — no API keys, no cloud, fully private.

## How it works

1. Press **Ctrl+F1** — hear a beep, start talking
2. Pause for 2 seconds — recording stops automatically
3. Text is transcribed locally and pasted into the active window
4. Press **Ctrl+F1** again while recording to stop manually

Audio feedback: high beep = listening, low beep = processing, double beep = done.

## Requirements

- Windows 10/11
- Python 3.9+
- A microphone
- FFmpeg (optional, improves audio handling)

## Quick start

```powershell
git clone https://github.com/proterg/voice-hotkey.git
cd voice-hotkey
pip install -r requirements.txt
python voice-input.py
```

The Whisper `base` model (~150MB) downloads automatically on first run.

## Setup script

Run the setup script to install dependencies and optionally add a [Claude Code](https://claude.ai/claude-code) auto-launch hook:

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```

This adds a `SessionStart` hook so the voice script launches in the background whenever you open Claude Code.

## Configuration

Edit the top of `voice-input.py` to customize:

| Variable | Default | Description |
|----------|---------|-------------|
| `HOTKEY` | `ctrl+f1` | Trigger key combo |
| `SILENCE_THRESHOLD` | `500` | RMS level below which audio counts as silence |
| `SILENCE_DURATION` | `2.0` | Seconds of silence before auto-stop |
| `MAX_RECORD_SECONDS` | `60` | Hard cap on recording length |
| `WHISPER_MODEL` | `base` | Model size: `tiny`, `base`, `small`, `medium`, `large-v3` |
| `WHISPER_DEVICE` | `cpu` | Set to `cuda` for GPU acceleration |

## License

MIT
