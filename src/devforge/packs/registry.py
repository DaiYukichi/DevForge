# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Registro de packs instalados, en la carpeta de datos del usuario (RF-02, RNF-05, RNF-10).

El MVP registra la ruta del pack; no copia su contenido.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from devforge.messages import msg
from devforge.packs.errors import RegistryError

HOME_ENV = "DEVFORGE_HOME"
REGISTRY_FILE = "packs.yaml"
REGISTRY_SCHEMA_VERSION = 1


def data_dir() -> Path:
    """Carpeta de datos de DevForge: DEVFORGE_HOME, o la carpeta de datos del usuario."""
    override = os.environ.get(HOME_ENV)
    if override:
        return Path(override).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return base / "devforge"


class Registry:
    """Lista de packs instalados: id -> ruta absoluta."""

    def __init__(self, directory: Path | None = None) -> None:
        self.path = (directory if directory is not None else data_dir()) / REGISTRY_FILE

    def entries(self) -> dict[str, Path]:
        if not self.path.exists():
            return {}
        try:
            data: Any = yaml.safe_load(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
            raise RegistryError(
                msg("registry.error.unreadable", file=str(self.path), detail=" ".join(str(exc).split()))
            ) from exc
        if not isinstance(data, dict):
            raise RegistryError(msg("registry.error.invalid", file=str(self.path)))
        version = data.get("schema_version")
        if version != REGISTRY_SCHEMA_VERSION:
            raise RegistryError(
                msg("registry.error.schema_version", file=str(self.path), found=version,
                    supported=REGISTRY_SCHEMA_VERSION)
            )
        packs = data.get("packs")
        if not isinstance(packs, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in packs.items()
        ):
            raise RegistryError(msg("registry.error.invalid", file=str(self.path)))
        return {k: Path(v) for k, v in packs.items()}

    def add(self, pack_id: str, root: Path) -> bool:
        """Registra el pack. Devuelve True si ya estaba y se actualizó su ruta."""
        entries = self.entries()
        existed = pack_id in entries
        entries[pack_id] = root
        self._write(entries)
        return existed

    def _write(self, entries: dict[str, Path]) -> None:
        payload = {
            "schema_version": REGISTRY_SCHEMA_VERSION,
            "packs": {k: str(v) for k, v in sorted(entries.items())},
        }
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
            os.replace(tmp, self.path)  # escritura atómica: un corte no deja el registro a medias
        except OSError as exc:
            raise RegistryError(
                msg("registry.error.unwritable", file=str(self.path), detail=str(exc))
            ) from exc
