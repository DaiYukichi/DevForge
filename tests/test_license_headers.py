import ast
from pathlib import Path

from devforge.messages import load_catalog

SRC = Path(__file__).resolve().parent.parent / "src"
HEADER = (
    "# SPDX-License-Identifier: AGPL-3.0-or-later\n"
    "# Copyright (C) DevForge contributors\n"
)


def test_rnf13_every_source_file_has_agpl_header() -> None:
    files = list(SRC.rglob("*.py"))
    assert files
    for path in files:
        assert path.read_text(encoding="utf-8").startswith(HEADER), path


def _msg_keys(tree: ast.AST) -> list[str]:
    keys: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "msg"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            keys.append(node.args[0].value)
    return keys


def test_rnf09_every_literal_msg_key_exists_in_catalog() -> None:
    catalog = load_catalog()
    used = [k for p in SRC.rglob("*.py") for k in _msg_keys(ast.parse(p.read_text("utf-8")))]
    assert used
    missing = sorted(set(used) - set(catalog))
    assert not missing, missing


def test_rnf09_cli_has_no_user_facing_literals() -> None:
    tree = ast.parse((SRC / "devforge" / "cli.py").read_text("utf-8"))
    command_names = {"pack add", "skill mark"}  # program/subcommand names, not messages
    bad: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = getattr(node.func, "attr", getattr(node.func, "id", ""))
            if name == "msg":
                continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            v = node.value
            if v and (" " in v or any(c in v for c in "áéíóúñ«»")) and not v.startswith("SPDX"):
                bad.append(v)
    docstrings = {
        ast.get_docstring(n) for n in ast.walk(tree)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))
    }
    bad = [b for b in bad if b not in docstrings and b != "\n" and b not in command_names]
    assert not bad, bad
