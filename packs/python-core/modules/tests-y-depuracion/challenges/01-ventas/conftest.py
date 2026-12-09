# Reto python-01-ventas · Contenido bajo licencia CC BY-SA 4.0.
from pathlib import Path

import pytest

from ventas import cargar_ventas

RUTA_DATOS = Path(__file__).parent / "datos" / "ventas.csv"


@pytest.fixture
def ventas():
    return cargar_ventas(RUTA_DATOS)
