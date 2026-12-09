import datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from devforge.packs import PackError, load_pack

PACK_REQUIRED = [
    "schema_version", "id", "name", "language", "image", "license", "status",
    "last_reviewed", "modules",
]
CHALLENGE_REQUIRED = [
    "schema_version", "id", "title", "track", "module", "level", "run", "skills",
]
CHALLENGE_REL = "modules/depuracion/challenges/demo-01-suma/challenge.yaml"


def _edit(path: Path, change: Any) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def test_rf02_valid_pack_loads(demo_pack: Path) -> None:
    pack = load_pack(demo_pack)
    assert pack.id == "demo-pack"
    assert pack.last_reviewed == datetime.date(2026, 11, 4)
    assert [c.id for c in pack.challenges] == ["demo-01-suma", "demo-02-lista"]
    assert pack.challenges[0].level == ("junior", "intermedio")
    assert pack.challenges[1].level == ("junior",)
    assert pack.challenges[1].estimated_minutes is None


@pytest.mark.parametrize("field", PACK_REQUIRED)
def test_rf02_pack_yaml_missing_required_field_names_field_and_file(
    demo_pack: Path, field: str
) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.pop(field))
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    text = str(exc.value)
    assert "pack.yaml" in text
    assert field in text


@pytest.mark.parametrize("field", CHALLENGE_REQUIRED)
def test_rf02_challenge_yaml_missing_required_field_names_field_and_file(
    demo_pack: Path, field: str
) -> None:
    _edit(demo_pack / CHALLENGE_REL, lambda d: d.pop(field))
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    text = str(exc.value)
    assert CHALLENGE_REL in text
    assert f"«{field}»" in text


@pytest.mark.parametrize("field", ["code", "content"])
def test_rnf13_missing_license_field_fails(demo_pack: Path, field: str) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d["license"].pop(field))
    with pytest.raises(PackError, match=f"license.{field}"):
        load_pack(demo_pack)


def test_rnf13_missing_license_section_reports_both(demo_pack: Path) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.pop("license"))
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    assert "license.code" in str(exc.value)
    assert "license.content" in str(exc.value)


@pytest.mark.parametrize("status", ["activo", "en-revision", "obsoleto"])
def test_rnf12_valid_statuses_accepted(demo_pack: Path, status: str) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.update(status=status))
    assert load_pack(demo_pack).status == status


def test_rnf12_unknown_status_rejected(demo_pack: Path) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.update(status="archivado"))
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    assert "status" in str(exc.value)
    assert "activo | en-revision | obsoleto" in str(exc.value)


def test_rnf12_bad_last_reviewed_rejected(demo_pack: Path) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.update(last_reviewed="ayer"))
    with pytest.raises(PackError, match="last_reviewed"):
        load_pack(demo_pack)


@pytest.mark.parametrize("rel", ["pack.yaml", CHALLENGE_REL])
@pytest.mark.parametrize("version", [2, 0, "1", "x"])
def test_rnf10_unknown_schema_version_rejected(demo_pack: Path, rel: str, version: object) -> None:
    _edit(demo_pack / rel, lambda d: d.update(schema_version=version))
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    text = str(exc.value)
    assert rel in text
    assert "schema_version" in text


def test_rnf10_unsupported_version_message_says_what_to_do(demo_pack: Path) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.update(schema_version=99))
    with pytest.raises(PackError, match=r"99.*no está soportada.*Actualiza DevForge"):
        load_pack(demo_pack)


def test_rf02_all_errors_reported_together(demo_pack: Path) -> None:
    def change(d: dict[str, Any]) -> None:
        d.pop("name")
        d.pop("image")

    _edit(demo_pack / "pack.yaml", change)
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    assert len(exc.value.errors) == 2


def test_rf02_invalid_yaml_names_file(demo_pack: Path) -> None:
    (demo_pack / "pack.yaml").write_text("id: [sin cerrar\n", encoding="utf-8")
    with pytest.raises(PackError, match="pack.yaml.*no es YAML válido"):
        load_pack(demo_pack)


def test_rf02_missing_manifest_names_file(tmp_path: Path) -> None:
    with pytest.raises(PackError, match="No se encuentra «pack.yaml»"):
        load_pack(tmp_path)


def test_rf02_not_a_folder(tmp_path: Path) -> None:
    with pytest.raises(PackError, match="no es una carpeta"):
        load_pack(tmp_path / "nada")


def test_rf02_module_folder_missing(demo_pack: Path) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d["modules"].append("fantasma"))
    with pytest.raises(PackError, match="fantasma"):
        load_pack(demo_pack)


def test_rf02_module_with_path_traversal_rejected(demo_pack: Path) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.update(modules=["../fuera"]))
    with pytest.raises(PackError, match="nombre de carpeta válido"):
        load_pack(demo_pack)


def test_rf02_challenge_module_must_match_folder(demo_pack: Path) -> None:
    _edit(demo_pack / CHALLENGE_REL, lambda d: d.update(module="otro"))
    with pytest.raises(PackError, match="otro"):
        load_pack(demo_pack)


def test_rf02_duplicate_challenge_id_rejected(demo_pack: Path) -> None:
    other = demo_pack / "modules/depuracion/challenges/demo-02-lista/challenge.yaml"
    _edit(other, lambda d: d.update(id="demo-01-suma"))
    with pytest.raises(PackError, match="único"):
        load_pack(demo_pack)


@pytest.mark.parametrize("minutes", [0, -5, "mucho", True])
def test_rf01_bad_estimated_minutes_rejected(demo_pack: Path, minutes: object) -> None:
    _edit(demo_pack / CHALLENGE_REL, lambda d: d.update(estimated_minutes=minutes))
    with pytest.raises(PackError, match="estimated_minutes"):
        load_pack(demo_pack)


def test_rnf04_loading_a_pack_executes_no_code(demo_pack: Path, tmp_path: Path) -> None:
    marker = tmp_path / "MARKER"
    code = f"from pathlib import Path\nPath({str(marker)!r}).write_text('ejecutado')\n"
    challenge_dir = demo_pack / "modules/depuracion/challenges/demo-01-suma"
    for target in (
        demo_pack / "conftest.py",
        demo_pack / "setup.py",
        demo_pack / "__init__.py",
        challenge_dir / "conftest.py",
        challenge_dir / "__init__.py",
        challenge_dir / "sitecustomize.py",
    ):
        target.write_text(code, encoding="utf-8")
    (demo_pack / "Makefile").write_text(f"all:\n\ttouch {marker}\n", encoding="utf-8")

    pack = load_pack(demo_pack)

    assert pack.id == "demo-pack"
    assert not marker.exists()


def test_rnf04_yaml_python_tags_are_not_executed(demo_pack: Path, tmp_path: Path) -> None:
    marker = tmp_path / "MARKER"
    payload = (
        "!!python/object/apply:pathlib.Path.write_text "
        f"[!!python/object/apply:pathlib.Path [{str(marker)!r}], ejecutado]\n"
    )
    (demo_pack / "pack.yaml").write_text(payload, encoding="utf-8")
    with pytest.raises(PackError, match="pack.yaml"):
        load_pack(demo_pack)
    assert not marker.exists()


def test_rnf04_loader_never_uses_unsafe_yaml_load() -> None:
    src = Path(__file__).resolve().parent.parent / "src" / "devforge" / "packs"
    for path in src.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "yaml.unsafe_load" not in text, path
        assert "yaml.full_load" not in text, path
        assert "Loader=yaml.Loader" not in text, path


# --- pack.yaml `build` and challenge path fields (RNF-04, RF-02) -------------------------------


def _add_build(demo_pack: Path, value: str = "docker/Dockerfile", create: bool = True) -> None:
    if create:
        (demo_pack / "docker").mkdir(exist_ok=True)
        (demo_pack / "docker" / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
    _edit(demo_pack / "pack.yaml", lambda d: d.update(build=value))


def test_rf02_build_valid_is_loaded(demo_pack: Path) -> None:
    _add_build(demo_pack)
    assert load_pack(demo_pack).build == "docker/Dockerfile"


def test_rf02_build_is_optional(demo_pack: Path) -> None:
    assert load_pack(demo_pack).build is None


@pytest.mark.parametrize("value", ["/etc/passwd", "../Dockerfile", "docker/../../x", "a\\..\\b"])
def test_rnf04_build_absolute_or_parent_rejected(demo_pack: Path, value: str) -> None:
    _add_build(demo_pack, value, create=False)
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    assert "pack.yaml" in str(exc.value)
    assert "build" in str(exc.value)


def test_rf02_build_missing_file_rejected(demo_pack: Path) -> None:
    _add_build(demo_pack, "docker/Dockerfile", create=False)
    with pytest.raises(PackError, match=r"pack.yaml.*build.*no existe"):
        load_pack(demo_pack)


def test_rnf04_build_symlink_escaping_pack_rejected(demo_pack: Path, tmp_path: Path) -> None:
    outside = tmp_path / "fuera"
    outside.write_text("FROM scratch\n", encoding="utf-8")
    (demo_pack / "docker").mkdir()
    (demo_pack / "docker" / "Dockerfile").symlink_to(outside)
    _add_build(demo_pack, create=False)
    with pytest.raises(PackError, match=r"build.*fuera de la carpeta"):
        load_pack(demo_pack)


def test_rf02_tests_valid_is_loaded(demo_pack: Path) -> None:
    folder = demo_pack / "modules/depuracion/challenges/demo-01-suma"
    (folder / "tests").mkdir()
    (folder / "conftest.py").write_text("", encoding="utf-8")
    _edit(demo_pack / CHALLENGE_REL, lambda d: d.update(tests=["tests", "conftest.py"],
                                                        notes_template="NOTAS.md"))
    challenge = load_pack(demo_pack).challenges[0]
    assert challenge.tests == ("tests", "conftest.py")
    assert challenge.notes_template == "NOTAS.md"


@pytest.mark.parametrize("value", ["/abs/tests", "../tests", "nada-de-esto"])
def test_rf02_tests_bad_entry_rejected(demo_pack: Path, value: str) -> None:
    _edit(demo_pack / CHALLENGE_REL, lambda d: d.update(tests=[value]))
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    assert CHALLENGE_REL in str(exc.value)
    assert "«tests»" in str(exc.value)


def test_rnf04_tests_symlink_escaping_challenge_rejected(demo_pack: Path, tmp_path: Path) -> None:
    folder = demo_pack / "modules/depuracion/challenges/demo-01-suma"
    outside = tmp_path / "fuera"
    outside.mkdir()
    (folder / "tests").symlink_to(outside, target_is_directory=True)
    _edit(demo_pack / CHALLENGE_REL, lambda d: d.update(tests=["tests"]))
    with pytest.raises(PackError, match="fuera de la carpeta"):
        load_pack(demo_pack)


@pytest.mark.parametrize("field", ["hints_file", "solution_file", "notes_template"])
@pytest.mark.parametrize("value", ["/etc/passwd", "../../secreto.md"])
def test_rnf04_challenge_file_fields_reject_unsafe_paths(
    demo_pack: Path, field: str, value: str
) -> None:
    _edit(demo_pack / CHALLENGE_REL, lambda d: d.update({field: value}))
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    assert f"«{field}»" in str(exc.value)


UNSAFE_IDS = ["../x", "./../x", "/abs", "a/b", "a\nb", "..", "-x"]


@pytest.mark.parametrize("bad_id", UNSAFE_IDS)
def test_rnf04_challenge_id_must_be_a_safe_name(demo_pack: Path, bad_id: str) -> None:
    _edit(demo_pack / CHALLENGE_REL, lambda d: d.update(id=bad_id))
    with pytest.raises(PackError, match="nombre de carpeta válido") as exc:
        load_pack(demo_pack)
    assert "«id»" in str(exc.value)


@pytest.mark.parametrize("bad_id", UNSAFE_IDS)
def test_rnf04_pack_id_must_be_a_safe_name(demo_pack: Path, bad_id: str) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.update(id=bad_id))
    with pytest.raises(PackError, match="nombre de carpeta válido") as exc:
        load_pack(demo_pack)
    assert "«id»" in str(exc.value)


@pytest.mark.parametrize("image", ["--privileged", "-v", "UPPER:1", "a b", "img:", "img\n:1", "a@sha256:abc"])
def test_rnf03_image_must_be_a_docker_reference_not_a_flag(demo_pack: Path, image: str) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.update(image=image))
    with pytest.raises(PackError, match="referencia de imagen"):
        load_pack(demo_pack)


@pytest.mark.parametrize(
    "image", ["python:3.13-slim", "devforge/python-core:1", "img", f"img@sha256:{'a' * 64}"]
)
def test_rnf03_valid_image_references_are_accepted(demo_pack: Path, image: str) -> None:
    _edit(demo_pack / "pack.yaml", lambda d: d.update(image=image))
    assert load_pack(demo_pack).image == image


@pytest.mark.parametrize("value", [".", "./", "tests/..", "solucion", "solucion/suma.py", "HINTS.md"])
def test_rnf04_tests_cannot_cover_the_challenge_solution_or_hints(
    demo_pack: Path, value: str
) -> None:
    folder = demo_pack / "modules/depuracion/challenges/demo-01-suma"
    (folder / "solucion").mkdir()
    (folder / "solucion" / "suma.py").write_text("x\n", encoding="utf-8")
    (folder / "HINTS.md").write_text("pista\n", encoding="utf-8")
    (folder / "tests").mkdir()
    _edit(
        demo_pack / CHALLENGE_REL,
        lambda d: d.update(tests=[value], solution_file="solucion/suma.py", hints_file="HINTS.md"),
    )
    with pytest.raises(PackError) as exc:
        load_pack(demo_pack)
    assert "«tests»" in str(exc.value)
