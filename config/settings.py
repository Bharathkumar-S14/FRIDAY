# config/settings.py
# All FRIDAY settings live here.

ASSISTANT_NAME = "FRIDAY"

# The local AI model that Ollama runs.
# To switch models later, change only this line.
MODEL_NAME = "llama3.1:8b"


# A model chosen on the dashboard (saved in friday_model.txt) overrides the default.
from pathlib import Path as _Path

_CHOICE_FILE = _Path(__file__).resolve().parent.parent / "friday_model.txt"

try:
    _chosen = _CHOICE_FILE.read_text().strip()
    if _chosen:
        MODEL_NAME = _chosen
except OSError:
    pass
