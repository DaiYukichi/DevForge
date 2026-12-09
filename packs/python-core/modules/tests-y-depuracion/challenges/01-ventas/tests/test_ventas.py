# Reto python-01-ventas · Contenido bajo licencia CC BY-SA 4.0.
import pytest

from ventas import comision, informe, top_productos, total_por_vendedor


def test_comision_se_redondea():
    # 59.97 × 10 % = 5.997 → se redondea a 6.00
    assert comision(59.97) == 6.00


def test_se_cargan_todas_las_ventas(ventas):
    assert len(ventas) == 10
    assert ventas[0]["vendedor"] == "Marta Sol"
    assert ventas[0]["cantidad"] == 3


def test_total_por_vendedor(ventas):
    totales = total_por_vendedor(ventas)
    assert totales["Marta Sol"] == pytest.approx(52.50)
    assert totales["Iván Rey"] == pytest.approx(22.00)
    assert totales["Nora Vega"] == pytest.approx(93.00)


def test_top_tres_productos(ventas):
    assert top_productos(ventas, 3) == [("Lápiz", 35), ("Regla", 12), ("Cuaderno", 11)]


def test_informe_por_vendedor(ventas):
    assert informe(ventas).splitlines() == [
        "Informe de ventas",
        "Iván Rey: 22.00 (comisión 2.20)",
        "Marta Sol: 52.50 (comisión 5.25)",
        "Nora Vega: 93.00 (comisión 9.30)",
    ]
