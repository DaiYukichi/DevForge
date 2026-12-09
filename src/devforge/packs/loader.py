# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Lectura de un pack desde disco. Solo se leen manifiestos YAML con un SafeLoader (RNF-04)."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from devforge.messages import msg
from devforge.packs.errors import PackError
from devforge.packs.models import CHALLENGE_FILE, PACK_FILE, Challenge, Pack
from devforge.packs.validator import validate_challenge, validate_pack

_BOOL_TAG = "tag:yaml.org,2002:bool"


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader estricto (L1): solo `true`/`false` son booleanos y las claves repetidas se rechazan.

    PyYAML (YAML 1.1) convierte `yes`, `on`, etc. en `True`; aquí quedan como texto y el validador
    los rechaza. Las claves duplicadas darían en silencio el último valor.
    """

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            try:
                duplicate = key in seen
                seen.add(key)
            except TypeError:  # clave no hashable: la rechaza el constructor base
                break
            if duplicate:
                raise yaml.constructor.ConstructorError(
                    None, None, msg("pack.error.duplicate_key", name=str(key)), key_node.start_mark
                )
        return super().construct_mapping(node, deep)


_StrictLoader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != _BOOL_TAG]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_StrictLoader.add_implicit_resolver(
    _BOOL_TAG, re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF")
)
_Loader: Any = _StrictLoader


def _read_yaml(path: Path, label: str) -> tuple[dict[str, Any] | None, str | None]:
    """Lee un manifiesto. Devuelve (datos, None) o (None, mensaje de error)."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, msg("pack.error.file_missing", file=label)
    except (OSError, UnicodeDecodeError) as exc:
        return None, msg("pack.error.unreadable", file=label, detail=str(exc))
    try:
        data = yaml.load(text, Loader=_Loader)  # noqa: S506 - SafeLoader/CSafeLoader only
    except yaml.YAMLError as exc:
        return None, msg("pack.error.yaml_invalid", file=label, detail=" ".join(str(exc).split()))
    if not isinstance(data, dict):
        return None, msg("pack.error.not_mapping", file=label)
    return data, None


def _inside(folder: Path, root: Path) -> bool:
    """True si `folder`, resueltos los enlaces simbólicos, queda dentro de la raíz del pack."""
    try:
        return folder.resolve().is_relative_to(root)
    except (OSError, RuntimeError):
        return False


def load_pack(root: Path) -> Pack:
    """Carga y valida el pack de la carpeta `root`. Lanza PackError con todos los fallos."""
    root = root.resolve()
    if not root.is_dir():
        raise PackError(str(root), [msg("pack.error.not_a_folder", path=str(root))])

    data, error = _read_yaml(root / PACK_FILE, PACK_FILE)
    if error or data is None:
        raise PackError(str(root), [error or msg("pack.error.not_mapping", file=PACK_FILE)])
    pack, errors = validate_pack(data, PACK_FILE, root)
    if pack is None:
        raise PackError(str(root), errors)

    challenges: list[Challenge] = []
    seen: dict[str, str] = {}
    for module in pack.modules:
        module_dir = root / "modules" / module / "challenges"
        label_dir = f"modules/{module}/challenges"
        if not module_dir.is_dir():
            errors.append(msg("pack.error.module_missing", module=module, folder=label_dir))
            continue
        if not _inside(module_dir, root):
            errors.append(msg("pack.error.folder_outside", folder=label_dir))
            continue
        for directory in sorted(p for p in module_dir.iterdir() if p.is_dir()):
            if not _inside(directory, root):
                errors.append(msg("pack.error.folder_outside", folder=f"{label_dir}/{directory.name}"))
                continue
            label = f"{label_dir}/{directory.name}/{CHALLENGE_FILE}"
            cdata, cerror = _read_yaml(directory / CHALLENGE_FILE, label)
            if cerror or cdata is None:
                errors.append(cerror or msg("pack.error.not_mapping", file=label))
                continue
            challenge, cerrors = validate_challenge(cdata, label, directory, module)
            errors.extend(cerrors)
            if challenge is None:
                continue
            if challenge.id in seen:
                errors.append(
                    msg("pack.error.duplicate_challenge", file=label, id=challenge.id,
                        other=seen[challenge.id])
                )
                continue
            seen[challenge.id] = label
            challenges.append(challenge)
    if errors:
        raise PackError(str(root), errors)
    return replace(pack, challenges=tuple(challenges))
