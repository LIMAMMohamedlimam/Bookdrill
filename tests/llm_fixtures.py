"""Serve recorded provider responses to adapters through httpx.MockTransport.

RECORD_LLM=1 forwards requests to the real provider and saves the responses instead.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx

FIXTURES = Path(__file__).parent / "fixtures" / "llm"


class FixtureTransport(httpx.AsyncBaseTransport):
    def __init__(self, adapter: str, case: str) -> None:
        self.path = FIXTURES / adapter / f"{case}.json"
        self.record = os.environ.get("RECORD_LLM") == "1"
        self.requests: list[httpx.Request] = []
        self._recorded: list[dict[str, Any]] = []
        self._real = httpx.AsyncHTTPTransport() if self.record else None
        if not self.record:
            if not self.path.exists():
                raise AssertionError(f"No recording at {self.path}; record it with RECORD_LLM=1")
            self.responses: list[dict[str, Any]] = json.loads(self.path.read_text())["responses"]

    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(r.content) if r.content else {} for r in self.requests]

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self._real is not None:
            response = await self._real.handle_async_request(request)
            await response.aread()
            self._recorded.append({"status": response.status_code, "json": response.json()})
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"responses": self._recorded}, indent=2) + "\n")
            return response
        if not self.responses:
            raise AssertionError(f"{self.path.name}: more requests than recorded responses")
        r = self.responses.pop(0)
        return httpx.Response(r["status"], json=r["json"], headers=r.get("headers", {}))
