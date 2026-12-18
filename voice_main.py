
# voice_main.py
# FRIDAY - Continuous Voice Assistant

import os
import re
import time
import difflib
import collections
import threading

import uvicorn

import ui_state
from tools.privacy import is_private
from tools.reminder_alerts import start_reminder_alerts
import wave
import tempfile
import subprocess
from datetime import datetime
from pathlib import Path
import sherpa_onnx

import numpy as np
import sounddevice as sd
import mlx_whisper

from brain.model import FridayBrain


RATE = 16000
DURATION = 7
WHISPER_MODEL = "mlx-community/whisper-small.en-mlx"
ROOT = Path(__file__).resolve().parent

MODEL_DIR = (
    ROOT / "models" / "wakeword" /
    "sherpa-onnx-kws-zipformer-gigaspeech-3.3M"
)

CHUNK_SIZE = 1600


def normalize_command(text):
    return " ".join(
        re.sub(r"[^a-z0-9\s]", " ", text.lower()).split()
    )


def get_clock_response(user_text):

    words = set(normalize_command(user_text).split())
    now = datetime.now().astimezone()

    if "date" in words and "time" in words:
        return (
            f"Sir, today is {now.strftime('%B')} "
            f"{now.day}, {now.year}, and the current "
            f"time is {now.strftime('%I:%M %p')}."
        )

    if "time" in words:
        return (
            "Sir, the current time is "
            + now.strftime("%I:%M %p")
        )

    if "date" in words:
        return (
            f"Sir, today's date is "
            f"{now.strftime('%B')} {now.day}, {now.year}"
        )

    if "year" in words:
        return f"Sir, the current year is {now.year}"

    return None


def listen_to_user():
    if PTT is not None:
        return listen_push_to_talk()


    ui_state.set_state("listening")
    print("\nFRIDAY: Listening... Speak now!", flush=True)

    audio = sd.rec(
        int(DURATION * RATE),
        samplerate=RATE,
        channels=1,
        dtype="float32"
    )

    sd.wait()

    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio ** 2)))

    if peak < 0.005 or rms < 0.003:
        print("FRIDAY: I couldn't hear you clearly.")
        return None

    audio_int16 = (
        np.clip(audio, -1, 1) * 32767
    ).astype(np.int16)

    audio_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".wav",
            delete=False
        ) as file:
            audio_path = file.name

        with wave.open(audio_path, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(RATE)
            wav.writeframes(audio_int16.tobytes())

        print("FRIDAY: Understanding your voice...")

        # No name prompt: avoid transcription bias.
        result = mlx_whisper.transcribe(
            audio_path,
            path_or_hf_repo=WHISPER_MODEL,
            language="en"
        )

        text = result["text"].strip()

        if not text:
            print("FRIDAY: I didn't catch that.")
            return None

        return text

    finally:
        if audio_path and os.path.exists(audio_path):
            os.remove(audio_path)


def create_wakeword_spotter():

    print("Loading FRIDAY wake-word engine...")

    return sherpa_onnx.KeywordSpotter(
        tokens=str(MODEL_DIR / "tokens.txt"),

        encoder=str(
            MODEL_DIR /
            "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx"
        ),

        decoder=str(
            MODEL_DIR /
            "decoder-epoch-12-avg-2-chunk-16-left-64.onnx"
        ),

        joiner=str(
            MODEL_DIR /
            "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx"
        ),

        keywords_file=str(MODEL_DIR / "keywords.txt"),

        num_threads=2,
        sample_rate=RATE,
        feature_dim=80,
        keywords_score=1.0,
        keywords_threshold=0.25,
        provider="cpu"
    )


def wait_for_wake_word(spotter):

    stream = spotter.create_stream()

    print(
        "\nFRIDAY is in standby. Say OKAY FRIDAY.",
        flush=True
    )

    with sd.InputStream(
        samplerate=RATE,
        channels=1,
        dtype="float32",
        blocksize=CHUNK_SIZE
    ) as microphone:

        while True:

            samples, overflowed = microphone.read(CHUNK_SIZE)

            if overflowed:
                print("Microphone buffer overflow.")

            stream.accept_waveform(
                RATE,
                samples.reshape(-1)
            )

            while spotter.is_ready(stream):
                spotter.decode_stream(stream)

            result = spotter.get_result(stream)

            if result:
                print("\nFRIDAY WAKE PHRASE DETECTED!")
                print("Keyword:", result)

                spotter.reset_stream(stream)

                return result


# ---- Whisper-based wake phrase detection ----

WAKE_MIN_LEVEL = 0.008        # quietest sound counted as speech
WAKE_NOISE_MULTIPLIER = 3.0   # speech must be this much louder than the room
WAKE_MAX_CHUNKS = 40          # longest burst to capture (40 x 0.1s = 4s)
WAKE_SILENCE_CHUNKS = 6       # 0.6s of quiet ends a burst
REQUIRE_OKAY = True           # also require "okay"/"ok"/"hey" before Friday


def transcribe_audio(audio):
    """Turn a float32 audio array into text using Whisper."""
    audio_int16 = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    audio_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".wav", delete=False
        ) as file:
            audio_path = file.name

        with wave.open(audio_path, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(RATE)
            wav.writeframes(audio_int16.tobytes())

        result = mlx_whisper.transcribe(
            audio_path,
            path_or_hf_repo=WHISPER_MODEL,
            language="en"
        )
        return result["text"].strip()

    finally:
        if audio_path and os.path.exists(audio_path):
            os.remove(audio_path)


def is_wake_phrase(text):
    """True if the text sounds like 'okay friday'."""
    words = normalize_command(text).split()
    compact = "".join(words)

    heard_friday = "friday" in compact or any(
        difflib.SequenceMatcher(None, word, "friday").ratio() >= 0.75
        for word in words
    )
    heard_okay = any(
        word in ("okay", "ok", "hey", "kay") for word in words
    )

    if REQUIRE_OKAY:
        return heard_friday and heard_okay
    return heard_friday


def wait_for_wake_phrase():
    if PTT is not None:
        return None

    ui_state.set_state("standby")
    print("\nFRIDAY is in standby. Say OKAY FRIDAY.", flush=True)

    pre_roll = collections.deque(maxlen=3)  # keeps the start of speech

    with sd.InputStream(
        samplerate=RATE,
        channels=1,
        dtype="float32",
        blocksize=CHUNK_SIZE
    ) as mic:

        # Learn the room's background noise for one second.
        levels = []
        for _ in range(10):
            chunk, _ = mic.read(CHUNK_SIZE)
            levels.append(float(np.sqrt(np.mean(chunk ** 2))))
        noise = float(np.median(levels))
        threshold = max(WAKE_MIN_LEVEL, noise * WAKE_NOISE_MULTIPLIER)

        while True:
            chunk, _ = mic.read(CHUNK_SIZE)
            chunk = chunk.reshape(-1)
            level = float(np.sqrt(np.mean(chunk ** 2)))

            if level < threshold:
                pre_roll.append(chunk)
                continue

            # Speech started: record until it goes quiet.
            segment = list(pre_roll) + [chunk]
            quiet = 0

            while len(segment) < WAKE_MAX_CHUNKS:
                chunk, _ = mic.read(CHUNK_SIZE)
                chunk = chunk.reshape(-1)
                segment.append(chunk)
                level = float(np.sqrt(np.mean(chunk ** 2)))
                quiet = quiet + 1 if level < threshold else 0
                if quiet >= WAKE_SILENCE_CHUNKS:
                    break

            pre_roll.clear()
            audio = np.concatenate(segment)

            if len(audio) / RATE < 0.5:
                continue  # too short to be a phrase

            text = transcribe_audio(audio)
            print(f"(heard: {text})", flush=True)

            if is_wake_phrase(text):
                print("\nFRIDAY WAKE PHRASE DETECTED!")
                return text

# ---- Push to talk ----

PUSH_TO_TALK = True  # set to False to go back to the wake phrase
PTT = None
PTT_MAX_SECONDS = 30


def init_push_to_talk():
    global PTT

    if not PUSH_TO_TALK:
        return

    from ptt import PushToTalk

    PTT = PushToTalk()
    print("Push to talk: hold the RIGHT Option key, speak, then release.")


def listen_push_to_talk():
    ui_state.set_state("standby")
    print("\nFRIDAY: Hold the right Option key and speak.", flush=True)
    PTT.wait_for_press()

    ui_state.set_state("listening")
    print("FRIDAY: Listening... release the key when done.", flush=True)
    chunks = []
    start = time.time()

    with sd.InputStream(
        samplerate=RATE, channels=1, dtype="float32", blocksize=CHUNK_SIZE
    ) as mic:
        while PTT.held.is_set() and time.time() - start < PTT_MAX_SECONDS:
            data, _ = mic.read(CHUNK_SIZE)
            chunks.append(data.reshape(-1))

    if not chunks:
        return None

    audio = np.concatenate(chunks)

    if len(audio) / RATE < 0.4:
        return None

    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio ** 2)))

    if peak < 0.005 or rms < 0.003:
        print("FRIDAY: I couldn't hear you clearly.")
        return None

    print("FRIDAY: Understanding your voice...")
    text = transcribe_audio(audio)
    return text or None


def start_dashboard():
    from server import app
    config = uvicorn.Config(
        app, host="127.0.0.1", port=8000, log_level="warning"
    )
    threading.Thread(
        target=uvicorn.Server(config).run, daemon=True
    ).start()
    print("Dashboard: http://localhost:8000")


def speak(text, show=True):
    if show:
        ui_state.add_message("friday", text)
    ui_state.set_state("speaking")
    subprocess.run(["say", "-v", "Tara", text], check=False)


def main():

    start_dashboard()
    start_reminder_alerts(speak)
    init_push_to_talk()
    friday = FridayBrain()
    spotter = None if PUSH_TO_TALK else create_wakeword_spotter()

    print("=" * 40)
    print("       FRIDAY VOICE ASSISTANT")
    print("=" * 40)
    print("Push to talk: right Option key" if PUSH_TO_TALK else "Wake phrase: OKAY FRIDAY")
    print("Press Ctrl+C to exit.")

    active = False

    try:
        while True:

            # Wait for wake phrase only when inactive.
            if not active:
                wait_for_wake_phrase()

                if PTT is None:
                    speak("Yes, sir?")

                active = True

            # Listen for the next command.
            user_text = listen_to_user()

            if not user_text:
                continue

            print("\nYOU:", user_text)
            ui_state.add_message("you", user_text)

            command = " ".join(
                w for w in normalize_command(user_text).split()
                if w not in ("friday", "okay", "please")
            )

            # Return to standby.
            if command in [
                "go to standby",
                "stand by",
                "standby",
                "sleep"
            ]:
                reply = "Standing by, sir."
                print("\nFRIDAY:", reply)

                speak(reply)

                active = False
                continue

            # Exit completely.
            if command in [
                "exit",
                "quit",
                "goodbye",
                "shut down"
            ]:
                reply = "Goodbye, sir. FRIDAY signing off."

                print("\nFRIDAY:", reply)

                speak(reply)

                break

            # Real Mac date and time.
            ui_state.set_state("thinking")
            reply = get_clock_response(user_text)

            # Otherwise use FRIDAY's AI brain.
            if reply is None:
                reply = friday.chat(user_text)

            if is_private():
                print("\nFRIDAY: (private reply, spoken only)")
                speak(reply, show=False)
            else:
                print("\nFRIDAY:", reply)
                speak(reply)

    except KeyboardInterrupt:
        print("\nFRIDAY: Voice session ended.")

    except Exception as error:
        print("\nFRIDAY encountered an error:", error)


if __name__ == "__main__":
    main()
