"""
Pruebas del módulo de precios. Edith NO puede modificar esta carpeta.
Cualquier cambio que haga Edith tiene que pasar TODAS estas pruebas.
"""
import unittest

from modulos.precios import margen_real, precio_venta, revisar_productos


class TestPrecios(unittest.TestCase):
    def test_precio_con_margen(self):
        self.assertEqual(precio_venta(70, 0.30), 100.0)

    def test_precio_sin_margen(self):
        self.assertEqual(precio_venta(50, 0), 50.0)

    def test_costo_negativo(self):
        with self.assertRaises(ValueError):
            precio_venta(-1, 0.3)

    def test_margen_invalido(self):
        with self.assertRaises(ValueError):
            precio_venta(10, 1.5)

    def test_margen_real(self):
        self.assertEqual(margen_real(70, 100), 0.30)

    def test_precio_cero(self):
        with self.assertRaises(ValueError):
            margen_real(10, 0)

    def test_detecta_perdida(self):
        alertas = revisar_productos([
            {"nombre": "Gomitas mayoreo", "costo": 120, "precio": 110},
            {"nombre": "Gomitas menudeo", "costo": 10, "precio": 20},
        ])
        self.assertEqual(len(alertas), 1)
        self.assertEqual(alertas[0]["nombre"], "Gomitas mayoreo")
        self.assertTrue(alertas[0]["pierde_dinero"])
        self.assertEqual(alertas[0]["precio_sugerido"], 150.0)

    def test_margen_bajo_sin_perdida(self):
        alertas = revisar_productos([{"nombre": "Libreta", "costo": 90, "precio": 100}])
        self.assertEqual(len(alertas), 1)
        self.assertFalse(alertas[0]["pierde_dinero"])

    def test_lista_vacia(self):
        self.assertEqual(revisar_productos([]), [])


if __name__ == "__main__":
    unittest.main()
