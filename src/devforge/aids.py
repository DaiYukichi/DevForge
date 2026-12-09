# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Ayudas de aprendizaje: pistas por niveles, solución y habilidades (RF-08, RF-10, RF-11).

El motor no conoce el lenguaje del reto: solo lee los archivos que el pack declara.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path, PureWindowsPath

from devforge.check import resolve_marker_challenge
from devforge.evidence import (
    Estado,
    EvidenceError,
    challenge_state,
    connect,
    hints_for,
    mark_skill,
    record_hint,
    record_solution_view,
)
from devforge.messages import msg
from devforge.packs.models import Challenge
from devforge.workspace import EXIT_ERROR, EXIT_OK, WorkspaceError, read_marker

_HEADING = re.compile(r"^## \S")
_FENCE = re.compile(r"^\s*(```|~~~)")
_YES = frozenset({"s", "si", "sí", "y", "yes"})


def read_pack_text(challenge: Challenge, rel: str) -> str:
    """Lee un archivo de texto del reto declarado por el pack; rechaza rutas que salen de su carpeta."""
    base = challenge.path.resolve()
    parts = re.split(r"[\\/]", rel)
    unsafe = (
        rel.startswith(("/", "\\")) or PureWindowsPath(rel).is_absolute() or ".." in parts
    )
    try:
        target = (base / rel).resolve()
    except (OSError, RuntimeError):
        unsafe = True
    else:
        unsafe = unsafe or base not in target.parents
    if unsafe:
        raise WorkspaceError(msg("aids.error.unsafe_path", path=rel))
    try:
        if not target.is_file():
            raise WorkspaceError(msg("aids.error.file_missing", path=rel))
        return target.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise WorkspaceError(msg("aids.error.unreadable", path=rel, detail=str(exc))) from exc


def split_hint_levels(text: str) -> list[str]:
    """Divide un archivo de pistas en niveles: cada encabezado `## …` abre un nivel, en orden."""
    levels: list[list[str]] = []
    fenced = False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        if not fenced and _HEADING.match(line):
            levels.append([line])
        elif levels:
            levels[-1].append(line)
    return ["\n".join(level).strip() for level in levels]


def run_hint(level: int, start: Path | None = None) -> int:
    """`devforge hint <n>` (RF-08): el nivel n solo se abre si ya se abrió el n−1."""
    try:
        marker = read_marker(start)
        _pack, challenge = resolve_marker_challenge(marker.pack, marker.challenge)
        if level < 1:
            raise WorkspaceError(msg("hint.error.level_low", level=level))
        if challenge.hints_file is None:
            raise WorkspaceError(msg("hint.error.no_hints", id=challenge.id))
        levels = split_hint_levels(read_pack_text(challenge, challenge.hints_file))
        if not levels:
            raise WorkspaceError(msg("hint.error.no_hints", id=challenge.id))
        if level > len(levels):
            raise WorkspaceError(msg("hint.error.out_of_range", level=level, total=len(levels)))
        conn = connect()
        try:
            opened = max((h.nivel for h in hints_for(conn, challenge.id)), default=0)
            if level > opened + 1:
                raise WorkspaceError(
                    msg("hint.error.skipped", level=level, previous=level - 1, next=opened + 1)
                )
            record_hint(conn, challenge.id, challenge.module, level)
        finally:
            conn.close()
    except (WorkspaceError, EvidenceError) as exc:
        sys.stderr.write(str(exc) + "\n")
        return EXIT_ERROR
    sys.stdout.write(msg("hint.title", level=level, total=len(levels), id=challenge.id) + "\n\n")
    sys.stdout.write(levels[level - 1] + "\n")
    return EXIT_OK


def _ask_confirmation() -> bool:
    """Pregunta sí/no con «no» por omisión; sin terminal interactivo, no pregunta y devuelve False."""
    if not sys.stdin.isatty():
        return False
    sys.stdout.write(msg("solution.prompt"))
    sys.stdout.flush()
    answer = sys.stdin.readline().strip().lower()
    return answer in _YES


def run_solution(confirm: bool = False, start: Path | None = None) -> int:
    """`devforge solution` (RF-11): solo si el reto está superado o tras confirmación explícita."""
    try:
        marker = read_marker(start)
        _pack, challenge = resolve_marker_challenge(marker.pack, marker.challenge)
        if challenge.solution_file is None:
            raise WorkspaceError(msg("solution.error.no_solution", id=challenge.id))
        conn = connect()
        try:
            passed = challenge_state(conn, challenge.id) == Estado.SUPERADO
            confirmed = confirm
            if not passed and not confirmed:
                sys.stderr.write(msg("solution.warning", id=challenge.id) + "\n")
                confirmed = _ask_confirmation()
            if not passed and not confirmed:
                raise WorkspaceError(msg("solution.error.not_confirmed", id=challenge.id))
            text = read_pack_text(challenge, challenge.solution_file)
            record_solution_view(conn, challenge.id, challenge.module, confirmed)
        finally:
            conn.close()
    except (WorkspaceError, EvidenceError) as exc:
        sys.stderr.write(str(exc) + "\n")
        return EXIT_ERROR
    sys.stdout.write(msg("solution.title", id=challenge.id) + "\n\n")
    sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return EXIT_OK


def run_skill_mark(skill: str) -> int:
    """`devforge skill mark <habilidad>` (RF-10)."""
    try:
        conn = connect()
        try:
            created = mark_skill(conn, skill.strip(), "manual")
        finally:
            conn.close()
    except EvidenceError as exc:
        sys.stderr.write(str(exc) + "\n")
        return EXIT_ERROR
    key = "skill.marked" if created else "skill.already"
    sys.stdout.write(msg(key, skill=skill.strip()) + "\n")
    return EXIT_OK
