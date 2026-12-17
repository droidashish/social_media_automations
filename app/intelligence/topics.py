from pathlib import Path
from typing import Any

import yaml

TOPICS_CONFIG = Path(__file__).resolve().parents[2] / "config" / "topics.yaml"


def configured_categories() -> list[dict[str, Any]]:
    config: dict[str, Any] = yaml.safe_load(TOPICS_CONFIG.read_text()) or {}
    return config.get("categories", [])
