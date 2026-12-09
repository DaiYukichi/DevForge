"""Utilidades para generar packs válidos en carpetas temporales durante las pruebas."""

from __future__ import annotations

import shutil
from pathlib import Path

import yaml

DEMO_PACK_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "packs" / "demo-pack"


def build_valid_packs(root: Path, count: int = 50) -> list[Path]:
    """Construye `count` packs válidos en `root` a partir de `demo-pack`, cada uno con id único."""
    root.mkdir(parents=True, exist_ok=True)
    width = max(2, len(str(max(count - 1, 0))))
    packs: list[Path] = []
    for index in range(count):
        pack_id = f"demo-pack-{index:0{width}d}"
        dest = root / pack_id
        shutil.copytree(DEMO_PACK_FIXTURE, dest)

        pack_manifest = dest / "pack.yaml"
        pack_data = yaml.safe_load(pack_manifest.read_text(encoding="utf-8"))
        pack_data["id"] = pack_id
        pack_data["name"] = f"Demo {index:0{width}d}"
        pack_manifest.write_text(
            yaml.safe_dump(pack_data, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

        for challenge_manifest in sorted(dest.glob("modules/*/challenges/*/challenge.yaml")):
            challenge_data = yaml.safe_load(challenge_manifest.read_text(encoding="utf-8"))
            challenge_data["id"] = f"{pack_id}-{challenge_data['id']}"
            challenge_manifest.write_text(
                yaml.safe_dump(challenge_data, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )

        packs.append(dest)
    return packs
