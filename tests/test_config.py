import re
from pathlib import Path

import pytest

from bookdrill.config import AppConfig, ConfigError, load_config

REPO = Path(__file__).parent.parent


def test_example_config_is_valid() -> None:
    config, data_dir = load_config(REPO / "config.example.yaml")
    assert config.roles.generate.provider == "deepseek"
    assert data_dir == REPO / "data"


def test_role_pointing_at_missing_provider_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "c.yaml"
    path.write_text(
        "providers: {a: {adapter: fake}}\n"
        "roles:\n"
        "  generate: {provider: a, model: m}\n"
        "  verify: {provider: nope, model: m}\n"
        "  grade: {provider: a, model: m}\n"
    )
    with pytest.raises(ConfigError, match=re.escape("roles.verify.provider 'nope'")):
        load_config(path)


def test_unknown_key_names_the_key(tmp_path: Path) -> None:
    path = tmp_path / "c.yaml"
    path.write_text(
        "providers: {a: {adapter: fake, colour: red}}\n"
        "roles:\n"
        "  generate: {provider: a, model: m}\n"
        "  verify: {provider: a, model: m}\n"
        "  grade: {provider: a, model: m}\n"
    )
    with pytest.raises(ConfigError, match=re.escape("providers.a.colour")):
        load_config(path)


def test_missing_file_says_what_to_do(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=re.escape("Copy config.example.yaml")):
        load_config(tmp_path / "missing.yaml")


def test_missing_key_is_reported_not_fatal(monkeypatch: pytest.MonkeyPatch) -> None:
    config = AppConfig.model_validate(
        {
            "providers": {"c": {"adapter": "anthropic", "api_key_env": "BD_TEST_KEY"}},
            "roles": {r: {"provider": "c", "model": "m"} for r in ("generate", "verify", "grade")},
        }
    )
    monkeypatch.delenv("BD_TEST_KEY", raising=False)
    assert config.providers["c"].missing_key()
    monkeypatch.setenv("BD_TEST_KEY", "x")
    assert not config.providers["c"].missing_key()
