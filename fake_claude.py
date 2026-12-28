"""A stand-in for Claude, so the project runs with no API key and no cost.

It isn't an AI: its "summary" is just the first sentence. But it's called like the real Claude
API and gives back the same kind of reply, so it could be swapped for the real one.
"""

import re
from types import SimpleNamespace

TEXT = re.compile(r"<text>\n(.*)\n</text>", re.DOTALL)
FIRST_SENTENCE = re.compile(r".+?[.!?](?=\s|$)", re.DOTALL)


class FakeClaude:
    def __init__(self):
        self.messages = self  # So it's called like the real one: claude.messages.create(...)

    async def create(self, *, model: str, max_tokens: int, system: str, messages: list):
        prompt = messages[-1]["content"]
        found = TEXT.search(prompt)
        text = (found[1] if found else prompt).strip()
        sentence = FIRST_SENTENCE.match(text)
        summary = sentence[0] if sentence else text
        return SimpleNamespace(model=model, content=[SimpleNamespace(type="text", text=summary)])
