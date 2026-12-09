# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Lógica de `devforge pack add` y `devforge list` (RF-01, RF-02)."""

from __future__ import annotations

import sys
from pathlib import Path

from devforge.messages import msg
from devforge.packs.errors import PackError, RegistryError
from devforge.packs.loader import load_pack
from devforge.packs.models import Challenge
from devforge.packs.registry import Registry

EXIT_OK = 0
EXIT_ERROR = 1


def pack_add(path: str) -> int:
    try:
        pack = load_pack(Path(path).expanduser())
        updated = Registry().add(pack.id, pack.root)
    except (PackError, RegistryError) as exc:
        sys.stderr.write(msg("pack.add.failed", detail=str(exc)) + "\n")
        return EXIT_ERROR
    key = "pack.add.updated" if updated else "pack.add.added"
    sys.stdout.write(
        msg(key, id=pack.id, modules=len(pack.modules), challenges=len(pack.challenges),
            path=str(pack.root)) + "\n"
    )
    return EXIT_OK


def _challenge_line(challenge: Challenge) -> str:
    level = ", ".join(challenge.level)
    if challenge.estimated_minutes is None:
        return msg("list.challenge_no_time", id=challenge.id, title=challenge.title, level=level)
    return msg("list.challenge", id=challenge.id, title=challenge.title, level=level,
               minutes=challenge.estimated_minutes)


def list_challenges() -> int:
    """Imprime track > módulo > reto, solo texto, sin depender del color (RNF-08)."""
    try:
        entries = Registry().entries()
    except RegistryError as exc:
        sys.stderr.write(str(exc) + "\n")
        return EXIT_ERROR

    tree: dict[str, dict[str, list[Challenge]]] = {}
    for pack_id, root in sorted(entries.items()):
        try:
            pack = load_pack(root)
        except PackError as exc:
            sys.stderr.write(msg("list.pack_skipped", id=pack_id, path=str(root), detail=str(exc)) + "\n")
            continue
        for challenge in pack.challenges:
            tree.setdefault(challenge.track, {}).setdefault(challenge.module, []).append(challenge)

    if not tree:
        sys.stdout.write(msg("list.empty") + "\n")
        return EXIT_OK
    lines: list[str] = []
    for track, modules in sorted(tree.items()):
        lines.append(msg("list.track", track=track))
        for module, challenges in sorted(modules.items()):
            lines.append(msg("list.module", module=module))
            lines.extend(_challenge_line(c) for c in sorted(challenges, key=lambda c: c.id))
    sys.stdout.write("\n".join(lines) + "\n")
    return EXIT_OK
