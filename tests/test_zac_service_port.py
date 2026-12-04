# -*- coding: utf-8 -*-
"""ZAC: despues de las megas y sin salir del vport, «service-port 5 description NOMBRE_RR» (el mismo texto del
name/description de la ONT)."""
import os
import re
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from hac_zac import evidencias, panel_emergencia  # noqa: E402


def cuerpo_zac():
    with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
        s = f.read()
    return s[s.index("# 12. BUSCAR ONT POR SN"):s.index("salir_perfil_zac()\n    reconsultar_ips_libres")]


class PruebasScript(unittest.TestCase):
    def test_mismo_texto_que_el_name_de_la_ont(self):
        c = cuerpo_zac()
        self.assertIn('cmd_desc_sp = "service-port 5 description {}".format(descripcion_cliente)', c)
        self.assertIn('cmd_name_zac = "name {}".format(descripcion_cliente)', c)

    def test_va_dentro_del_vport_despues_de_las_megas(self):
        c = cuerpo_zac()
        vport = c.index('"interface vport-{}\\r".format(vport)')
        megas = c.index("crt.Screen.Send(cmd_config + \"\\r\")")
        desc = c.index("crt.Screen.Send(cmd_desc_sp + \"\\r\")")
        seguridad = c.index("crt.Screen.Send(cmd_security + \"\\r\")")
        salida = c.index('crt.Screen.Send("exit\\r")')
        self.assertLess(vport, megas)
        self.assertLess(megas, desc)
        self.assertLess(desc, seguridad, "va antes del security (bridge)")
        self.assertLess(desc, salida, "sin salir del vport")
        # entre las megas y la descripcion no hay ningun otro comando enviado
        self.assertEqual(len(re.findall(r"crt\.Screen\.Send\(", c[megas + 1:desc])), 0)

    def test_queda_en_los_comandos_aplicados(self):
        c = cuerpo_zac()
        self.assertIn('"cmd_desc_sp": cmd_desc_sp,', c)
        aplicados = c[c.index('"comandos_aplicados"'):]
        self.assertLess(aplicados.index("cmd_config,"), aplicados.index("cmd_desc_sp,"))


class PruebasPlantilla(unittest.TestCase):
    def test_evidencia_de_la_velocidad(self):
        res = {"tipo_capa2": "ZAC", "capa2": "ZAC-DEMO.1", "configurado": True, "bridge": "NO",
               "descripcion": "CLIENTE_DEMO_SAS_70000001",
               "cmd_config": "service-port 5 user-vlan 201 vlan 201 ingress INTERNET-BA-IP-300M-UP "
                             "egress INTERNET-BA-IP-300M-DOWN",
               "cmd_desc_sp": "service-port 5 description CLIENTE_DEMO_SAS_70000001",
               "raw": {"gpon_pre": "", "vport_pre": ""}}
        ev = evidencias.construir(res)
        self.assertEqual(ev["config_velocidad"].splitlines(), [res["cmd_config"], res["cmd_desc_sp"]])
        # resultados viejos (sin la descripcion) quedan igual que antes
        del res["cmd_desc_sp"]
        self.assertEqual(evidencias.construir(res)["config_velocidad"], res["cmd_config"])

    def test_guia_de_emergencia(self):
        t = panel_emergencia.texto_guia()
        self.assertIn("service-port 5 description <NOMBRE_RR>", t)
        self.assertLess(t.index("INTERNET-BA-IP-<VEL>M-DOWN"), t.index("service-port 5 description <NOMBRE_RR>"))


if __name__ == "__main__":
    unittest.main()
