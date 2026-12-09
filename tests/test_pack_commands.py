import shutil
import time
from pathlib import Path

import pytest
import yaml

from devforge.cli import main
from devforge.packs import Registry, RegistryError

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "packs" / "demo-pack"


def test_rf02_pack_add_registers_path_without_copying(
    demo_pack: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["pack", "add", str(demo_pack)]) == 0
    out = capsys.readouterr().out
    assert "demo-pack" in out
    assert "2 retos" in out
    assert Registry().entries() == {"demo-pack": demo_pack.resolve()}
    assert [p.name for p in devforge_home.iterdir()] == ["packs.yaml"]  # nothing copied


def test_rf02_pack_add_twice_updates_instead_of_duplicating(
    demo_pack: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["pack", "add", str(demo_pack)]) == 0
    capsys.readouterr()
    assert main(["pack", "add", str(demo_pack)]) == 0
    assert "ya estaba instalado" in capsys.readouterr().out
    assert len(Registry().entries()) == 1


def test_rf02_pack_add_invalid_names_field_and_file_and_registers_nothing(
    demo_pack: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = yaml.safe_load((demo_pack / "pack.yaml").read_text(encoding="utf-8"))
    del data["language"]
    (demo_pack / "pack.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    assert main(["pack", "add", str(demo_pack)]) == 1
    err = capsys.readouterr().err
    assert "language" in err
    assert "pack.yaml" in err
    assert Registry().entries() == {}


def test_rnf10_registry_with_unknown_schema_version_rejected(devforge_home: Path) -> None:
    devforge_home.mkdir()
    (devforge_home / "packs.yaml").write_text("schema_version: 9\npacks: {}\n", encoding="utf-8")
    with pytest.raises(RegistryError, match="schema_version 9"):
        Registry().entries()


def test_rf01_list_empty_says_what_to_do(
    devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["list"]) == 0
    assert "devforge pack add" in capsys.readouterr().out


def test_rf01_list_shows_track_module_challenge_with_title_level_and_time(
    demo_pack: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["pack", "add", str(demo_pack)])
    capsys.readouterr()
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines() == [
        "Track: demo",
        "  Módulo: depuracion",
        "    demo-01-suma: Suma con error (nivel: junior, intermedio; tiempo estimado: 30 min)",
        "    demo-02-lista: Lista que se pierde (nivel: junior; tiempo estimado: sin indicar)",
    ]


def test_rnf08_list_output_has_no_ansi_escapes(
    demo_pack: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["pack", "add", str(demo_pack)])
    capsys.readouterr()
    main(["list"])
    assert "\x1b" not in capsys.readouterr().out


def test_rf01_list_skips_broken_pack_with_warning(
    demo_pack: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["pack", "add", str(demo_pack)])
    capsys.readouterr()
    shutil.rmtree(demo_pack)
    assert main(["list"]) == 0
    captured = capsys.readouterr()
    assert "demo-pack" in captured.err
    assert "devforge pack add" in captured.out  # nothing left to show


def test_rnf01_list_under_one_second_with_50_packs(
    tmp_path: Path, devforge_home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for i in range(50):
        dest = tmp_path / "packs" / f"pack-{i:02d}"
        shutil.copytree(FIXTURE, dest)
        manifest = dest / "pack.yaml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8").replace("id: demo-pack", f"id: pack-{i:02d}"),
            encoding="utf-8",
        )
        assert main(["pack", "add", str(dest)]) == 0
    capsys.readouterr()

    start = time.perf_counter()
    assert main(["list"]) == 0
    elapsed = time.perf_counter() - start

    assert elapsed < 1.0, f"list tardó {elapsed:.2f} s"
    assert capsys.readouterr().out.count("demo-01-suma") == 50
