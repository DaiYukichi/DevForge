# Reto python-01-ventas · Contenido bajo licencia CC BY-SA 4.0.
"""Informe de ventas de la tienda ficticia «Papelería Luna Verde». Versión corregida."""

import csv
from collections import defaultdict

COMISION = 0.10  # 10 % de comisión sobre lo vendido


def cargar_ventas(ruta):
    """Lee el CSV de ventas y devuelve una lista de diccionarios."""
    ventas = []
    with open(ruta, encoding="utf-8", newline="") as archivo:
        for fila in csv.DictReader(archivo, delimiter=";"):
            ventas.append(
                {
                    "fecha": fila["fecha"],
                    "vendedor": fila["vendedor"],
                    "producto": fila["producto"],
                    "cantidad": int(fila["cantidad"]),
                    "precio_unitario": float(fila["precio_unitario"]),
                }
            )
    return ventas


def total_por_vendedor(ventas):
    """Devuelve {vendedor: total vendido} sumando cantidad × precio."""
    totales = defaultdict(float)
    for venta in ventas:
        totales[venta["vendedor"]] += venta["cantidad"] * venta["precio_unitario"]
    return dict(totales)


def comision(total):
    """Comisión de un vendedor, redondeada a 2 decimales."""
    return round(total * COMISION, 2)


def top_productos(ventas, n=3):
    """Los n productos con más unidades vendidas: [(producto, unidades), ...]."""
    unidades = defaultdict(int)
    for venta in ventas:
        unidades[venta["producto"]] += venta["cantidad"]
    ranking = sorted(unidades.items(), key=lambda par: par[1], reverse=True)
    return ranking[:n]


def informe(ventas):
    """Texto del informe: una línea por vendedor, con su total y su comisión."""
    lineas = ["Informe de ventas"]
    totales = total_por_vendedor(ventas)
    for vendedor in sorted(totales):
        total = totales[vendedor]
        lineas.append(f"{vendedor}: {total:.2f} (comisión {comision(total):.2f})")
    return "\n".join(lineas)


if __name__ == "__main__":
    print(informe(cargar_ventas("datos/ventas.csv")))
