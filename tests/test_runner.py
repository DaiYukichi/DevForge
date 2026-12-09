"""Pruebas del ejecutor aislado que no necesitan Docker (RF-04, RNF-03, RNF-08)."""

import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from devforge import runner
from devforge.check import code_hash, run_check
from devforge.cli import main
from devforge.packs.loader import load_pack
from devforge.runner import RunnerError, parse_junit
from devforge.workspace import MARKER_FILE


def _fake_run(returncode: int = 0) -> Any:
    def fake(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(argv, returncode, b"", b"")

    return fake


def test_rf04_docker_missing_mentions_install_and_local(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner.shutil, "which", lambda _name: None)
    with pytest.raises(RunnerError) as exc:
        runner.ensure_docker()
    text = str(exc.value)
    assert "no está instalado" in text and "docs.docker.com" in text and "--local" in text


def test_rf04_daemon_down_says_to_start_docker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner.shutil, "which", lambda _name: "/usr/bin/docker")
    monkeypatch.setattr(runner.subprocess, "run", _fake_run(1))
    with pytest.raises(RunnerError, match="Arranca Docker"):
        runner.ensure_docker()


def _pack(tmp_path: Path, build: bool = True) -> Any:
    root = tmp_path / "pack"
    chal = root / "modules" / "m" / "challenges" / "c"
    chal.mkdir(parents=True)
    (root / "docker").mkdir()
    (root / "docker" / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
    manifest: dict[str, Any] = {
        "schema_version": 1, "id": "p", "name": "P", "language": "x", "image": "img:1",
        "license": {"code": "AGPL-3.0-or-later", "content": "CC-BY-SA-4.0"},
        "status": "activo", "last_reviewed": "2026-12-08", "modules": ["m"],
    }
    if build:
        manifest["build"] = "docker/Dockerfile"
    (root / "pack.yaml").write_text(yaml.safe_dump(manifest), encoding="utf-8")
    (chal / "challenge.yaml").write_text(
        yaml.safe_dump({"schema_version": 1, "id": "c", "title": "C", "track": "t", "module": "m",
                        "level": "junior", "run": "true", "skills": ["s"]}),
        encoding="utf-8",
    )
    return load_pack(root)


def test_rf04_image_missing_and_build_fails_says_connection_needed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[list[str]] = []

    def fake(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[bytes]:
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 1, b"", b"")

    monkeypatch.setattr(runner.subprocess, "run", fake)
    with pytest.raises(RunnerError, match="conexión"):
        runner.ensure_image(_pack(tmp_path))
    assert calls[0][:3] == ["docker", "image", "inspect"]
    assert calls[1][:2] == ["docker", "build"]
    assert "se construye una sola vez" in capsys.readouterr().out


def test_rf04_image_missing_without_build_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner.subprocess, "run", _fake_run(1))
    with pytest.raises(RunnerError, match="build"):
        runner.ensure_image(_pack(tmp_path, build=False))


def test_rf13_existing_image_is_never_built_or_pulled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    def fake(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[bytes]:
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, b"", b"")

    monkeypatch.setattr(runner.subprocess, "run", fake)
    runner.ensure_image(_pack(tmp_path))
    assert calls == [["docker", "image", "inspect", "img:1"]]


def test_rf04_check_outside_a_working_copy_says_to_use_start(
    tmp_path: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_check(tmp_path) == 1
    assert "devforge start" in capsys.readouterr().err


def _marker(folder: Path, pack: str, challenge: str) -> None:
    folder.mkdir(exist_ok=True)
    (folder / MARKER_FILE).write_text(
        yaml.safe_dump({"schema_version": 1, "pack": pack, "challenge": challenge}), encoding="utf-8"
    )


def test_rf04_marker_with_unknown_pack_is_a_clear_error(
    tmp_path: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _marker(tmp_path / "w", "no-existe", "c")
    assert run_check(tmp_path / "w") == 1
    err = capsys.readouterr().err
    assert "no-existe" in err and "devforge pack add" in err


def test_rf04_marker_with_unknown_challenge_is_a_clear_error(
    tmp_path: Path, devforge_home: Path, demo_pack: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["pack", "add", str(demo_pack)]) == 0
    _marker(tmp_path / "w", "demo-pack", "otro-reto")
    capsys.readouterr()
    assert run_check(tmp_path / "w") == 1
    err = capsys.readouterr().err
    assert "otro-reto" in err and "devforge list" in err


def _report(tmp_path: Path, text: str | bytes) -> Path:
    path = tmp_path / "report.xml"
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    return path


def test_rf04_junit_testsuites_root_sums_suites(tmp_path: Path) -> None:
    xml = (
        '<testsuites><testsuite tests="5" failures="1" errors="1" skipped="1"/>'
        '<testsuite tests="2" failures="0" errors="0" skipped="0"/></testsuites>'
    )
    assert parse_junit(_report(tmp_path, xml)) == (4, 2)


def test_rf04_junit_testsuite_root(tmp_path: Path) -> None:
    assert parse_junit(_report(tmp_path, '<testsuite tests="3" failures="3"/>')) == (0, 3)


def test_rf04_junit_falls_back_to_counting_testcases(tmp_path: Path) -> None:
    xml = (
        "<testsuite><testcase/><testcase><failure/></testcase>"
        "<testcase><error/></testcase><testcase><skipped/></testcase></testsuite>"
    )
    assert parse_junit(_report(tmp_path, xml)) == (1, 2)


@pytest.mark.parametrize(
    ("content", "key"),
    [
        (b"<testsuite", "runner.report.invalid"),
        (b"<otra/>", "runner.report.invalid"),
        (b'<testsuite tests="0"/>', "runner.report.empty"),
        (b'<!DOCTYPE x [<!ENTITY a "b">]><testsuite tests="1"/>', "runner.report.invalid"),
    ],
)
def test_rf04_junit_malformed_or_empty_is_rejected(tmp_path: Path, content: bytes, key: str) -> None:
    with pytest.raises(ValueError, match=key):
        parse_junit(_report(tmp_path, content))


def test_rf04_junit_missing_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="runner.report.missing"):
        parse_junit(tmp_path / "nada.xml")


def test_rnf03_junit_oversized_is_rejected(tmp_path: Path) -> None:
    big = b'<testsuite tests="1">' + b" " * (runner.MAX_REPORT_BYTES + 1) + b"</testsuite>"
    with pytest.raises(ValueError, match="runner.report.too_big"):
        parse_junit(_report(tmp_path, big))


def test_rf06_code_hash_is_stable_and_ignores_the_marker(tmp_path: Path) -> None:
    folder = tmp_path / "w"
    (folder / "sub").mkdir(parents=True)
    (folder / "a.py").write_text("a\n", encoding="utf-8")
    (folder / "sub" / "b.py").write_text("b\n", encoding="utf-8")
    first = code_hash(folder)
    _marker(folder, "p", "c")
    assert code_hash(folder) == first
    (folder / "a.py").write_text("cambiado\n", encoding="utf-8")
    assert code_hash(folder) != first


def test_rnf03_run_folder_skips_symlinks_and_restores_protected_tests(tmp_path: Path) -> None:
    pack = _pack(tmp_path)
    challenge = pack.challenges[0]
    (challenge.path / "tests").mkdir()
    (challenge.path / "tests" / "test_a.py").write_text("original\n", encoding="utf-8")
    protected = Path(__file__)  # cualquier archivo; solo se comprueba que no se sigue
    from dataclasses import replace

    challenge = replace(challenge, tests=("tests",))
    ws = tmp_path / "ws"
    (ws / "tests").mkdir(parents=True)
    (ws / "tests" / "test_a.py").write_text("trampa\n", encoding="utf-8")
    (ws / "tests" / "extra.py").write_text("extra\n", encoding="utf-8")
    (ws / "enlace.py").symlink_to(protected)
    (ws / "codigo.py").write_text("x = 1\n", encoding="utf-8")
    _marker(ws, "p", "c")
    with runner.run_folder(ws, challenge, MARKER_FILE) as (work, out):
        files = sorted(p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_file())
        assert files == ["codigo.py", "tests/test_a.py"]
        assert (work / "tests" / "test_a.py").read_text(encoding="utf-8") == "original\n"
        assert out.is_dir() and not list(out.iterdir())
        base = work.parent
    assert not base.exists()


def test_rnf03_run_argv_is_locked_down(tmp_path: Path) -> None:
    argv = runner.build_run_argv("devforge-x", "img:1", "pytest", tmp_path / "w", tmp_path / "o")
    text = " ".join(argv)
    assert "--network none" in text and "--cap-drop ALL" in text
    assert "no-new-privileges" in argv and "--read-only" in argv
    assert "--pids-limit" in argv and "--memory" in argv and "--cpus" in argv
    sources = [a for a in argv if a.startswith("type=bind")]
    assert len(sources) == 2
    assert f"source={tmp_path / 'w'}," in sources[0] and f"source={tmp_path / 'o'}," in sources[1]
    user = argv[argv.index("--user") + 1]
    assert not user.startswith("0:") and user != "0"
    assert argv[-3:] == ["/bin/sh", "-c", "pytest"]


def test_rnf03_root_host_uses_unprivileged_user(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner.os, "getuid", lambda: 0)
    assert runner.container_user() == "65534:65534"


def test_rnf03_bad_timeout_env_is_a_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEVFORGE_CHECK_TIMEOUT", "abc")
    with pytest.raises(RunnerError, match="DEVFORGE_CHECK_TIMEOUT"):
        runner.resolve_timeout()
    monkeypatch.setenv("DEVFORGE_CHECK_TIMEOUT", "7")
    assert runner.resolve_timeout() == 7.0
    monkeypatch.delenv("DEVFORGE_CHECK_TIMEOUT")
    assert runner.resolve_timeout() == 60.0
