#!/bin/zsh
# Starts Ollama if needed, then FRIDAY. Pass "quiet" to skip opening the dashboard.

cd "$(dirname "$0")" || exit 1

if [ -f venv/bin/activate ]; then
  source venv/bin/activate
else
  echo "Could not find the venv folder."
  read -k 1 "?Press any key to close..."
  exit 1
fi

if ! curl -s http://localhost:11434 > /dev/null; then
  echo "Starting Ollama..."
  open -a Ollama
  for i in {1..30}; do
    sleep 1
    curl -s http://localhost:11434 > /dev/null && break
  done
fi

if [ "$1" != "quiet" ]; then
  ( sleep 10; open http://localhost:8000 ) &
fi

python voice_main.py

echo "FRIDAY has stopped."
read -k 1 "?Press any key to close..."