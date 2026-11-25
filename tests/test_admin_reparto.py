# -*- coding: utf-8 -*-
"""Activar el rol de administrador prende el reparto; la Cola avisa si esta apagado."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_ar_"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hac_zac import panel, panel_centro as PC  # noqa: E402


def alternar(aj, pin="2416"):
    yo = types.SimpleNamespace(sv=types.SimpleNamespace(ajustes=aj), _pintar_admin=lambda: None, al_modo=None)
    with mock.patch.object(panel.simpledialog, "askstring", return_value=pin), \
            mock.patch("hac_zac.servicio.guardar_ajustes"):
        panel.PanelAjustes._alternar_admin(yo)
    return aj


class PruebasRol(unittest.TestCase):
    def test_activar_prende_el_reparto_de_verdad(self):
        aj = alternar({"rol_admin": False, "admin_repartir": False, "admin_simular": True})
        self.assertEqual((aj["rol_admin"], aj["admin_repartir"], aj["admin_simular"]), (True, True, False))

    def test_quitar_lo_apaga(self):
        aj = alternar({"rol_admin": True, "admin_repartir": True})
        self.assertEqual((aj["rol_admin"], aj["admin_repartir"]), (False, False))

    def test_quitar_y_volver_a_activar_queda_repartiendo(self):
        aj = alternar(alternar({"rol_admin": True, "admin_repartir": True, "admin_simular": False}))
        self.assertTrue(aj["admin_repartir"])


class PruebasAviso(unittest.TestCase):
    def test_avisos(self):
        self.assertEqual(PC.aviso_reparto({"rol_admin": False}), "")
        self.assertIn("APAGADO", PC.aviso_reparto({"rol_admin": True, "admin_repartir": False}))
        self.assertIn("SIMULACIÓN", PC.aviso_reparto({"rol_admin": True, "admin_repartir": True}))
        self.assertEqual(PC.aviso_reparto({"rol_admin": True, "admin_repartir": True, "admin_simular": False}), "")


if __name__ == "__main__":
    unittest.main()
