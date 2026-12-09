"""Pruebas del ejecutor aislado que no necesitan Docker (RF-04, RNF-03, RNF-08)."""

import os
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


def test_rf04_docker_missing_mentions_install(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner.shutil, "which", lambda _name: None)
    with pytest.raises(RunnerError) as exc:
        runner.ensure_docker()
    text = str(exc.value)
    # `--local` solo se sugiere aparte y si el pack lo permite (RF-05); ver test_check_local.py
    assert "no está instalado" in text and "docs.docker.com" in text and "--local" not in text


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
    with runner.run_folder(ws, challenge, MARKER_FILE) as (work, out, digest):
        assert digest  # hash de la copia, antes de poner los tests protegidos (L4)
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


def test_rnf03_run_argv_never_pulls_and_limits_disk_and_files(tmp_path: Path) -> None:
    argv = runner.build_run_argv("devforge-x", "img:1", "pytest", tmp_path / "w", tmp_path / "o")
    assert argv[argv.index("--pull") + 1] == "never"
    ulimits = [argv[i + 1] for i, a in enumerate(argv) if a == "--ulimit"]
    assert f"fsize={64 * 1024 * 1024}" in ulimits and "nofile=256:256" in ulimits
    assert "/tmp:rw,size=64m" in argv
    assert argv.index("--pull") < argv.index("img:1")  # todas las opciones van antes de la imagen


# --- Informe: archivo no regular (M1) y cifras absurdas (L2) -----------------------------------


def test_rnf03_report_symlink_is_rejected_and_never_read(tmp_path: Path) -> None:
    target = tmp_path / "real.xml"
    target.write_text('<testsuite tests="1"/>', encoding="utf-8")
    link = tmp_path / "report.xml"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="runner.report.invalid"):
        parse_junit(link)


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="sin tuberías con nombre en esta plataforma")
def test_rnf03_report_fifo_is_rejected_without_blocking(tmp_path: Path) -> None:
    fifo = tmp_path / "report.xml"
    os.mkfifo(fifo)
    with pytest.raises(ValueError, match="runner.report.invalid"):
        parse_junit(fifo)


def test_rnf03_report_of_exactly_the_cap_plus_one_byte_is_too_big(tmp_path: Path) -> None:
    path = _report(tmp_path, b"x" * (runner.MAX_REPORT_BYTES + 1))
    with pytest.raises(ValueError, match="runner.report.too_big"):
        parse_junit(path)


@pytest.mark.parametrize("value", ["inf", "-inf", "1e30", "1e400", "100001"])
def test_rf04_junit_absurd_counts_are_invalid_not_a_crash(tmp_path: Path, value: str) -> None:
    with pytest.raises(ValueError, match="runner.report.invalid"):
        parse_junit(_report(tmp_path, f'<testsuite tests="{value}" failures="0"/>'))


def test_rf04_junit_negative_counts_are_treated_as_zero(tmp_path: Path) -> None:
    assert parse_junit(_report(tmp_path, '<testsuite tests="3" failures="-4"/>')) == (3, 0)
    with pytest.raises(ValueError, match="runner.report.empty"):
        parse_junit(_report(tmp_path, '<testsuite tests="-1"/>'))


def test_rf04_junit_testcase_elements_win_over_suite_attributes(tmp_path: Path) -> None:
    xml = '<testsuite tests="999" failures="0"><testcase/><testcase><failure/></testcase></testsuite>'
    assert parse_junit(_report(tmp_path, xml)) == (1, 1)


def test_rf04_junit_too_many_testcases_is_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(runner, "MAX_REPORT_TESTS", 3)
    with pytest.raises(ValueError, match="runner.report.invalid"):
        parse_junit(_report(tmp_path, "<testsuite>" + "<testcase/>" * 4 + "</testsuite>"))


# --- Archivos especiales en la copia (L3), hash (L4), borrado (L5) -----------------------------


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="sin tuberías con nombre en esta plataforma")
def test_rnf03_fifo_in_working_copy_is_skipped_and_does_not_hang(tmp_path: Path) -> None:
    folder = tmp_path / "w"
    folder.mkdir()
    (folder / "a.py").write_text("a\n", encoding="utf-8")
    before = code_hash(folder)
    os.mkfifo(folder / "tuberia")
    assert [rel for rel, _ in runner.iter_user_files(folder)] == ["a.py"]
    assert code_hash(folder) == before


def test_rnf03_run_check_reports_os_errors_without_traceback(
    tmp_path: Path, devforge_home: Path, demo_pack: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["pack", "add", str(demo_pack)]) == 0
    _marker(tmp_path / "w", "demo-pack", "demo-01-suma")

    def boom(*_args: object, **_kwargs: object) -> None:
        raise OSError("socket raro")

    monkeypatch.setattr("devforge.check.run_isolated", boom)
    capsys.readouterr()
    assert run_check(tmp_path / "w") == 1
    err = capsys.readouterr().err
    assert "socket raro" in err and "Traceback" not in err


def test_rf06_hash_comes_from_the_tested_copy_not_a_second_read(tmp_path: Path) -> None:
    pack = _pack(tmp_path)
    challenge = pack.challenges[0]
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "codigo.py").write_text("x = 1\n", encoding="utf-8")
    expected = code_hash(ws)
    with runner.run_folder(ws, challenge, MARKER_FILE) as (work, _out, digest):
        (ws / "codigo.py").write_text("x = 2\n", encoding="utf-8")  # cambia tras la copia
        assert digest == expected
        assert runner.tree_hash(work) == digest


def test_rnf06_run_folder_is_removed_even_with_unreadable_subfolders(tmp_path: Path) -> None:
    pack = _pack(tmp_path)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "codigo.py").write_text("x = 1\n", encoding="utf-8")
    with runner.run_folder(ws, pack.challenges[0], MARKER_FILE) as (work, out, _digest):
        base = work.parent
        hidden = out / "x" / "y"
        hidden.mkdir(parents=True)
        (hidden / "f").write_text("dato\n", encoding="utf-8")
        hidden.chmod(0o000)
        hidden.parent.chmod(0o000)
    assert not base.exists()


def test_rf04_run_folder_setup_os_error_is_a_catalog_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pack = _pack(tmp_path)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "codigo.py").write_text("x\n", encoding="utf-8")

    def boom(*_args: object, **_kwargs: object) -> None:
        raise FileExistsError("ya existe")

    monkeypatch.setattr(runner, "_copy_protected", boom)
    with pytest.raises(RunnerError, match="ya existe"), runner.run_folder(
        ws, pack.challenges[0], MARKER_FILE
    ):
        pass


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


# --- Segunda ronda de seguridad (N1-N4, carpetas con enlaces) -----------------------------------


def test_rnf03_sigterm_handler_is_installed_restored_and_goes_through_kill_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import signal

    previous = signal.getsignal(signal.SIGTERM)
    with runner.sigterm_as_interrupt():
        handler = signal.getsignal(signal.SIGTERM)
        assert callable(handler) and handler is not previous
        killed: list[str] = []
        monkeypatch.setattr(runner, "_kill_container", killed.append)

        class FakeProc:
            stdout = __import__("io").BytesIO(b"")

            def wait(self, timeout: float | None = None) -> int:
                if timeout is not None:
                    handler(signal.SIGTERM, None)  # type: ignore[operator]
                return 0

            def kill(self) -> None:
                pass

        monkeypatch.setattr(runner.subprocess, "Popen", lambda *a, **k: FakeProc())
        with pytest.raises(KeyboardInterrupt):
            runner.run_container(["docker"], "devforge-x", 5.0)
        assert killed == ["devforge-x"]
    assert signal.getsignal(signal.SIGTERM) is previous


def test_rnf03_sigterm_handler_is_skipped_off_the_main_thread() -> None:
    import signal
    import threading

    seen: list[object] = []

    def work() -> None:
        before = signal.getsignal(signal.SIGTERM)
        with runner.sigterm_as_interrupt():
            seen.append(signal.getsignal(signal.SIGTERM) is before)

    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    assert seen == [True]


def test_rnf06_non_utf8_file_names_are_hashed_without_crashing(tmp_path: Path) -> None:
    folder = tmp_path / "w"
    folder.mkdir()
    try:
        (folder / os.fsdecode(b"\xff.txt")).write_text("x\n", encoding="utf-8")
    except (OSError, UnicodeError):
        pytest.skip("este sistema de archivos no admite nombres que no son UTF-8")
    assert len(runner.tree_hash(folder)) == 64


def test_rnf06_unicode_error_while_copying_is_a_catalog_message(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pack = _pack(tmp_path)
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "a.py").write_text("x\n", encoding="utf-8")

    def boom(*_args: object, **_kwargs: object) -> str:
        raise UnicodeEncodeError("utf-8", "x", 0, 1, "nombre raro")

    monkeypatch.setattr(runner, "tree_hash", boom)
    with pytest.raises(RunnerError, match="nombre raro"), runner.run_folder(
        ws, pack.challenges[0], MARKER_FILE
    ):
        pass


def test_rnf03_copy_helper_refuses_a_symlink_swapped_in_after_lstat(tmp_path: Path) -> None:
    secret = tmp_path / "secreto.txt"
    secret.write_text("privado\n", encoding="utf-8")
    link = tmp_path / "enlace.py"
    link.symlink_to(secret)
    target = tmp_path / "copia.py"
    with pytest.raises(OSError):
        runner.copy_regular_file(link, target)
    assert not target.exists() or target.read_text(encoding="utf-8") == ""
    regular = tmp_path / "ok.py"
    regular.write_text("x = 1\n", encoding="utf-8")
    runner.copy_regular_file(regular, tmp_path / "ok2.py")
    assert (tmp_path / "ok2.py").read_text(encoding="utf-8") == "x = 1\n"


def test_rnf04_symlinked_challenge_folder_outside_the_pack_is_rejected(tmp_path: Path) -> None:
    from devforge.packs.errors import PackError

    _pack(tmp_path)
    chals = tmp_path / "pack" / "modules" / "m" / "challenges"
    outside = tmp_path / "fuera"
    (chals / "c").rename(outside)
    (chals / "c").symlink_to(outside)
    with pytest.raises(PackError, match="modules/m/challenges/c"):
        load_pack(tmp_path / "pack")


def test_rnf04_symlinked_module_folder_outside_the_pack_is_rejected(tmp_path: Path) -> None:
    from devforge.packs.errors import PackError

    _pack(tmp_path)
    challenges = tmp_path / "pack" / "modules" / "m" / "challenges"
    outside = tmp_path / "fuera"
    challenges.rename(outside)
    challenges.symlink_to(outside)
    with pytest.raises(PackError, match="modules/m/challenges"):
        load_pack(tmp_path / "pack")
