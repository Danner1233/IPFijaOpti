# -*- coding: utf-8 -*-
"""Escalamiento por solicitud de Direccionamiento: la observacion por defecto trae el Capa 2 y el Capa 3."""
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from hac_zac import causas, estados  # noqa: E402

REC = {"operacion": {"capa2_nombre": "ZAC-DEMO.1", "capa2_ip": "172.30.165.202", "capa3_ip": "172.30.10.5",
                     "capa3_inicial": "A9KTRIARA2"}}


class PruebasCapas(unittest.TestCase):
    def causa(self, nombre):
        return causas.buscar(estados.ESCALAMIENTO, nombre)

    def test_direccionamiento_trae_capa2_y_capa3(self):
        c = self.causa(causas.DIRECCIONAMIENTO)
        t = causas.texto_defecto(c, REC).splitlines()
        self.assertEqual(t[0], c["accion"])
        self.assertEqual(t[1:], ["Capa 2: ZAC-DEMO.1 172.30.165.202", "Capa 3: 172.30.10.5"])

    def test_sin_datos_del_script(self):
        t = causas.texto_defecto(self.causa(causas.DIRECCIONAMIENTO), {}).splitlines()
        self.assertEqual(t[1:], ["Capa 2: —", "Capa 3: —"])

    def test_capa3_inicial_si_no_hay_ip(self):
        rec = {"operacion": {"capa2_nombre": "HAC-1", "capa3_inicial": "A9KTRIARA2"}}
        self.assertEqual(causas.capas(rec), ["Capa 2: HAC-1", "Capa 3: A9KTRIARA2"])

    def test_otras_causas_igual_que_antes(self):
        c = self.causa("Falla Acceso Netcracker")
        self.assertEqual(causas.texto_defecto(c, REC), c["accion"])


if __name__ == "__main__":
    unittest.main()
