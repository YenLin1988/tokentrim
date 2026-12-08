"""Deterministically bundle TokenTrim into a single executable CLI (`tokentrim.pyz`)."""

from __future__ import annotations

import os
import shutil
import stat
import tempfile
import zipapp
from pathlib import Path


def build(project_root: Path) -> Path:
    pkg_dir = project_root / "tokentrim"
    output = project_root / "tokentrim.pyz"

    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "stage"
        stage.mkdir()
        shutil.copytree(
            pkg_dir,
            stage / "tokentrim",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
        zipapp.create_archive(
            source=stage,
            target=output,
            interpreter="/usr/bin/env python3",
            main="tokentrim.cli:entrypoint",
            compressed=True,
        )

    mode = output.stat().st_mode
    output.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return output


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    built = build(root)
    print(f"Built single-file CLI: {built} ({built.stat().st_size} bytes)")
