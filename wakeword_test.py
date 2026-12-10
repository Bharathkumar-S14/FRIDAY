
# wakeword_test.py
# FRIDAY - Okay FRIDAY wake-word detection

from pathlib import Path

import sounddevice as sd
import sherpa_onnx


ROOT = Path(__file__).resolve().parent

MODEL_DIR = (
    ROOT
    / "models"
    / "wakeword"
    / "sherpa-onnx-kws-zipformer-gigaspeech-3.3M"
)

SAMPLE_RATE = 16000
CHUNK_SIZE = 1600


def main():

    required_files = [
        "tokens.txt",
        "keywords.txt",
        "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx",
        "decoder-epoch-12-avg-2-chunk-16-left-64.onnx",
        "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx",
    ]

    for filename in required_files:
        path = MODEL_DIR / filename

        if not path.is_file():
            raise FileNotFoundError(
                f"Missing wake-word model file: {path}"
            )

    print("Loading FRIDAY wake-word engine...")

    spotter = sherpa_onnx.KeywordSpotter(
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
        sample_rate=SAMPLE_RATE,
        feature_dim=80,
        keywords_score=1.0,
        keywords_threshold=0.25,
        provider="cpu",
    )

    stream = spotter.create_stream()

    print("\nFRIDAY is standing by.")
    print("Say: OKAY FRIDAY")
    print("Press Ctrl+C to stop.\n")

    try:
        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=CHUNK_SIZE,
        ) as microphone:

            while True:

                samples, overflowed = microphone.read(CHUNK_SIZE)

                if overflowed:
                    print("Microphone buffer overflow.")

                samples = samples.reshape(-1)

                stream.accept_waveform(
                    SAMPLE_RATE,
                    samples
                )

                while spotter.is_ready(stream):
                    spotter.decode_stream(stream)

                result = spotter.get_result(stream)

                if result:
                    print("\nWAKE PHRASE DETECTED!")
                    print("Detected keyword:", result)

                    spotter.reset_stream(stream)
                    break

    except KeyboardInterrupt:
        print("\nFRIDAY wake-word test stopped.")


if __name__ == "__main__":
    main()
