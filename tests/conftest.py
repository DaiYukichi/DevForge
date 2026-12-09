import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "packs"


@pytest.fixture
def devforge_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    monkeypatch.setenv("DEVFORGE_HOME", str(home))
    return home


@pytest.fixture
def demo_pack(tmp_path: Path) -> Path:
    """Copia editable del pack de ejemplo."""
    dest = tmp_path / "demo-pack"
    shutil.copytree(FIXTURES / "demo-pack", dest)
    return dest
