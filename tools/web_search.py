# tools/web_search.py
# Internet search. Needs internet. Uses ddgs first, Wikipedia as fallback.

import json
import urllib.parse
import urllib.request

import ollama

from config.settings import MODEL_NAME
from tools.safety import log_action

HEADERS = {"User-Agent": "FRIDAY-assistant/1.0 (personal project)"}


def _ddg_results(query):
    from ddgs import DDGS

    results = DDGS().text(query, max_results=5)
    return [
        f"{item.get('title', '')}: {item.get('body', '')}"
        for item in (results or [])
    ]


def _get_json(url):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def _wikipedia_results(query):
    search_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "srlimit": 1,
        }
    )
    hits = _get_json(search_url).get("query", {}).get("search", [])

    if not hits:
        return []

    title = hits[0]["title"]
    summary_url = (
        "https://en.wikipedia.org/api/rest_v1/page/summary/"
        + urllib.parse.quote(title.replace(" ", "_"))
    )
    extract = _get_json(summary_url).get("extract", "")

    return [f"Wikipedia - {title}: {extract}"] if extract else []


def _summarize(query, snippets):
    text = "\n".join(snippets)[:4000]

    try:
        response = ollama.chat(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Answer the question using ONLY the search results "
                        "provided. Reply in two or three short spoken "
                        "sentences, addressing the user as sir. If the "
                        "results do not contain the answer, say so. "
                        "Never invent facts."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Question: {query}\n\nSearch results:\n{text}",
                },
            ],
        )
        return response["message"]["content"].strip()
    except Exception:
        return "Sir, here is what I found: " + snippets[0][:300]


def search_web(query):
    query = query.strip()

    if not query:
        return "Sir, what should I search for?"

    snippets = []
    source = "ddgs"

    try:
        snippets = _ddg_results(query)
    except Exception as error:
        log_action("search", query, f"ddgs failed: {error}")

    if not snippets:
        source = "wikipedia"
        try:
            snippets = _wikipedia_results(query)
        except Exception as error:
            log_action("search", query, f"wikipedia failed: {error}")

    if not snippets:
        log_action("search", query, "no results")
        return (
            "Sir, I couldn't find anything for that search. "
            "Try rephrasing it, or check your internet connection."
        )

    log_action("search", query, f"ok via {source}")
    return _summarize(query, snippets)
