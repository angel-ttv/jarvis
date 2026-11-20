"""
precios.py — Primer módulo de Edith: cuidar que ningún negocio pierda dinero.

Este es el archivo que Edith SÍ puede mejorar sola (con tu permiso).
"""


def precio_venta(costo, margen):
    """Precio para ganar `margen` (0.30 = 30%) sobre el precio de venta."""
    if costo < 0:
        raise ValueError("El costo no puede ser negativo")
    if not 0 <= margen < 1:
        raise ValueError("El margen debe estar entre 0 y 1 (ej. 0.30)")
    return round(costo / (1 - margen), 2)


def margen_real(costo, precio):
    """Qué porcentaje del precio es ganancia."""
    if precio <= 0:
        raise ValueError("El precio debe ser mayor a 0")
    return round((precio - costo) / precio, 4)


def revisar_productos(productos, margen_minimo=0.20):
    """
    Recibe una lista de dicts con nombre, costo y precio.
    Regresa los que pierden dinero o ganan menos del mínimo, con el precio sugerido.
    """
    alertas = []
    for p in productos:
        m = margen_real(p["costo"], p["precio"])
        if m < margen_minimo:
            alertas.append({
                "nombre": p["nombre"],
                "margen_actual": m,
                "pierde_dinero": p["precio"] < p["costo"],
                "precio_sugerido": precio_venta(p["costo"], margen_minimo),
            })
    return alertas
