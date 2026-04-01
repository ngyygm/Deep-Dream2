"""Configuration loader for Deep-Dream2."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "default.yaml"


def _deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load configuration: defaults <- file <- env overrides."""
    # 1. Load defaults
    with open(_DEFAULT_CONFIG_PATH) as f:
        cfg = yaml.safe_load(f)

    # 2. Overlay file config
    path = Path(config_path) if config_path else Path(os.environ.get("DD_CONFIG", ""))
    if path and path.exists():
        with open(path) as f:
            file_cfg = yaml.safe_load(f) or {}
        cfg = _deep_merge(cfg, file_cfg)

    # 3. Env overrides (DD_DB_DSN, DD_LLM_API_KEY, etc.)
    if dsn := os.environ.get("DD_DB_DSN"):
        cfg.setdefault("database", {}).setdefault("postgres", {})["dsn"] = dsn
    if key := os.environ.get("DD_LLM_API_KEY"):
        cfg.setdefault("llm", {})["api_key"] = key
    if url := os.environ.get("DD_LLM_BASE_URL"):
        cfg.setdefault("llm", {})["base_url"] = url

    return cfg


# Singleton
_config: dict | None = None


def get_config() -> dict[str, Any]:
    global _config
    if _config is None:
        _config = load_config()
    return _config
