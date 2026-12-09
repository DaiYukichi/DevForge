# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Catálogo de mensajes del motor (RNF-09). Texto fuera del código."""

from __future__ import annotations

from functools import lru_cache
from importlib import resources
from typing import Any

import yaml

CATALOG_SCHEMA_VERSION = 1
DEFAULT_LOCALE = "es"


class MessageError(KeyError):
    """Error del catálogo de mensajes (clave o parámetro ausente)."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


@lru_cache(maxsize=None)
def load_catalog(locale: str = DEFAULT_LOCALE) -> dict[str, str]:
    """Carga y valida el catálogo del idioma indicado."""
    name = f"{locale}.yaml"
    try:
        text = resources.files(__package__).joinpath(name).read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise MessageError(
            f"No existe el catálogo de mensajes «{name}». Reinstala DevForge."
        ) from exc
    data: Any = yaml.safe_load(text)
    if not isinstance(data, dict) or data.get("schema_version") != CATALOG_SCHEMA_VERSION:
        raise MessageError(
            f"El catálogo «{name}» tiene una schema_version no soportada "
            f"(se esperaba {CATALOG_SCHEMA_VERSION}). Actualiza DevForge."
        )
    messages = data.get("messages")
    if not isinstance(messages, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in messages.items()
    ):
        raise MessageError(
            f"El catálogo «{name}» no tiene una sección «messages» válida. Reinstala DevForge."
        )
    return dict(messages)


def msg(key: str, **params: object) -> str:
    """Devuelve el mensaje de la clave, con los parámetros aplicados."""
    catalog = load_catalog()
    try:
        template = catalog[key]
    except KeyError:
        raise MessageError(
            f"Falta la clave de mensaje «{key}» en el catálogo. "
            "Añádela a messages/es.yaml."
        ) from None
    try:
        return template.format(**params)
    except KeyError as exc:
        raise MessageError(
            f"Falta el parámetro {exc} para el mensaje «{key}». "
            "Pásalo como argumento de msg()."
        ) from None
