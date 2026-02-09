"""
Voice Hotkey — Press-to-talk transcription for any window.

Press Ctrl+F1 to start recording. Speech is transcribed locally with
faster-whisper and pasted into the active window via clipboard.

Recording stops automatically after 2 seconds of silence, or press
Ctrl+F1 again to stop manually. 60-second hard cap.

Usage:
    python voice-input.py
"""

import sys
import time
import threading
import math
import io
import wave
import struct

import numpy as np
import sounddevice as sd
import keyboard
import pyperclip

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
HOTKEY = "ctrl+f1"
SAMPLE_RATE = 16000        # Whisper expects 16kHz
CHANNELS = 1
DTYPE = "int16"
CHUNK_DURATION = 0.1       # 100ms chunks for silence detection
CHUNK_SAMPLES = int(SAMPLE_RATE * CHUNK_DURATION)

SILENCE_THRESHOLD = 500    # RMS threshold for silence (int16 range)
SILENCE_DURATION = 2.0     # Seconds of silence before auto-stop
MAX_RECORD_SECONDS = 60    # Hard cap on recording length

WHISPER_MODEL = "base"     # ~150MB download on first run
WHISPER_DEVICE = "cpu"     # Use "cuda" if you have a GPU + CUDA setup
WHISPER_COMPUTE = "int8"   # Fast on CPU

BEEP_VOLUME = 0.118        # Beep amplitude (0.0–1.0).
BEEP_RATE = 44100          # Playback sample rate for beeps


# ---------------------------------------------------------------------------
# Audio feedback (in-memory WAV via winsound — avoids sounddevice conflicts)
# ---------------------------------------------------------------------------
def _tone(freq, duration, volume=None):
    """Play a sine wave tone using winsound.PlaySound with an in-memory WAV."""
    import winsound
    vol = volume if volume is not None else BEEP_VOLUME
    n_samples = int(BEEP_RATE * duration)
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(BEEP_RATE)
        for i in range(n_samples):
            sample = int(vol * 32767 * math.sin(2 * math.pi * freq * i / BEEP_RATE))
            wf.writeframes(struct.pack('<h', sample))
    try:
        winsound.PlaySound(buf.getvalue(), winsound.SND_MEMORY)
    except Exception:
        pass


def beep_listening():
    """High tone = started listening."""
    _tone(1200, 0.15)


def beep_processing():
    """Low tone = processing."""
    _tone(600, 0.20)


def beep_done():
    """Double beep = done."""
    _tone(1000, 0.10)
    time.sleep(0.05)
    _tone(1200, 0.10)


def beep_error():
    """Descending tone = error."""
    _tone(800, 0.10)
    time.sleep(0.05)
    _tone(400, 0.20)


# ---------------------------------------------------------------------------
# Whisper model (lazy-loaded)
# ---------------------------------------------------------------------------
_model = None


def get_model():
    global _model
    if _model is None:
        print("[voice] Loading Whisper model (first run downloads ~150MB)...")
        from faster_whisper import WhisperModel
        _model = WhisperModel(WHISPER_MODEL, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE)
        print("[voice] Model loaded.")
    return _model


# ---------------------------------------------------------------------------
# RMS calculation for silence detection
# ---------------------------------------------------------------------------
def rms(data: np.ndarray) -> float:
    """Compute root-mean-square of int16 audio data."""
    if len(data) == 0:
        return 0.0
    return math.sqrt(np.mean(data.astype(np.float64) ** 2))


# ---------------------------------------------------------------------------
# Recording state
# ---------------------------------------------------------------------------
class Recorder:
    def __init__(self):
        self.is_recording = False
        self.frames = []
        self.lock = threading.Lock()
        self._stop_event = threading.Event()
        self._manual_stop = False

    def start(self):
        """Begin recording in a background thread."""
        with self.lock:
            if self.is_recording:
                self._manual_stop = True
                self._stop_event.set()
                return
            self.is_recording = True
            self.frames = []
            self._stop_event.clear()
            self._manual_stop = False

        threading.Thread(target=self._record_loop, daemon=True).start()

    def _record_loop(self):
        beep_listening()
        print("[voice] Recording... (speak now)")

        silence_chunks = 0
        chunks_for_silence = int(SILENCE_DURATION / CHUNK_DURATION)
        max_chunks = int(MAX_RECORD_SECONDS / CHUNK_DURATION)
        total_chunks = 0
        has_speech = False

        try:
            with sd.InputStream(samplerate=SAMPLE_RATE, channels=CHANNELS,
                                dtype=DTYPE, blocksize=CHUNK_SAMPLES) as stream:
                while not self._stop_event.is_set():
                    data, overflowed = stream.read(CHUNK_SAMPLES)
                    chunk = data[:, 0] if data.ndim > 1 else data.flatten()
                    self.frames.append(chunk.copy())
                    total_chunks += 1

                    level = rms(chunk)

                    if level < SILENCE_THRESHOLD:
                        silence_chunks += 1
                    else:
                        silence_chunks = 0
                        has_speech = True

                    if has_speech and silence_chunks >= chunks_for_silence:
                        print("[voice] Silence detected, stopping.")
                        break

                    if total_chunks >= max_chunks:
                        print("[voice] Max duration reached, stopping.")
                        break

        except Exception as e:
            print(f"[voice] Recording error: {e}")
            beep_error()
            with self.lock:
                self.is_recording = False
            return

        if self._manual_stop:
            print("[voice] Manually stopped.")

        self._transcribe()

    def _transcribe(self):
        if not self.frames:
            print("[voice] No audio captured.")
            beep_error()
            with self.lock:
                self.is_recording = False
            return

        beep_processing()
        print("[voice] Transcribing...")

        audio_int16 = np.concatenate(self.frames)
        audio_f32 = audio_int16.astype(np.float32) / 32768.0

        try:
            model = get_model()
            segments, info = model.transcribe(audio_f32, beam_size=5,
                                               language="en",
                                               vad_filter=True)
            text = " ".join(seg.text.strip() for seg in segments).strip()
        except Exception as e:
            print(f"[voice] Transcription error: {e}")
            beep_error()
            with self.lock:
                self.is_recording = False
            return

        with self.lock:
            self.is_recording = False

        if not text:
            print("[voice] No speech detected.")
            beep_error()
            return

        print(f"[voice] Transcribed: {text}")

        pyperclip.copy(text)
        time.sleep(0.05)
        keyboard.send("ctrl+v")

        beep_done()
        print("[voice] Ready for next input.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("=" * 50)
    print("  Voice Hotkey")
    print("=" * 50)
    print(f"  Hotkey:  {HOTKEY.upper()}")
    print(f"  Model:   {WHISPER_MODEL} (faster-whisper)")
    print(f"  Silence: {SILENCE_DURATION}s auto-stop")
    print(f"  Max:     {MAX_RECORD_SECONDS}s recording")
    print("=" * 50)

    get_model()

    recorder = Recorder()

    keyboard.add_hotkey(HOTKEY, recorder.start, suppress=True)
    print(f"\n[voice] Listening for {HOTKEY.upper()}. Press Ctrl+C to quit.\n")

    try:
        keyboard.wait()
    except KeyboardInterrupt:
        print("\n[voice] Shutting down.")
        sys.exit(0)


if __name__ == "__main__":
    main()
