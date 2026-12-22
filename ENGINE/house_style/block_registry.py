"""The one checked list of block names, meanings and directions (DATA/house_style/block_registry.json).

Every generator and check takes a block's meaning from here, so one symbol cannot mean two things.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

REGISTRY = Path(__file__).resolve().parents[2] / "DATA" / "house_style" / "block_registry.json"


@lru_cache(maxsize=1)
def load() -> dict[str, dict]:
    """Block name -> entry (role, facing, stretch, status ...)."""
    return json.loads(REGISTRY.read_text(encoding="utf-8"))["blocks"]


def role_of(name: str) -> str | None:
    """Role of a block, or None when the block is not in the list."""
    return load().get(name, {}).get("role")


def names_for(role: str) -> list[str]:
    return [n for n, e in load().items() if e["role"] == role]
