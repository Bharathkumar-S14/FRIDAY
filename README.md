# F.R.I.D.A.Y.

A free, private AI assistant that runs entirely on a Mac. It listens to your voice, talks back, remembers you, and can plan and carry out tasks on your computer. No paid APIs and no cloud AI: the language model runs locally.

> Built from scratch as a learning project by a B.Tech AI & Data Science student. Inspired by the fictional assistant from the Iron Man films; not affiliated with Marvel.

![Dashboard](docs/dashboard.png)

## Features

**Voice and chat**
- Push-to-talk (hold the right Option key), local speech recognition (Whisper) and spoken replies
- Custom personality and a live futuristic dashboard (listening, thinking, speaking states)

**Memory**
- Long-term memory in SQLite: remember, update and forget facts by voice
- Saves conversations and can recap earlier sessions
- Project notebook with goals, status and next steps

**Computer tools**
- Open apps from an approved list, control volume
- Create folders, list, read and delete files inside a sandboxed workspace
- Web search, webpage and PDF summaries, a research agent that writes a sourced report
- Reminders, to-do list, routines, a student timetable and a nightly "plan tomorrow" prompt
- Run approved Python scripts

**Agent**
- Turns a request into a checked plan, previews it, runs it step by step, asks approval for risky steps, retries or stops on errors and reports back
- Task monitor on the dashboard, plus coder, researcher and planner modes

## How it works

```
Mic -> Whisper -> command router -> tools / agent / local LLM (Ollama)
                                     |
          Mac voice <- reply <- memory (SQLite) + action log
                                     |
                      FastAPI -> live dashboard (browser)
```

| Part | Technology |
|---|---|
| Language model | Ollama running Llama 3.1 8B |
| Speech to text | mlx-whisper (Apple Silicon) |
| Text to speech | macOS built-in voice |
| Memory | SQLite |
| Backend and UI | FastAPI, HTML, CSS, JavaScript |
| Automation | Python and AppleScript |

## Safety by design

- Only apps on an allowlist can be opened, and no shell commands from the model are ever run
- File tools work only inside `~/FRIDAY_workspace`; deletes ask for confirmation and move items to a trash folder
- Scripts must be in one folder, need confirmation and have a time limit
- Web fetching refuses local and private network addresses; fetched text is treated as untrusted
- Every action is written to a local log
- All data stays on your Mac

## Setup (macOS, Apple Silicon)

1. Install [Ollama](https://ollama.com), then download the model:
   ```bash
   ollama pull llama3.1:8b
   ```
2. Get the code and install it:
   ```bash
   git clone https://github.com/Bharathkumar-S14/FRIDAY.git
   cd FRIDAY
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
3. Run it:
   ```bash
   python voice_main.py   # voice + dashboard at http://localhost:8000
   python main.py         # text-only chat
   ```

macOS will ask for Microphone access, and push-to-talk needs Input Monitoring for your terminal app. The first run downloads the Whisper model (about 0.5 GB). Web search, summaries and research need internet; everything else works offline.

## Run it like an app (macOS)

- `friday_app.py` runs FRIDAY as a menu bar app: a status icon, Open dashboard, Pause push-to-talk and Quit
- `friday_background.command` starts it; add it to Login Items so FRIDAY is ready after every login
- Hold the right Option key in any app to talk

## Example commands

| Say or type | What happens |
|---|---|
| "Open Notes" | Opens the app |
| "Remind me to stretch in 10 minutes" | Spoken alert and Mac notification |
| "Research how solid state batteries work" | Saves a report with sources |
| "Plan to open Safari and search for Alan Turing", then "Execute the plan" | Previews, then runs the plan |
| "Remember that my exam is on Friday" | Saved to long-term memory |
| "Plan tomorrow" | Builds tomorrow's schedule |

## Known limitations

- A small local model can make mistakes or invent details, so check anything important
- Speech recognition sometimes mishears names; the plan preview exists to catch that
- Web search uses an unofficial free library and can occasionally fail
- Reminders only fire while FRIDAY is running
- macOS on Apple Silicon only

## Roadmap

- Email summary (read-only)
- Question answering over your PDFs
- Phone access with a password