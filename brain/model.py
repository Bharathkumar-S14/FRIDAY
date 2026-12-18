
# brain/model.py

import re
from datetime import datetime

import ollama

from config.settings import MODEL_NAME
from brain.personality import SYSTEM_PROMPT
from brain.memory import FridayMemory
from tools.projects import project_context
from brain.modes import mode_prompt
from tools.router import handle_tool_command
from tools.privacy import reset_private, is_private


class FridayBrain:

    def __init__(self):
        self.history = [
            {"role": "system", "content": SYSTEM_PROMPT}
        ]

        self.memory = FridayMemory()
        self.session_start = datetime.now().isoformat()

    def detect_memory(self, user_text):
        # Questions should never create automatic memories.
        if "?" in user_text:
            return []

        prompt = f"""
You are FRIDAY's memory extraction system.

Extract only useful, permanent facts directly stated by the user.

Save:
- Skills and learning interests
- Ongoing projects
- Long-term goals
- Explicit preferences

Never:
- Guess or invent facts
- Extract temporary details
- Save sensitive information
- Include explanations or commentary

If there are no useful facts, return exactly:
NONE

Otherwise, return only the facts, one per line.

USER MESSAGE:
{user_text}
"""

        try:
            response = ollama.chat(
                model=MODEL_NAME,
                messages=[
                    {
                        "role": "system",
                        "content": "Return only directly stated user facts, one per line. No explanations. Return NONE if there are no useful facts."
                    },
                    {"role": "user", "content": prompt}
                ]
            )

            result = response["message"]["content"].strip()

            if not result or result.upper() == "NONE":
                return []

            memories = []

            for line in result.splitlines():
                cleaned = line.strip().lstrip("-•0123456789. ").strip()

                if not cleaned or cleaned.upper() == "NONE":
                    continue

                if len(cleaned) > 200:
                    continue

                if any(phrase in cleaned.lower() for phrase in [
                    "no useful facts",
                    "user's message",
                    "no information was extracted",
                    "i didn't extract",
                    "does not contain any useful"
                ]):
                    continue

                memories.append(cleaned)

            return memories

        except Exception as error:
            print("Memory extraction error:", error)
            return []

    def chat(self, user_text):
        reset_private()
        tool_reply = handle_tool_command(user_text)

        if tool_reply is not None:
            if not is_private():
                self.memory.log_message("user", user_text)
                self.memory.log_message("assistant", tool_reply)
            return tool_reply

        recap = re.search(
            r"what did we (?:talk|speak|discuss)",
            user_text.lower()
        )

        if recap:
            reply = self._recap()
        else:
            reply = self._respond(user_text)

        self.memory.log_message("user", user_text)
        self.memory.log_message("assistant", reply)
        return reply

    def _recap(self):
        past = self.memory.past_messages(self.session_start, limit=20)

        if not past:
            return "Sir, I have no earlier conversations saved yet."

        transcript = "\n".join(
            f"{role}: {text[:300]}" for role, text in past
        )

        try:
            response = ollama.chat(
                model=MODEL_NAME,
                messages=[
                    {
                        "role": "system",
                        "content": "Summarize the topics in this earlier "
                                   "conversation in one or two short "
                                   "sentences, speaking to the user as "
                                   "'you'. Use only what is in the "
                                   "transcript. Do not add disclaimers, "
                                   "apologies or remarks about your own "
                                   "memory or abilities."
                    },
                    {"role": "user", "content": transcript}
                ]
            )
            return response["message"]["content"].strip()
        except Exception:
            return "Sir, I couldn't summarize that right now."

    def _respond(self, user_text):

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


        # Voice-friendly memory commands.
        voice_remember = re.match(
            r"^(?:please\s+)?remember(?:\s+that)?[\s,:]+(.+)$",
            user_text.strip(),
            re.IGNORECASE
        )

        if voice_remember:
            content = voice_remember.group(1).strip().rstrip(".")

            if self.memory.remember(content):
                return "Understood, sir. I'll remember that."

            return "Sir, I already have that information saved."

        voice_forget = re.match(
            r"^(?:please\s+)?forget(?:\s+that)?[\s,:]+(.+)$",
            user_text.strip(),
            re.IGNORECASE
        )

        if voice_forget:
            removed = self.memory.forget_matching(
                voice_forget.group(1)
            )

            if removed:
                return f"Done, sir. I've forgotten: {removed}"

            return "Sir, I couldn't find a matching memory."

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
        relevant = self.memory.find(user_text, limit=5)
        recent = self.memory.recall(limit=8)
        memories = list(dict.fromkeys(relevant + recent))

        messages = self.history.copy()
        style = mode_prompt()

        if style:
            messages.insert(1, {"role": "system", "content": style})

        project_notes = project_context(user_text)

        if project_notes:
            messages.insert(1, {"role": "system", "content": project_notes})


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
