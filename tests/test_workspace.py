import hashlib
import tempfile
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from devforge.cli import main
from devforge.packs.loader import load_pack
from devforge.workspace import MARKER_FILE, WorkspaceError, create_workspace, read_marker

CHALLENGE_DIR = "modules/depuracion/challenges/demo-01-suma"


def _snapshot(folder: Path) -> dict[str, str]:
    return {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*")) if p.is_file()
    }


@pytest.fixture
def installed(demo_pack: Path, devforge_home: Path, tmp_path: Path,
              monkeypatch: pytest.MonkeyPatch) -> Path:
    """Pack de ejemplo instalado, con archivos extra en demo-01-suma; devuelve la carpeta de trabajo."""
    folder = demo_pack / CHALLENGE_DIR
    (folder / "suma.py").write_text("def suma(a, b):\n    return a - b\n", encoding="utf-8")
    (folder / "HINTS.md").write_text("pista\n", encoding="utf-8")
    (folder / "solucion").mkdir()
    (folder / "solucion" / "suma.py").write_text("solucion\n", encoding="utf-8")
    (folder / "NOTAS.md").write_text("notas\n", encoding="utf-8")
    (folder / "tests").mkdir()
    (folder / "tests" / "test_suma.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    (folder / "INSTRUCCIONES.md").write_text("lee esto\n", encoding="utf-8")
    manifest = folder / "challenge.yaml"
    data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    data.update(solution_file="solucion/suma.py", notes_template="NOTAS.md", tests=["tests"])
    manifest.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert main(["pack", "add", str(demo_pack)]) == 0
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    return work


def test_rf03_start_copies_challenge_without_solution_hints_manifest_or_notes(
    installed: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert main(["start", "demo-01-suma"]) == 0
    out = capsys.readouterr().out
    dest = installed / "demo-01-suma"
    assert "demo-01-suma" in out
    assert "devforge check" in out
    files = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}
    # RF-12: NOTAS.md nace de la plantilla (aquí también se llama NOTAS.md); la plantilla en sí no se copia
    assert files == {"suma.py", "tests/test_suma.py", "INSTRUCCIONES.md", "NOTAS.md", MARKER_FILE}
    assert (dest / "NOTAS.md").read_text(encoding="utf-8") == "notas\n"
    assert not (dest / "solucion").exists()  # folder would be empty: not created


def test_rf03_start_writes_valid_marker(installed: Path) -> None:
    assert main(["start", "demo-01-suma"]) == 0
    data = yaml.safe_load((installed / "demo-01-suma" / MARKER_FILE).read_text(encoding="utf-8"))
    assert data == {"schema_version": 1, "pack": "demo-pack", "challenge": "demo-01-suma"}


def test_rf03_start_leaves_original_folder_untouched(installed: Path, demo_pack: Path) -> None:
    before = _snapshot(demo_pack)
    assert main(["start", "demo-01-suma"]) == 0
    assert _snapshot(demo_pack) == before


def test_rf03_start_refuses_existing_destination_and_changes_nothing(
    installed: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dest = installed / "demo-01-suma"
    dest.mkdir()
    (dest / "mi-trabajo.py").write_text("x = 1\n", encoding="utf-8")
    before = _snapshot(dest)
    assert main(["start", "demo-01-suma"]) == 1
    assert "Ya existe" in capsys.readouterr().err
    assert _snapshot(dest) == before
    assert sorted(p.name for p in installed.iterdir()) == ["demo-01-suma"]  # no temp left over


def test_rf03_start_unknown_challenge_suggests_list(
    installed: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["start", "no-existe"]) == 1
    err = capsys.readouterr().err
    assert "no-existe" in err
    assert "devforge list" in err
    assert list(installed.iterdir()) == []


def test_rf03_start_does_not_copy_symlinks_out_of_the_pack(
    installed: Path, demo_pack: Path, tmp_path: Path
) -> None:
    secret = tmp_path / "secreto.txt"
    secret.write_text("privado\n", encoding="utf-8")
    folder = demo_pack / CHALLENGE_DIR
    (folder / "enlace.txt").symlink_to(secret)
    (folder / "enlace-dir").symlink_to(tmp_path, target_is_directory=True)
    assert main(["start", "demo-01-suma"]) == 0
    dest = installed / "demo-01-suma"
    assert not (dest / "enlace.txt").exists() and not (dest / "enlace.txt").is_symlink()
    assert not (dest / "enlace-dir").exists() and not (dest / "enlace-dir").is_symlink()


def test_rf03_interrupted_start_leaves_nothing_half_made(
    installed: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(*_args: object, **_kwargs: object) -> None:
        raise OSError("disco lleno")

    monkeypatch.setattr("devforge.workspace.shutil.copy2", boom)
    assert main(["start", "demo-01-suma"]) == 1
    assert "disco lleno" in capsys.readouterr().err
    assert list(installed.iterdir()) == []


def test_rf03_marker_found_from_subfolder(installed: Path) -> None:
    assert main(["start", "demo-01-suma"]) == 0
    dest = installed / "demo-01-suma"
    sub = dest / "tests"
    marker = read_marker(sub)
    assert (marker.pack, marker.challenge) == ("demo-pack", "demo-01-suma")
    assert marker.root == dest.resolve()


def test_rf03_marker_found_from_current_folder_by_default(
    installed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert main(["start", "demo-01-suma"]) == 0
    monkeypatch.chdir(installed / "demo-01-suma" / "tests")
    assert read_marker().challenge == "demo-01-suma"


def test_rf03_marker_missing_says_what_to_do(tmp_path: Path) -> None:
    with pytest.raises(WorkspaceError, match="devforge start"):
        read_marker(tmp_path)


@pytest.mark.parametrize("version", [2, 0, "1", None])
def test_rnf10_marker_with_unknown_schema_version_rejected(tmp_path: Path, version: object) -> None:
    (tmp_path / MARKER_FILE).write_text(
        yaml.safe_dump({"schema_version": version, "pack": "p", "challenge": "c"}),
        encoding="utf-8",
    )
    with pytest.raises(WorkspaceError, match=r"schema_version.*Actualiza DevForge"):
        read_marker(tmp_path)


@pytest.mark.parametrize("content", ["[sin cerrar", "- una\n- lista\n", "schema_version: 1\npack: p\n"])
def test_rf03_corrupt_marker_rejected_with_clear_message(tmp_path: Path, content: str) -> None:
    (tmp_path / MARKER_FILE).write_text(content, encoding="utf-8")
    with pytest.raises(WorkspaceError, match="devforge start"):
        read_marker(tmp_path)


def test_rf02_real_python_core_pack_loads_and_starts(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pack_dir = Path(__file__).resolve().parent.parent / "packs" / "python-core"
    assert main(["pack", "add", str(pack_dir)]) == 0
    monkeypatch.chdir(tmp_path)
    assert main(["start", "python-01-ventas"]) == 0
    dest = tmp_path / "python-01-ventas"
    assert (dest / "ventas.py").is_file()
    assert (dest / "tests" / "test_ventas.py").is_file()
    assert not (dest / "PISTAS.md").exists()
    assert not (dest / "solucion").exists()
    assert not (dest / "NOTAS.plantilla.md").exists()
    assert not (dest / "challenge.yaml").exists()


# --- H1: un id de reto o de pack nunca escribe fuera de la carpeta actual (RNF-03, RNF-04) ------

UNSAFE_IDS = ["../x", "./../x", "/abs", "a/b", "a\nb", "..", ".", "-x", "a\\b", ""]


@pytest.mark.parametrize("bad_id", UNSAFE_IDS)
def test_rnf04_create_workspace_refuses_unsafe_challenge_ids(
    installed: Path, tmp_path: Path, bad_id: str
) -> None:
    pack = load_pack(installed.parent / "demo-pack")
    challenge = replace(pack.challenges[0], id=bad_id)
    parent = tmp_path / "work"
    before = sorted(p.name for p in tmp_path.iterdir())
    with pytest.raises(WorkspaceError):
        create_workspace(pack, challenge, parent)
    assert list(parent.iterdir()) == []  # nada a medias dentro
    assert sorted(p.name for p in tmp_path.iterdir()) == before  # ni fuera


def test_rnf04_traversal_with_dot_prefix_cannot_escape(installed: Path, tmp_path: Path) -> None:
    pack = load_pack(installed.parent / "demo-pack")
    outside = tmp_path / "fuera"
    parent = tmp_path / "work" / "sub"
    parent.mkdir()
    challenge = replace(pack.challenges[0], id=f"./../../fuera/{'x'}")
    with pytest.raises(WorkspaceError):
        create_workspace(pack, challenge, parent)
    assert not outside.exists()


def test_rnf04_workspace_temp_folder_does_not_use_the_challenge_id(
    installed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    names: list[str] = []
    real = tempfile.mkdtemp

    def spy(*args: object, **kwargs: object) -> str:
        path = real(*args, **kwargs)  # type: ignore[call-overload]
        names.append(Path(path).name)
        return str(path)

    monkeypatch.setattr("devforge.workspace.tempfile.mkdtemp", spy)
    assert main(["start", "demo-01-suma"]) == 0
    assert len(names) == 1 and names[0].startswith(".devforge-tmp-") and "demo-01" not in names[0]
    assert not names[0] in {p.name for p in installed.iterdir()}  # ya renombrada


@pytest.mark.parametrize("field", ["pack", "challenge"])
@pytest.mark.parametrize("bad", ["../x", "a/b", "a\nb", "/abs", "-x"])
def test_rnf04_marker_with_unsafe_names_is_rejected(tmp_path: Path, field: str, bad: str) -> None:
    data = {"schema_version": 1, "pack": "p", "challenge": "c", field: bad}
    (tmp_path / MARKER_FILE).write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(WorkspaceError, match=field):
        read_marker(tmp_path)


def test_rnf04_started_workspace_has_normal_folder_permissions(installed: Path) -> None:
    assert main(["start", "demo-01-suma"]) == 0
    mode = (installed / "demo-01-suma").stat().st_mode & 0o777
    assert mode & 0o700 == 0o700 and mode != 0o700
