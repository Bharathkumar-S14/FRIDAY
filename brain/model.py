
# brain/model.py

import ollama

from config.settings import MODEL_NAME
from brain.personality import SYSTEM_PROMPT
from brain.memory import FridayMemory


class FridayBrain:

    def __init__(self):
        self.history = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]

        self.memory = FridayMemory()

    def detect_memory(self, user_text):

        prompt = f"""
You are FRIDAY's memory extraction system.

Analyze the user's latest message.

Save only clearly stated, useful facts that are
likely to remain relevant in future conversations.

Examples:
- Programming languages the user is learning.
- Skills and long-term interests.
- Ongoing personal projects.
- Explicit preferences.
- Long-term goals.

IMPORTANT RULES:
1. Never invent or guess information.
2. Never extract facts from questions.
3. Never save temporary conversation details.
4. Never save sensitive personal information.
5. Save only facts directly stated by the user.
6. Return a short, clear statement.
7. If multiple useful facts exist, return one per line.
8. If there is nothing useful to save, return NONE.

USER MESSAGE:
{user_text}

MEMORY:
"""

        try:
            response = ollama.chat(
                model=MODEL_NAME,
                messages=[
                    {
                        "role": "system",
                        "content": "Extract user memories accurately. Never invent facts."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )

            result = response["message"]["content"].strip()

            if result.upper() == "NONE":
                return []

            memories = []

            for line in result.splitlines():
                cleaned = line.strip().lstrip("-•0123456789. ").strip()

                if cleaned and cleaned.upper() != "NONE":
                    memories.append(cleaned)

            return memories

        except Exception:
            return []

    def chat(self, user_text):

        # Show saved memories.
        command = user_text.strip().lower()

        if command in [
            "what do you remember about me?",
            "show my memories",
            "list memories"
        ]:
            memories = self.memory.recall(limit=100)

            if not memories:
                return "Sir, my memory is currently empty."

            return "Here's what I remember about you:\n" + "\n".join(
                f"- {item}" for item in memories
            )

        # Forget a specific memory.
        if command.startswith("forget:"):
            content = user_text.split(":", 1)[1].strip()

            if not content:
                return "Sir, please specify what I should forget."

            if self.memory.forget(content):
                return "Understood, sir. I've removed that memory."

            return "Sir, I couldn't find that exact memory."

        # Update an existing memory.
        if command.startswith("update memory:"):
            content = user_text.split(":", 1)[1]

            if "=>" not in content:
                return "Use this format: Update memory: old fact => new fact"

            old, new = content.split("=>", 1)

            if self.memory.update_memory(old.strip(), new.strip()):
                return "Memory updated successfully, sir."

            return "Sir, I couldn't find that exact memory."


        # Explicit memory command.
        if user_text.lower().startswith("remember:"):

            content = user_text.split(":", 1)[1].strip()

            if content:
                saved = self.memory.remember(content)

                if saved:
                    return "Absolutely, sir. I've saved that in my memory."

                return "Sir, I already have that information saved."

            return "What would you like me to remember, sir?"

        # Automatic memory extraction.
        new_memories = self.detect_memory(user_text)

        for item in new_memories:
            self.memory.remember(item)

        # Retrieve long-term memories.
        memories = self.memory.recall()

        messages = self.history.copy()

        if memories:

            memory_context = (
                "Known facts about the user. "
                "Use these only when relevant:\n"
                + "\n".join(f"- {item}" for item in memories)
            )

            messages.insert(
                1,
                {
                    "role": "system",
                    "content": memory_context
                }
            )

        messages.append(
            {
                "role": "user",
                "content": user_text
            }
        )

        response = ollama.chat(
            model=MODEL_NAME,
            messages=messages
        )

        reply = response["message"]["content"]

        self.history.append(
            {"role": "user", "content": user_text}
        )

        self.history.append(
            {"role": "assistant", "content": reply}
        )

        return reply
