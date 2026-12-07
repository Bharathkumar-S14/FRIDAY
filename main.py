# main.py
# Entry point: a simple text chat with FRIDAY in the terminal.

from brain.model import FridayBrain
from config.settings import ASSISTANT_NAME


def main():
    brain = FridayBrain()
    print(f"{ASSISTANT_NAME} online. Type 'exit' to shut down.\n")

    while True:
        user_text = input("You: ").strip()

        if not user_text:
            continue
        if user_text.lower() in ("exit", "quit"):
            print(f"{ASSISTANT_NAME}: Shutting down. Goodbye, sir.")
            break

        try:
            reply = brain.chat(user_text)
        except ConnectionError:
            print("Cannot reach Ollama. Open the Ollama app and try again.")
            continue

        print(f"{ASSISTANT_NAME}: {reply}\n")


if __name__ == "__main__":
    main()