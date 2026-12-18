# tools/privacy.py
# Marks a reply as private: it is spoken only. It is not logged,
# not saved to memory and not shown in the dashboard conversation.

_private = False


def reset_private():
    global _private
    _private = False


def mark_private():
    global _private
    _private = True


def is_private():
    return _private


def handle_privacy_command(plain):
    if plain == "privacy test":
        mark_private()
        return "Sir, this is a private test reply. It is not saved anywhere."
    return None