# -*- coding: utf-8 -*-
"""El estado del PEM se publica al empezar y al terminar una solicitud (Equipo lo ve de una)."""
import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(RAIZ, "hac_zac_gui.py"), encoding="utf-8") as f:
    SRC = f.read()
with open(os.path.join(RAIZ, "hac_zac", "panel_centro.py"), encoding="utf-8") as f:
    CENTRO = f.read()


class PruebasPublicar(unittest.TestCase):
    def test_al_empezar_y_al_terminar(self):
        i = SRC.index("    def _aplicar(self, e):")
        bloque = SRC[i:i + 1600]
        self.assertIn("self.after(800, self._publicar_presencia)", bloque)
        self.assertIn("self.after(200, self._publicar_presencia)", bloque)

    def test_al_documentar(self):
        self.assertIn("None if self.demo else self._publicar_presencia()", SRC)

    def test_equipo_cada_5_s(self):
        i = CENTRO.index("class PanelEquipo")
        self.assertIn("self.after(5000, self.refrescar)", CENTRO[i:CENTRO.index("class PanelAdmin")])


if __name__ == "__main__":
    unittest.main()
