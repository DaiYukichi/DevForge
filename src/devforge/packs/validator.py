# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Validación de manifiestos ya leídos. Reúne todos los errores de un archivo (RF-02, RNF-10)."""

from __future__ import annotations

import datetime
import re
from pathlib import Path, PureWindowsPath
from typing import Any

from devforge.messages import msg
from devforge.packs.models import (
    STATUSES,
    SUPPORTED_SCHEMA_VERSIONS,
    Challenge,
    License,
    Pack,
)

_SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# Referencia de imagen de Docker: no puede empezar por «-» (inyección de argumentos, L1).
_IMAGE_REF = re.compile(
    r"[a-z0-9][a-z0-9._/-]*(:[A-Za-z0-9_][A-Za-z0-9._-]{0,127})?(@sha256:[a-f0-9]{64})?"
)


def is_safe_name(value: object) -> bool:
    """Un único componente de ruta seguro: letras, números, punto, guion y guion bajo."""
    return isinstance(value, str) and _SAFE_NAME.fullmatch(value) is not None


class _Checker:
    """Valida los campos de un mapa y acumula errores que nombran archivo y campo."""

    def __init__(self, file: str, data: dict[str, Any]) -> None:
        self.file = file
        self.data = data
        self.errors: list[str] = []

    def _missing(self, name: str) -> None:
        self.errors.append(msg("pack.error.missing_field", file=self.file, field=name))

    def _wrong_type(self, name: str, expected_key: str) -> None:
        self.errors.append(
            msg("pack.error.wrong_type", file=self.file, field=name, expected=msg(expected_key))
        )

    def _get(self, source: dict[str, Any], key: str, name: str, required: bool) -> Any:
        value = source.get(key)
        if value is None:
            if required:
                self._missing(name)
            return None
        return value

    def text(self, key: str, *, required: bool = True, source: dict[str, Any] | None = None,
             name: str | None = None) -> str | None:
        label = name or key
        value = self._get(self.data if source is None else source, key, label, required)
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            self._wrong_type(label, "pack.type.text")
            return None
        return value

    def text_list(self, key: str, *, required: bool = True) -> tuple[str, ...]:
        value = self._get(self.data, key, key, required)
        if value is None:
            return ()
        if not isinstance(value, list) or not all(
            isinstance(v, str) and v.strip() for v in value
        ):
            self._wrong_type(key, "pack.type.text_list")
            return ()
        return tuple(value)

    def positive_int(self, key: str) -> int | None:
        value = self._get(self.data, key, key, False)
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            self._wrong_type(key, "pack.type.positive_int")
            return None
        return value

    def boolean(self, key: str, *, default: bool = False) -> bool:
        value = self._get(self.data, key, key, False)
        if value is None:
            return default
        if not isinstance(value, bool):
            self._wrong_type(key, "pack.type.bool")
            return default
        return value

    def schema_version(self) -> None:
        value = self._get(self.data, "schema_version", "schema_version", True)
        if value is None:
            return
        if isinstance(value, bool) or not isinstance(value, int):
            self._wrong_type("schema_version", "pack.type.int")
        elif value not in SUPPORTED_SCHEMA_VERSIONS:
            supported = ", ".join(str(v) for v in SUPPORTED_SCHEMA_VERSIONS)
            self.errors.append(
                msg("pack.error.schema_version", file=self.file, found=value, supported=supported)
            )


def _safe_name(checker: _Checker, field: str, value: str) -> bool:
    if is_safe_name(value):
        return True
    checker.errors.append(
        msg("pack.error.unsafe_name", file=checker.file, field=field, value=value)
    )
    return False


def _safe_rel_path(checker: _Checker, field: str, value: str, base: Path, *, must_exist: bool) -> bool:
    """Comprueba que `value` es una ruta relativa que se queda dentro de `base` (RNF-04).

    Rechaza rutas absolutas, componentes «..», rutas que al resolver symlinks salen de `base` y,
    si `must_exist`, rutas que no existen. No lee ni ejecuta nada.
    """
    parts = re.split(r"[\\/]", value)
    if value.startswith(("/", "\\")) or PureWindowsPath(value).is_absolute() or Path(value).is_absolute():
        checker.errors.append(
            msg("pack.error.path_absolute", file=checker.file, field=field, value=value)
        )
        return False
    if ".." in parts:
        checker.errors.append(
            msg("pack.error.path_parent", file=checker.file, field=field, value=value)
        )
        return False
    target = base / value
    resolved_base = base.resolve()
    try:
        resolved = target.resolve()
    except (OSError, RuntimeError):
        checker.errors.append(
            msg("pack.error.path_outside", file=checker.file, field=field, value=value)
        )
        return False
    if resolved != resolved_base and resolved_base not in resolved.parents:
        checker.errors.append(
            msg("pack.error.path_outside", file=checker.file, field=field, value=value)
        )
        return False
    if must_exist and not resolved.exists():
        checker.errors.append(
            msg("pack.error.path_missing", file=checker.file, field=field, value=value)
        )
        return False
    return True


def validate_pack(data: dict[str, Any], file: str, root: Path) -> tuple[Pack | None, list[str]]:
    """Valida el contenido de pack.yaml. Devuelve el pack (sin retos) o la lista de errores."""
    c = _Checker(file, data)
    c.schema_version()
    pack_id = c.text("id")
    name = c.text("name")
    language = c.text("language")
    image = c.text("image")
    if pack_id is not None:
        _safe_name(c, "id", pack_id)
    if image is not None and _IMAGE_REF.fullmatch(image) is None:
        c.errors.append(msg("pack.error.bad_image", file=file, value=image))

    code_license = content_license = None
    raw_license = data.get("license")
    if raw_license is None:
        c.errors.append(msg("pack.error.missing_field", file=file, field="license.code"))
        c.errors.append(msg("pack.error.missing_field", file=file, field="license.content"))
    elif not isinstance(raw_license, dict):
        c.errors.append(
            msg("pack.error.wrong_type", file=file, field="license", expected=msg("pack.type.mapping"))
        )
    else:
        code_license = c.text("code", source=raw_license, name="license.code")
        content_license = c.text("content", source=raw_license, name="license.content")

    status = c.text("status")
    if status is not None and status not in STATUSES:
        c.errors.append(
            msg("pack.error.bad_value", file=file, field="status", value=status,
                allowed=" | ".join(STATUSES))
        )
        status = None

    last_reviewed = _date(c, "last_reviewed")
    requires = c.text_list("requires", required=False)
    conflicts = c.text_list("conflicts", required=False)
    modules = c.text_list("modules")
    for module in modules:
        _safe_name(c, "modules", module)
    build = c.text("build", required=False)
    if build is not None and not _safe_rel_path(c, "build", build, root, must_exist=True):
        build = None
    allow_local = c.boolean("allow_local")

    if c.errors:
        return None, c.errors
    assert pack_id and name and language and image and code_license and content_license
    assert status and last_reviewed
    return (
        Pack(
            id=pack_id, name=name, language=language, image=image,
            license=License(code=code_license, content=content_license),
            status=status, last_reviewed=last_reviewed, modules=modules, root=root,
            requires=requires, conflicts=conflicts, build=build,
            allow_local=allow_local,
        ),
        [],
    )


def _date(c: _Checker, key: str) -> datetime.date | None:
    value = c._get(c.data, key, key, True)
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        c._wrong_type(key, "pack.type.date")
        return None
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            pass
    c._wrong_type(key, "pack.type.date")
    return None


def validate_challenge(
    data: dict[str, Any], file: str, directory: Path, expected_module: str
) -> tuple[Challenge | None, list[str]]:
    """Valida el contenido de un challenge.yaml dentro de la carpeta de su módulo."""
    c = _Checker(file, data)
    c.schema_version()
    challenge_id = c.text("id")
    if challenge_id is not None:
        _safe_name(c, "id", challenge_id)
    title = c.text("title")
    track = c.text("track")
    module = c.text("module")
    run = c.text("run")
    level = _level(c)
    skills = c.text_list("skills")
    prerequisites = c.text_list("prerequisites", required=False)
    minutes = c.positive_int("estimated_minutes")
    hints_file = c.text("hints_file", required=False)
    solution_file = c.text("solution_file", required=False)
    notes_template = c.text("notes_template", required=False)
    tests = c.text_list("tests", required=False)

    # hints/solución/plantilla: solo seguridad de ruta (pueden faltar aún); tests: deben existir.
    for field, value in (("hints_file", hints_file), ("solution_file", solution_file),
                         ("notes_template", notes_template)):
        if value is not None:
            _safe_rel_path(c, field, value, directory, must_exist=False)
    for entry in tests:
        if _safe_rel_path(c, "tests", entry, directory, must_exist=True):
            _check_tests_entry(c, entry, (hints_file, solution_file))

    if module is not None and module != expected_module:
        c.errors.append(
            msg("pack.error.module_mismatch", file=file, module=module, folder=expected_module)
        )
    if c.errors:
        return None, c.errors
    assert challenge_id and title and track and module and run
    return (
        Challenge(
            id=challenge_id, title=title, track=track, module=module, level=level, run=run,
            skills=skills, path=directory, prerequisites=prerequisites,
            estimated_minutes=minutes, hints_file=hints_file, solution_file=solution_file,
            notes_template=notes_template, tests=tests,
        ),
        [],
    )


def _rel_parts(value: str) -> tuple[str, ...]:
    return tuple(p for p in re.split(r"[\\/]", value) if p not in ("", "."))


def _check_tests_entry(c: _Checker, entry: str, private: tuple[str | None, ...]) -> None:
    """Un `tests` no puede ser el reto entero ni solaparse con la solución o las pistas (L9)."""
    parts = _rel_parts(entry)
    if not parts:
        c.errors.append(msg("pack.error.tests_bad_entry", file=c.file, value=entry))
        return
    for other in private:
        if other is None:
            continue
        other_parts = _rel_parts(other)
        shared = min(len(parts), len(other_parts))
        if other_parts and parts[:shared] == other_parts[:shared]:
            c.errors.append(
                msg("pack.error.tests_protected", file=c.file, value=entry, other=other)
            )


def _level(c: _Checker) -> tuple[str, ...]:
    value = c._get(c.data, "level", "level", True)
    if value is None:
        return ()
    if isinstance(value, str) and value.strip():
        return (value,)
    if isinstance(value, list) and value and all(isinstance(v, str) and v.strip() for v in value):
        return tuple(value)
    c._wrong_type("level", "pack.type.level")
    return ()
