"""Pruebas de rendimiento de `devforge list` con 50 packs instalados (RNF-01)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from devforge.cli import main
from devforge.packs.loader import load_pack
from helpers_packs import build_valid_packs


def test_rnf01_fifty_generated_packs_are_valid_with_unique_ids(tmp_path: Path) -> None:
    packs = build_valid_packs(tmp_path / "packs", count=50)
    assert len(packs) == 50
    loaded_ids = [load_pack(pack).id for pack in packs]
    assert len(set(loaded_ids)) == 50


def test_rnf01_list_50_packs_under_one_second(
    tmp_path: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    packs = build_valid_packs(tmp_path / "packs", count=50)
    for pack in packs:
        assert main(["pack", "add", str(pack)]) == 0
    capsys.readouterr()

    started = time.perf_counter()
    exit_code = main(["list"])
    elapsed = time.perf_counter() - started

    out = capsys.readouterr().out
    with capsys.disabled():
        print(f"\n[RNF-01] packs=50 challenges=100 list={elapsed:.4f}s")

    assert exit_code == 0
    assert out.count("demo-01-suma") == 50
    assert out.count("demo-02-lista") == 50
    assert elapsed < 1.0, f"devforge list con 50 packs tardó {elapsed:.4f} s (límite < 1.0 s)"
