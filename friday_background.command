#!/bin/zsh
cd "$(dirname "$0")" || exit 1
source venv/bin/activate

if curl -s http://localhost:11434 > /dev/null; then
  :
else
  open -a Ollama
  for i in {1..40}; do
    sleep 1
    curl -s http://localhost:11434 > /dev/null && break
  done
fi

exec python friday_app.py
