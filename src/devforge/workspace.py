# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Copia de trabajo de un reto y su marcador `.devforge.yaml` (RF-03, RNF-10).

El motor no conoce el lenguaje del reto: copia archivos y escribe un marcador que `check` usa
para saber de qué reto es la carpeta. La carpeta original del pack nunca se modifica.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import yaml

from devforge.evidence import EvidenceError, connect, mastered_skills
from devforge.messages import msg
from devforge.packs.errors import PackError, RegistryError
from devforge.packs.loader import load_pack
from devforge.packs.models import CHALLENGE_FILE, Challenge, Pack
from devforge.packs.registry import Registry
from devforge.packs.validator import is_safe_name
from devforge.runner import copy_regular_file

MARKER_FILE = ".devforge.yaml"
NOTES_FILE = "NOTAS.md"
MARKER_SCHEMA_VERSION = 1
EXIT_OK = 0
EXIT_ERROR = 1


class WorkspaceError(Exception):
    """No se pudo crear o leer una copia de trabajo. El texto ya viene del catálogo."""


@dataclass(frozen=True)
class Marker:
    pack: str
    challenge: str
    root: Path  # carpeta que contiene el marcador


def find_challenge(challenge_id: str) -> tuple[Pack, Challenge]:
    """Busca el reto por id entre los packs instalados."""
    try:
        entries = Registry().entries()
    except RegistryError as exc:
        raise WorkspaceError(str(exc)) from exc
    for pack_id, root in sorted(entries.items()):
        try:
            pack = load_pack(root)
        except PackError:
            continue  # un pack roto no impide empezar retos de otros packs
        for challenge in pack.challenges:
            if challenge.id == challenge_id:
                return pack, challenge
    raise WorkspaceError(msg("start.error.unknown_challenge", id=challenge_id))


def _normalize(rel: str) -> PurePosixPath:
    return PurePosixPath(*[p for p in rel.replace("\\", "/").split("/") if p not in ("", ".")])


def _excluded(challenge: Challenge) -> list[PurePosixPath]:
    names = [CHALLENGE_FILE, challenge.solution_file, challenge.hints_file, challenge.notes_template]
    return [_normalize(n) for n in names if n]


def _is_excluded(rel: PurePosixPath, excluded: list[PurePosixPath]) -> bool:
    return any(rel == e or e in rel.parents for e in excluded)


def _copy_challenge(source: Path, dest: Path, excluded: list[PurePosixPath]) -> None:
    """Copia archivos regulares; no sigue ni copia enlaces simbólicos; no crea carpetas vacías."""
    for current, dirs, files in os.walk(source, followlinks=False):
        here = Path(current)
        rel_dir = PurePosixPath(here.relative_to(source).as_posix())
        dirs[:] = sorted(
            d for d in dirs
            if not (here / d).is_symlink() and not _is_excluded(rel_dir / d, excluded)
        )
        for name in sorted(files):
            src = here / name
            rel = rel_dir / name
            if src.is_symlink() or _is_excluded(rel, excluded):
                continue
            target = dest / Path(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)


def _write_notes(challenge: Challenge, folder: Path) -> None:
    """Crea NOTAS.md desde la plantilla del reto (RF-12), sin pisar un NOTAS.md que ya traiga el reto."""
    if not challenge.notes_template:
        return
    rel = _normalize(challenge.notes_template)
    base = challenge.path.resolve()
    source = (challenge.path / Path(*rel.parts)).resolve()
    if not rel.parts or ".." in rel.parts or base not in source.parents:
        return  # el validador ya rechaza estas rutas; segunda barrera
    target = folder / NOTES_FILE
    if source.is_file() and not target.exists():
        copy_regular_file(source, target)


def _write_marker(folder: Path, pack_id: str, challenge_id: str) -> None:
    payload = {
        "schema_version": MARKER_SCHEMA_VERSION,
        "pack": pack_id,
        "challenge": challenge_id,
    }
    (folder / MARKER_FILE).write_text(
        yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def create_workspace(pack: Pack, challenge: Challenge, parent: Path) -> Path:
    """Crea `parent/<id>` con la copia de trabajo. Todo o nada: no deja nada a medias."""
    dest = parent / challenge.id
    # Segunda barrera (H1): el destino es un único componente directamente bajo `parent`.
    if not is_safe_name(challenge.id) or dest.resolve().parent != parent.resolve():
        raise WorkspaceError(
            msg("start.error.failed", path=str(dest), detail=msg("start.error.unsafe_id"))
        )
    if dest.exists() or dest.is_symlink():
        raise WorkspaceError(msg("start.error.exists", path=str(dest)))
    tmp: Path | None = None
    try:
        tmp = Path(tempfile.mkdtemp(dir=parent, prefix=".devforge-tmp-"))
        tmp.chmod(0o755)  # mkdtemp crea 0700; la copia de trabajo es una carpeta normal del usuario
        _copy_challenge(challenge.path, tmp, _excluded(challenge))
        _write_notes(challenge, tmp)
        _write_marker(tmp, pack.id, challenge.id)
        os.rename(tmp, dest)
    except OSError as exc:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)
        raise WorkspaceError(msg("start.error.failed", path=str(dest), detail=str(exc))) from exc
    return dest


def read_marker(start: Path | None = None) -> Marker:
    """Busca `.devforge.yaml` en `start` (o la carpeta actual) y en sus carpetas superiores."""
    here = (start if start is not None else Path.cwd()).resolve()
    for folder in (here, *here.parents):
        candidate = folder / MARKER_FILE
        if candidate.is_file():
            return _parse_marker(candidate)
    raise WorkspaceError(msg("workspace.error.no_marker", marker=MARKER_FILE))


def _parse_marker(path: Path) -> Marker:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise WorkspaceError(
            msg("workspace.error.marker_invalid", file=str(path), detail=" ".join(str(exc).split()))
        ) from exc
    if not isinstance(data, dict):
        raise WorkspaceError(msg("workspace.error.marker_invalid", file=str(path), detail="-"))
    version = data.get("schema_version")
    if isinstance(version, bool) or version != MARKER_SCHEMA_VERSION:
        raise WorkspaceError(
            msg("workspace.error.marker_schema", file=str(path), found=version,
                supported=MARKER_SCHEMA_VERSION)
        )
    pack, challenge = data.get("pack"), data.get("challenge")
    for key, value in (("pack", pack), ("challenge", challenge)):
        if not is_safe_name(value):
            raise WorkspaceError(
                msg("workspace.error.marker_field", file=str(path), field=key)
            )
    assert isinstance(pack, str) and isinstance(challenge, str)
    return Marker(pack=pack, challenge=challenge, root=path.parent)


def start_challenge(challenge_id: str) -> int:
    """`devforge start <reto>` (RF-03)."""
    try:
        pack, challenge = find_challenge(challenge_id)
        dest = create_workspace(pack, challenge, Path.cwd())
    except WorkspaceError as exc:
        sys.stderr.write(str(exc) + "\n")
        return EXIT_ERROR
    missing = _unmastered(challenge)
    if missing:  # RF-09: avisa, no bloquea
        sys.stderr.write(msg("start.warn.prerequisites", skills=", ".join(missing)) + "\n")
    sys.stdout.write(msg("start.done", id=challenge.id, path=str(dest)) + "\n")
    return EXIT_OK


def _unmastered(challenge: Challenge) -> list[str]:
    """Prerrequisitos que aún no están dominados; si la evidencia no se puede leer, no avisa."""
    if not challenge.prerequisites:
        return []
    try:
        conn = connect()
        try:
            mastered = set(mastered_skills(conn))
        finally:
            conn.close()
    except EvidenceError:
        return []
    return [p for p in challenge.prerequisites if p not in mastered]
