"""Flujo completo del reto python-01-ventas por el punto de entrada de la CLI (RF-04, RF-06, RF-08, RF-10, RF-11).

Se omite, con motivo, si no hay CLI de Docker o el servicio no responde.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

from devforge import runner
from devforge.cli import main
from devforge.packs.loader import load_pack

pytestmark = pytest.mark.docker

ROOT = Path(__file__).resolve().parent.parent
PYTHON_CORE = ROOT / "packs" / "python-core"
VENTAS = PYTHON_CORE / "modules" / "tests-y-depuracion" / "challenges" / "01-ventas"


@pytest.fixture(scope="module")
def docker_image() -> None:
    if shutil.which("docker") is None:
        pytest.skip("la CLI de docker no está instalada")
    try:
        info = subprocess.run(["docker", "info"], capture_output=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pytest.skip("el servicio de Docker no responde")
    if info.returncode != 0:
        pytest.skip("el servicio de Docker no responde")
    runner.ensure_image(load_pack(PYTHON_CORE))


def test_rf04_rf06_rf14_e2e_ventas_from_pack_add_to_superado(
    docker_image: None,
    devforge_home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)

    assert main(["pack", "add", str(PYTHON_CORE)]) == 0
    capsys.readouterr()

    assert main(["list"]) == 0
    assert "python-01-ventas" in capsys.readouterr().out

    assert main(["start", "python-01-ventas"]) == 0
    work = tmp_path / "python-01-ventas"
    assert work.is_dir()
    capsys.readouterr()
    monkeypatch.chdir(work)

    # RF-04: el reto sin corregir falla los 5 tests.
    assert main(["check"]) == 1
    assert "0 aprobados, 5 fallidos" in capsys.readouterr().out

    # RF-08: la pista 1 se abre.
    assert main(["hint", "1"]) == 0
    assert "Pista 1 de" in capsys.readouterr().out

    # RF-11: la solución se rechaza antes de superar el reto (sin terminal interactivo no se pregunta).
    assert main(["solution"]) == 1
    captured = capsys.readouterr()
    assert "No se muestra la solución" in captured.err

    # Se aplica la solución de referencia a la copia de trabajo.
    shutil.copyfile(VENTAS / "solucion" / "ventas.py", work / "ventas.py")

    assert main(["check"]) == 0
    assert "5 aprobados, 0 fallidos" in capsys.readouterr().out

    # RF-06 y RF-10: el progreso muestra el reto superado y las dos habilidades.
    assert main(["progress"]) == 0
    out = capsys.readouterr().out
    assert "python-01-ventas" in out and "superado" in out
    assert "leer-tracebacks" in out and "depurar-con-tests" in out
