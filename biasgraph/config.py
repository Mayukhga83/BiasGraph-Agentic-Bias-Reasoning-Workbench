from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


@lru_cache(maxsize=1)
def load_json(relative_path: str) -> dict[str, Any]:
    path = ROOT_DIR / relative_path
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


@lru_cache(maxsize=1)
def app_config() -> dict[str, Any]:
    return load_json("config/app_config.json")


@lru_cache(maxsize=1)
def model_config() -> dict[str, Any]:
    config = load_json("config/models.json")
    config = dict(config)
    config["evaluator_model"] = os.getenv(
        "BIASGRAPH_EVALUATOR_MODEL", config["evaluator_model"]
    )
    return config


def openai_api_key() -> str | None:
    """Read the key from environment or Streamlit secrets without adding a UI field."""
    key = os.getenv("OPENAI_API_KEY")
    if key:
        return key

    try:
        import streamlit as st

        return st.secrets.get("OPENAI_API_KEY")
    except Exception:
        return None
