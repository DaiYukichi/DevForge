# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Punto de entrada de la línea de comandos (RF-01..RF-11). Todos los comandos son stubs."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Iterable, Sequence
from typing import Any, NoReturn

from devforge.evidence import VALID_MODES
from devforge.messages import msg
from devforge.packs.commands import list_challenges, pack_add

PROG = "devforge"
EXIT_USAGE = 2


class _Formatter(argparse.HelpFormatter):
    def add_usage(self, usage: str | None, actions: Iterable[argparse.Action],
                  groups: Iterable[Any], prefix: str | None = None) -> None:
        super().add_usage(usage, actions, groups, msg("cli.usage_prefix") if prefix is None else prefix)


class _Parser(argparse.ArgumentParser):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("formatter_class", _Formatter)
        super().__init__(*args, **kwargs)
        self._optionals.title = msg("cli.options_title")
        self._positionals.title = msg("cli.positionals_title")

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        sys.stderr.write(msg("cli.error.usage", detail=message, prog=self.prog) + "\n")
        raise SystemExit(EXIT_USAGE)


def _hint_level(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(msg("cli.error.not_int", value=value)) from None


def _add_help(parser: _Parser) -> None:
    parser.add_argument("-h", "--help", action="help", help=msg("cli.help_option"))


def _sub(sub: argparse._SubParsersAction[_Parser], name: str, help_key: str) -> _Parser:
    parser = sub.add_parser(name, help=msg(help_key), description=msg(help_key), add_help=False)
    _add_help(parser)
    return parser


def build_parser() -> _Parser:
    parser = _Parser(
        prog=PROG, description=msg("cli.description"), epilog=msg("cli.epilog"), add_help=False
    )
    _add_help(parser)
    sub = parser.add_subparsers(dest="command", title=msg("cli.commands_title"), parser_class=_Parser)

    _sub(sub, "list", "cli.cmd.list")

    pack = _sub(sub, "pack", "cli.cmd.pack")
    pack_sub = pack.add_subparsers(dest="pack_command", parser_class=_Parser)
    pack_add = _sub(pack_sub, "add", "cli.cmd.pack_add")
    pack_add.add_argument("path", metavar="ruta", help=msg("cli.arg.path"))

    start = _sub(sub, "start", "cli.cmd.start")
    start.add_argument("challenge", metavar="reto", help=msg("cli.arg.challenge"))

    check = _sub(sub, "check", "cli.cmd.check")
    check.add_argument("--local", action="store_true", help=msg("cli.arg.local"))
    check.add_argument(
        "--modo", choices=sorted(VALID_MODES, reverse=True), default="practica", help=msg("cli.arg.mode")
    )

    hint = _sub(sub, "hint", "cli.cmd.hint")
    hint.add_argument("level", metavar="n", type=_hint_level, help=msg("cli.arg.hint_level"))

    _sub(sub, "progress", "cli.cmd.progress")

    skill = _sub(sub, "skill", "cli.cmd.skill")
    skill_sub = skill.add_subparsers(dest="skill_command", parser_class=_Parser)
    skill_mark = _sub(skill_sub, "mark", "cli.cmd.skill_mark")
    skill_mark.add_argument("skill", metavar="habilidad", help=msg("cli.arg.skill"))

    solution = _sub(sub, "solution", "cli.cmd.solution")
    solution.add_argument("--confirmar", action="store_true", help=msg("cli.arg.confirm"))
    return parser


def _command_name(args: argparse.Namespace) -> str | None:
    command: str | None = args.command
    if command == "pack":
        return "pack add" if args.pack_command == "add" else None
    if command == "skill":
        return "skill mark" if args.skill_command == "mark" else None
    return command


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    name = _command_name(args)
    if name is None:
        sys.stderr.write(msg("cli.error.no_command", prog=PROG) + "\n")
        return EXIT_USAGE
    if name == "list":
        return list_challenges()
    if name == "pack add":
        return pack_add(args.path)
    if name == "start":
        from devforge.workspace import start_challenge

        return start_challenge(args.challenge)
    if name == "check" and not args.local:
        from devforge.check import run_check

        return run_check(modo=args.modo)
    if name == "hint":
        from devforge.aids import run_hint

        return run_hint(args.level)
    if name == "solution":
        from devforge.aids import run_solution

        return run_solution(args.confirmar)
    if name == "skill mark":
        from devforge.aids import run_skill_mark

        return run_skill_mark(args.skill)
    if name == "progress":
        from devforge.progress import run_progress

        return run_progress()
    sys.stderr.write(msg("cli.not_implemented", command=name) + "\n")
    return EXIT_USAGE
