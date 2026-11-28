"""App configuration: providers, roles, pricing and tunables, loaded from YAML.

Secrets never live here: a provider names the env var that holds its key.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

AdapterName = Literal["openai_compat", "anthropic", "gemini", "litellm", "fake"]
RoleName = Literal["generate", "verify", "grade"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProviderConfig(_Strict):
    adapter: AdapterName
    base_url: str | None = None
    api_key_env: str | None = None
    # Max parallel calls to this provider; None = llm.cloud_concurrency or llm.local_concurrency.
    concurrency: int | None = Field(default=None, ge=1)
    # Model used when this provider serves as a fallback for a role.
    default_model: str | None = None
    # openai_compat only. How to ask for JSON: "schema" (json_schema), "object" (json_object)
    # or "none" (schema in the prompt only). None = guess from base_url.
    json_mode: Literal["schema", "object", "none"] | None = None
    # openai_compat only. OpenAI's newer models want max_completion_tokens. None = guess.
    token_param: Literal["max_tokens", "max_completion_tokens"] | None = None

    @property
    def is_local(self) -> bool:
        url = self.base_url or ""
        return "localhost" in url or "127.0.0.1" in url

    def api_key(self) -> str | None:
        return os.environ.get(self.api_key_env) if self.api_key_env else None

    def missing_key(self) -> bool:
        return bool(self.api_key_env) and not self.api_key()


class RoleConfig(_Strict):
    provider: str
    model: str
    # None = don't send it (some reasoning models only accept their default).
    temperature: float | None = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, ge=1)  # output tokens per call


class RolesConfig(_Strict):
    generate: RoleConfig
    verify: RoleConfig
    grade: RoleConfig
    fallback: list[str] = Field(default_factory=list)  # provider names, tried in order

    def get(self, role: RoleName) -> RoleConfig:
        role_config: RoleConfig = getattr(self, role)
        return role_config


class PriceConfig(_Strict):
    input: float = Field(ge=0.0)  # USD per 1M input tokens
    output: float = Field(ge=0.0)  # USD per 1M output tokens


class ChunkingConfig(_Strict):
    min_tokens: int = Field(default=1500, ge=100)  # smaller sections are still one chunk
    max_tokens: int = Field(default=4000, ge=200)  # split sections longer than this
    overlap: float = Field(default=0.10, ge=0.0, le=0.5)  # fraction of a chunk repeated in the next
    min_section_tokens: int = Field(default=150, ge=0)  # shorter sections are not generated


class LLMConfig(_Strict):
    max_retries: int = Field(default=3, ge=0)  # retries on 429 / 5xx / timeout
    backoff_base_s: float = Field(default=1.0, ge=0.0)  # first retry delay, doubles each try
    backoff_max_s: float = Field(default=30.0, ge=0.0)  # cap on a single retry delay
    timeout_s: float = Field(default=120.0, gt=0.0)  # per-request timeout
    cloud_concurrency: int = Field(default=4, ge=1)  # parallel calls per cloud provider
    local_concurrency: int = Field(default=1, ge=1)  # parallel calls per local provider
    chars_per_token: float = Field(default=4.0, gt=0.0)  # token estimate when no tokenizer


class SessionConfig(_Strict):
    max_due_cards: int = Field(default=20, ge=1)  # due reviews per daily session
    desired_retention: float = Field(default=0.9, gt=0.5, lt=1.0)  # FSRS target recall probability
    new_lessons_per_day: int = Field(default=1, ge=0)  # offered by Today; more on request


class JobsConfig(_Strict):
    spend_cap_usd: float = Field(default=3.0, ge=0.0)  # a job stops before spending more
    concurrency: int = Field(default=4, ge=1)  # chunks generated in parallel per job


class IncidentsConfig(_Strict):
    per_chapter: int = Field(default=1, ge=0, le=2)  # scenarios per chapter; 0 turns them off
    min_chapter_tokens: int = Field(default=1500, ge=0)  # smaller chapters get none
    max_input_tokens: int = Field(default=24000, ge=1000)  # chapter text sent, trimmed per section
    output_tokens: int = Field(default=2500, ge=1)  # expected output, for estimates
    verify_output_tokens: int = Field(default=400, ge=1)  # expected verify output, for estimates


class PlacementConfig(_Strict):
    max_questions: int = Field(default=8, ge=1)  # per chapter placement quiz
    per_lesson: int = Field(default=1, ge=1)  # questions sampled from each lesson


class EstimateConfig(_Strict):
    generate_output_tokens: int = Field(default=2200, ge=1)  # expected output per chunk
    verify_output_tokens: int = Field(default=900, ge=1)  # expected verify output per chunk
    fix_rate: float = Field(default=0.15, ge=0.0, le=1.0)  # share of chunks needing a fix call


class AppConfig(_Strict):
    providers: dict[str, ProviderConfig]
    roles: RolesConfig
    pricing: dict[str, PriceConfig] = Field(default_factory=dict)  # keyed by model id
    prompt_overrides: dict[str, dict[str, str]] = Field(
        default_factory=dict
    )  # provider → prompt name → text appended
    chunking: ChunkingConfig = Field(default_factory=ChunkingConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    session: SessionConfig = Field(default_factory=SessionConfig)
    jobs: JobsConfig = Field(default_factory=JobsConfig)
    estimate: EstimateConfig = Field(default_factory=EstimateConfig)
    incidents: IncidentsConfig = Field(default_factory=IncidentsConfig)
    placement: PlacementConfig = Field(default_factory=PlacementConfig)
    data_dir: str = "data"  # SQLite file and uploaded books, relative to the config file
    auth_token_env: str | None = None  # env var holding a shared token; unset = no auth

    @model_validator(mode="after")
    def _check_references(self) -> AppConfig:
        for role_name in ("generate", "verify", "grade"):
            role = self.roles.get(role_name)
            if role.provider not in self.providers:
                raise ValueError(
                    f"roles.{role_name}.provider '{role.provider}' is not defined under providers"
                )
        for name in self.roles.fallback:
            if name not in self.providers:
                raise ValueError(f"roles.fallback entry '{name}' is not defined under providers")
        if self.chunking.min_tokens > self.chunking.max_tokens:
            raise ValueError("chunking.min_tokens must be <= chunking.max_tokens")
        return self

    def price(self, model: str) -> PriceConfig | None:
        return self.pricing.get(model)

    def auth_token(self) -> str | None:
        return os.environ.get(self.auth_token_env) if self.auth_token_env else None


class ConfigError(Exception):
    """The config file is missing or invalid; the message names the bad key."""


def default_config_path() -> Path:
    env = os.environ.get("BOOKDRILL_CONFIG")
    if env:
        return Path(env)
    for name in ("config.yaml", "config.example.yaml"):
        if Path(name).exists():
            return Path(name)
    return Path("config.yaml")


def load_config(path: Path | None = None) -> tuple[AppConfig, Path]:
    """Load and validate the config. Returns the config and the resolved data dir."""
    path = path or default_config_path()
    if not path.exists():
        raise ConfigError(
            f"Config file not found: {path}. Copy config.example.yaml to config.yaml."
        )
    try:
        raw = yaml.safe_load(path.read_text()) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path}: not valid YAML ({exc})") from exc
    try:
        config = AppConfig.model_validate(raw)
    except ValidationError as exc:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in err['loc']) or '(root)'}: {err['msg']}"
            for err in exc.errors()
        )
        raise ConfigError(f"{path}: {problems}") from exc
    data_dir = Path(os.environ.get("BOOKDRILL_DATA_DIR") or (path.parent / config.data_dir))
    return config, data_dir
