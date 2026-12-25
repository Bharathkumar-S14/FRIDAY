# tools/router.py
# Decides whether a message is a tool command. Returns a reply or None.

import re

from tools.system_control import open_app, list_apps
from tools import file_manager
from tools.learning import handle_learning_command
from tools.pdf_qa import ask_notes
from tools.daily import handle_daily_command
from tools.web_search import search_web
from tools.research import research_topic
from tools.summarizer import summarize_url, summarize_file
from tools.reminders import handle_reminder_command
from tools.media_control import handle_media_command
from tools.projects import handle_project_command
from brain.modes import handle_mode_command
from tools.privacy import handle_privacy_command
from tools.routines import handle_routine_command
from agent.planner import make_plan, describe_plan
from agent.executor import agent_session
from tools.script_runner import list_scripts, prepare_run, run_script

_pending_delete = None
_pending_run = None

FILLER = re.compile(
    r"^(?:(?:okay|hey|please|friday)[\s,]+)+", re.IGNORECASE
)


def _clean(user_text):
    text = user_text.strip().rstrip(".?!").strip()
    return FILLER.sub("", text)


def _name(raw):
    name = raw.strip().strip("\"'")
    return re.sub(r"\s+dot\s+", ".", name, flags=re.IGNORECASE)


def handle_tool_command(user_text):
    global _pending_delete, _pending_run

    text = _clean(user_text)
    plain = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    plain = " ".join(plain.split())

    # Daily planner (also takes over during a plan-tomorrow session)
    daily_reply = handle_daily_command(text, plain)
    if daily_reply is not None:
        return daily_reply

    # Study log
    learning_reply = handle_learning_command(text, plain)
    if learning_reply is not None:
        return learning_reply

    # A delete is waiting for confirmation.
    if _pending_delete is not None:
        target = _pending_delete
        _pending_delete = None

        if plain in ("confirm", "yes", "yes confirm", "yes delete it",
                     "confirm delete", "do it", "proceed", "go ahead", "confirmed"):
            return file_manager.delete_item(target)

        if plain in ("cancel", "no", "stop"):
            return "Cancelled, sir. Nothing was deleted."

    # A script run is waiting for confirmation.
    if _pending_run is not None:
        target = _pending_run
        _pending_run = None

        if plain in ("confirm", "yes", "yes confirm", "do it", "proceed", "go ahead", "confirmed",
                     "confirm run", "yes run it"):
            return run_script(target)

        if plain in ("cancel", "no", "stop"):
            return "Cancelled, sir. Nothing was run."

    # Agent plan execution
    agent_reply = agent_session.handle(plain)
    if agent_reply is not None:
        return agent_reply

    # Agent plan preview
    match = re.match(
        r"^plan\s+(?:for\s+|to\s+)?(.+)$", text, re.IGNORECASE
    )
    if match:
        plan, problems = make_plan(match.group(1))
        agent_session.store(plan, problems)
        return describe_plan(plan, problems)

    # Routines
    routine_reply = handle_routine_command(plain)
    if routine_reply is not None:
        return routine_reply

    # Scripts
    if plain in ("list scripts", "show scripts", "what scripts do i have"):
        return list_scripts()

    match = re.match(
        r"^run\s+(?:the\s+)?(?:script\s+)?(.+)$", text, re.IGNORECASE
    )
    if match:
        name, message = prepare_run(_name(match.group(1)))
        if name:
            _pending_run = name
        return message

    # Privacy test
    private_reply = handle_privacy_command(plain)
    if private_reply is not None:
        return private_reply

    # Modes
    mode_reply = handle_mode_command(plain)
    if mode_reply is not None:
        return mode_reply

    # Projects
    project_reply = handle_project_command(text)
    if project_reply is not None:
        return project_reply

    # Volume and music
    media_reply = handle_media_command(plain)
    if media_reply is not None:
        return media_reply

    # Apps
    if plain in ("what apps can you open", "list apps"):
        return list_apps()

    match = re.match(
        r"^(?:open|launch|start)\s+(?:the\s+)?(.+?)(?:\s+app)?$", plain
    )
    if match and not match.group(1).startswith("plan"):
        return open_app(match.group(1))

    # Research
    match = re.match(
        r"^(?:research|do research on|write (?:a )?report on)\s+(.+)$",
        text, re.IGNORECASE
    )
    if match:
        return research_topic(match.group(1))

    # Web search
    match = re.match(
        r"^(?:search(?:\s+the)?(?:\s+web|\s+internet|\s+online)?(?:\s+for)?|look up|google)\s+(.+)$",
        text, re.IGNORECASE
    )
    if match:
        return search_web(match.group(1))

    # Summaries
    match = re.match(
        r"^summari[sz]e\s+(?:the\s+)?(?:page\s+|link\s+|website\s+|article\s+|url\s+)?(https?://\S+)$",
        text, re.IGNORECASE
    )
    if match:
        return summarize_url(match.group(1))

    match = re.match(
        r"^summari[sz]e\s+(?:the\s+)?(?:file|document|pdf)\s+(.+)$",
        text, re.IGNORECASE
    )
    if match:
        return summarize_file(_name(match.group(1)))

    # Reminders and tasks
    reminder_reply = handle_reminder_command(text)
    if reminder_reply is not None:
        return reminder_reply

    # Notes and PDFs
    match = re.match(
        r"^ask\s+(?:my\s+|the\s+)?(?:notes|pdfs?|documents?)\s*[:,]?\s+(.+)$",
        text, re.IGNORECASE
    )
    if match:
        return ask_notes(match.group(1))

    # Files
    if plain in ("list files", "show files", "show my files",
                 "list my files", "what files do i have"):
        return file_manager.list_files()

    match = re.match(
        r"^list files in\s+(?:the\s+)?(?:folder\s+)?(.+)$",
        text, re.IGNORECASE
    )
    if match:
        return file_manager.list_files(_name(match.group(1)))

    match = re.match(
        r"^(?:create|make)\s+(?:a\s+|new\s+)*folder"
        r"(?:\s+(?:called|named))?\s+(.+)$",
        text, re.IGNORECASE
    )
    if match:
        return file_manager.create_folder(_name(match.group(1)))

    match = re.match(
        r"^read\s+(?:the\s+)?file\s+(.+)$", text, re.IGNORECASE
    )
    if match:
        return file_manager.read_file(_name(match.group(1)))

    match = re.match(
        r"^delete\s+(?:the\s+)?(?:file\s+|folder\s+)?(.+)$",
        text, re.IGNORECASE
    )
    if match:
        name = _name(match.group(1))
        ok, message = file_manager.prepare_delete(name)
        if ok:
            _pending_delete = name
        return message

    return None
