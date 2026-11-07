# -*- coding: utf-8 -*-
"""Exclusive export file creation shared by local entry points."""
from __future__ import annotations

from pathlib import Path


def write_export(path: Path, content: str, encoding: str) -> Path:
    """Write content to a new file, adding a numbered suffix on collision."""
    path.parent.mkdir(parents=True, exist_ok=True)
    index = 1
    while True:
        target = path if index == 1 else path.with_name(
            f"{path.stem}.{index}{path.suffix}")
        try:
            with target.open("x", encoding=encoding, newline="") as stream:
                stream.write(content)
            return target
        except FileExistsError:
            index += 1
