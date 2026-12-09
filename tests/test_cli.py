import pytest

from devforge.cli import main
from devforge.messages import msg

COMMANDS = ["list", "pack", "start", "check", "hint", "progress", "skill", "solution"]

def test_rnf09_help_lists_eight_subcommands_in_spanish(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for command in COMMANDS:
        assert command in out
    assert msg("cli.description") in out
    assert msg("cli.cmd.start") in out


def test_rf05_check_local_parses() -> None:
    from devforge.cli import build_parser

    assert build_parser().parse_args(["check", "--local"]).local is True
    assert build_parser().parse_args(["check"]).local is False
    args = build_parser().parse_args(["check", "--local", "--modo", "evaluacion"])
    assert args.local is True and args.modo == "evaluacion"


def test_rnf08_missing_command_says_what_to_do(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "devforge --help" in capsys.readouterr().err


def test_rnf08_bad_hint_level_is_spanish_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["hint", "x"])
    assert exc.value.code == 2
    assert "no es un número entero" in capsys.readouterr().err
