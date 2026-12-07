# brain/model.py
# Sends messages to the local model and remembers the conversation.

import ollama

from config.settings import MODEL_NAME
from brain.personality import SYSTEM_PROMPT


class FridayBrain:
    def __init__(self):
        # The history starts with FRIDAY's personality instructions.
        self.history = [{"role": "system", "content": SYSTEM_PROMPT}]

    def chat(self, user_text):
        # Add what the user said to the history.
        self.history.append({"role": "user", "content": user_text})

        # Send the whole conversation to the local model.
        response = ollama.chat(model=MODEL_NAME, messages=self.history)
        reply = response["message"]["content"]

        # Save the reply so FRIDAY remembers it during this session.
        self.history.append({"role": "assistant", "content": reply})
        return reply