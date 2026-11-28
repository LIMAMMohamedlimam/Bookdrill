"""Load versioned prompt templates from prompts/*.md.

Format: a front matter block (name, version), then "## system" and "## user" sections.
Placeholders are {{name}}; a missing value is an error, never silently empty.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from bookdrill.llm.base import Message

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"
_FRONT = re.compile(r"^---\n(.*?)\n---\n", re.S)
_SECTION = re.compile(r"^## (system|user)\s*$", re.M)
_VAR = re.compile(r"\{\{(\w+)\}\}")


class PromptError(Exception):
    pass


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    system: str
    user: str

    @property
    def id(self) -> str:
        """Stored with every item; part of the cache key."""
        return f"{self.name}@{self.version}"

    def render(self, **values: str) -> list[Message]:
        def fill(template: str) -> str:
            def sub(m: re.Match[str]) -> str:
                key = m.group(1)
                if key not in values:
                    raise PromptError(f"prompt {self.name}: no value for {{{{{key}}}}}")
                return values[key]

            return _VAR.sub(sub, template).strip()

        return [Message("system", fill(self.system)), Message("user", fill(self.user))]


def parse_prompt(text: str, fallback_name: str) -> Prompt:
    meta: dict[str, str] = {}
    m = _FRONT.match(text)
    if m:
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        text = text[m.end() :]
    parts = _SECTION.split(text)
    sections = {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}
    if "system" not in sections or "user" not in sections:
        raise PromptError(f"prompt {fallback_name}: needs '## system' and '## user' sections")
    return Prompt(
        meta.get("name", fallback_name),
        meta.get("version", "1"),
        sections["system"],
        sections["user"],
    )


@cache
def load_prompt(name: str, directory: Path = PROMPTS_DIR) -> Prompt:
    path = directory / f"{name}.md"
    if not path.exists():
        raise PromptError(f"prompt file not found: {path}")
    return parse_prompt(path.read_text(), name)
