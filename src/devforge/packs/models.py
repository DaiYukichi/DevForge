# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Modelos de datos de un pack (sección 6 del SRS). Solo datos: nada se ejecuta."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED_SCHEMA_VERSIONS = (1,)
PACK_FILE = "pack.yaml"
CHALLENGE_FILE = "challenge.yaml"
STATUSES = ("activo", "en-revision", "obsoleto")


@dataclass(frozen=True)
class License:
    code: str
    content: str


@dataclass(frozen=True)
class Challenge:
    id: str
    title: str
    track: str
    module: str
    level: tuple[str, ...]
    run: str
    skills: tuple[str, ...]
    path: Path
    prerequisites: tuple[str, ...] = ()
    estimated_minutes: int | None = None
    hints_file: str | None = None
    solution_file: str | None = None
    notes_template: str | None = None
    tests: tuple[str, ...] = ()


@dataclass(frozen=True)
class Pack:
    id: str
    name: str
    language: str
    image: str
    license: License
    status: str
    last_reviewed: datetime.date
    modules: tuple[str, ...]
    root: Path
    requires: tuple[str, ...] = ()
    conflicts: tuple[str, ...] = ()
    build: str | None = None
    allow_local: bool = False
    challenges: tuple[Challenge, ...] = field(default=())
