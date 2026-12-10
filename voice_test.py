
import os
import wave
import tempfile
import numpy as np
import sounddevice as sd
import mlx_whisper

RATE = 16000
DURATION = 7

print("FRIDAY: Speak now!", flush=True)

audio = sd.rec(
    int(DURATION * RATE),
    samplerate=RATE,
    channels=1,
    dtype="float32"
)

sd.wait()

print("Recording finished!")cat: illegal option -- A
usage: cat [-belnstuv] [file ...]

peak = float(np.max(np.abs(audio)))
print("Audio level:", peak)

if peak < 0.005:
    print("No clear audio detected. Check your microphone.")
    raise SystemExit

audio_int16 = (
    np.clip(audio, -1, 1) * 32767
).astype(np.int16)

with tempfile.NamedTemporaryFile(
    suffix=".wav",
    delete=False
) as f:
    audio_path = f.name

try:
    with wave.open(audio_path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(audio_int16.tobytes())

    print("FRIDAY is understanding your voice...")

    result = mlx_whisper.transcribe(
        audio_path,
        path_or_hf_repo="mlx-community/whisper-base.en-mlx",
        language="en",
        initial_prompt="The speaker is Bharath. The AI assistant is FRIDAY."
    )

    print("\nFRIDAY UNDERSTOOD:")
    print(result["text"].strip())

finally:
    if os.path.exists(audio_path):
        os.remove(audio_path)
