"""Opt-in: one small structured call per configured provider.

LIVE_LLM=1 BOOKDRILL_CONFIG=config.yaml uv run pytest -m live
"""

import os

import pytest
from pydantic import BaseModel

from bookdrill.config import load_config
from bookdrill.llm.base import Message
from bookdrill.llm.router import LLMRouter

pytestmark = pytest.mark.live


class Pong(BaseModel):
    word: str


@pytest.mark.skipif(os.environ.get("LIVE_LLM") != "1", reason="set LIVE_LLM=1")
async def test_every_role_answers() -> None:
    config, _ = load_config()
    router = LLMRouter(config)
    try:
        for role in ("generate", "verify", "grade"):
            res = await router.structured(
                role, [Message("user", 'Reply with {"word": "pong"}.')], Pong
            )
            assert res.value is not None, f"{role}: {res.error}"
    finally:
        await router.aclose()
