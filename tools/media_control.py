# tools/media_control.py
# Volume and Apple Music control. Only fixed commands are run.

import re
import subprocess

from tools.safety import log_action

MUSIC_ACTIONS = {
    "play": ("playpause", "Playing music, sir."),
    "pause": ("pause", "Music paused, sir."),
    "next": ("next track", "Skipping to the next track, sir."),
    "previous": ("previous track", "Going back a track, sir."),
}


def _osascript(script):
    return subprocess.run(
        ["osascript", "-e", script],
        capture_output=True, text=True, check=False,
    )


def set_volume(level):
    level = max(0, min(100, int(level)))
    _osascript(f"set volume output volume {level}")
    log_action("set_volume", str(level), "ok")
    return f"Volume set to {level} percent, sir."


def change_volume(delta):
    result = _osascript("output volume of (get volume settings)")
    try:
        current = int(result.stdout.strip())
    except ValueError:
        return "Sir, I couldn't read the current volume."
    return set_volume(current + delta)


def mute(on):
    _osascript(f"set volume output muted {'true' if on else 'false'}")
    log_action("mute", str(on), "ok")
    return "Muted, sir." if on else "Unmuted, sir."


def music(action):
    command, reply = MUSIC_ACTIONS[action]
    result = _osascript(f'tell application "Music" to {command}')

    if result.returncode != 0:
        log_action("music", action, "failed")
        return "Sir, I couldn't control the Music app."

    log_action("music", action, "ok")
    return reply


def handle_media_command(plain):
    match = re.match(
        r"^(?:set\s+)?(?:the\s+)?volume\s+(?:to\s+)?(\d{1,3})(?:\s+percent)?$",
        plain,
    )
    if match:
        return set_volume(match.group(1))

    if plain in ("volume up", "turn it up", "turn the volume up",
                 "increase volume", "louder"):
        return change_volume(10)

    if plain in ("volume down", "turn it down", "turn the volume down",
                 "decrease volume", "quieter"):
        return change_volume(-10)

    if plain in ("mute", "mute volume", "mute the volume"):
        return mute(True)

    if plain in ("unmute", "unmute volume", "unmute the volume"):
        return mute(False)

    if plain in ("play music", "resume music", "play"):
        return music("play")

    if plain in ("pause music", "pause", "stop music"):
        return music("pause")

    if plain in ("next song", "next track", "skip song", "skip"):
        return music("next")

    if plain in ("previous song", "previous track", "last song"):
        return music("previous")

    return None