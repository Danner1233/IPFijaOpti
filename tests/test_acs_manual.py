# -*- coding: utf-8 -*-
"""Falla del ACS: como el script viejo, se escriben a mano IP de la ONT, serial (o MAC), cliente y RR y el script
sigue sin abrir el ACS (solo para esa solicitud)."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_acsman_"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from hac_zac import plantilla as plt  # noqa: E402

SOL = ("++++++SOLICITUD ID: 65300++++++\nCUENTA RR: 58301876\nNOMBRE CLIENTE: Copservir Ltda\n"
       "SERIAL ONT: HWTCDD3061B8\nANCHO DE BANDA: 950\nREQUIERE IP BRIDGE? NO\n")


class PruebasDatos(unittest.TestCase):
    def test_valida_como_el_script(self):
        m = plt.datos_acs_manual(" 10.39.36.80 ", "hwtcdd3061b8", " copservir   ltda ", "58301876.0", "aa:bb")
        self.assertEqual(m, {"ip": "10.39.36.80", "serial": "HWTCDD3061B8", "cliente": "COPSERVIR LTDA",
                             "cuenta_rr": "58301876", "mac": "aa:bb"})
        for args in (("10.39.36", "S", "C", "1"), ("10.39.36.300", "S", "C", "1"), ("10.1.1.1", "", "C", "1"),
                     ("10.1.1.1", "S", " ", "1"), ("10.1.1.1", "S", "C", "x")):
            with self.assertRaises(ValueError):
                plt.datos_acs_manual(*args)

    def test_el_script_no_abre_el_acs_con_datos_a_mano(self):
        with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
            s = f.read()
        cuerpo = s[s.index("def pedir_datos_ont"):s.index("def main_proceso")]
        self.assertIn('manual = sol.get("manual") or None', cuerpo)
        self.assertLess(cuerpo.index("if manual:"), cuerpo.index("consultar_portal(modo, valor, nav)"))
        # las mismas claves que entrega el portal
        for k in ('r.get("ip", "")', 'r.get("serial", "")', 'r.get("cliente", "")', 'r.get("cuenta_rr", "")'):
            self.assertIn(k, cuerpo)
        self.assertEqual(set(plt.datos_acs_manual("1.1.1.1", "S", "C", "1")) - {"mac"},
                         {"ip", "serial", "cliente", "cuenta_rr"})


class PruebasVentana(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            r = tk.Tk()
            r.destroy()
        except tk.TclError:
            self.skipTest("sin pantalla")
        import hac_zac_gui as G
        self.carpeta = tempfile.mkdtemp()
        self.app = G.App(self.carpeta, demo=True)
        self.app.withdraw()
        self.app.t_sol.insert("1.0", SOL)
        self.app._leer_solicitud()
        self.parches = [mock.patch.object(self.app, "_plantilla_guardada_o_preguntar", return_value=True),
                        mock.patch("hac_zac.cola.pendiente_de_documentar", return_value=None)]
        for p in self.parches:
            p.start()

    def tearDown(self):
        for p in self.parches:
            p.stop()
        self.app.update()                  # corre los _relayout pendientes antes de cerrar (si no, ruido de Tcl)
        self.app.destroy()

    def pedido(self):
        with open(os.path.join(self.carpeta, "solicitud.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_ventana_trae_lo_de_la_solicitud_y_pide_la_ip(self):
        d = self.app._acs_manual(True, esperar=False)
        try:
            self.assertEqual({k: e.get() for k, e in d.e.items()},
                             {"ip": "", "serial": "HWTCDD3061B8", "mac": "", "cliente": "Copservir Ltda",
                              "rr": "58301876"})
            d._aceptar()
            self.assertIn("IP de la ONT", d.lbl.cget("text"))          # sin IP no sigue
            self.assertIsNone(d.resultado)
            d.e["ip"].insert(0, "10.39.36.80")
            d._aceptar()
            self.assertEqual(d.resultado["ip"], "10.39.36.80")
        finally:
            if d.winfo_exists():
                d.destroy()

    def test_manda_los_datos_al_script_solo_esa_vez(self):
        a = self.app
        manual = plt.datos_acs_manual("10.39.36.80", "HWTCDD3061B8", "COPSERVIR LTDA", "58301876")
        a._iniciar_manual(manual, "65300", desde_falla=False)
        self.assertEqual(self.pedido()["manual"], manual)
        # falla despues (ej. Capa 2): «Volver a intentar» repite los datos a mano
        a.corriendo = False
        a._reintentar()
        a._iniciar()
        self.assertEqual(self.pedido()["manual"], manual)
        # otra solicitud: ya no se usan
        a.corriendo = False
        a.t_sol.delete("1.0", "end")
        a.t_sol.insert("1.0", SOL.replace("65300", "65301"))
        a._manual_pedido = (manual, "65300")
        a._iniciar()
        self.assertNotIn("manual", self.pedido())

    def test_otro_navegador_vuelve_al_acs(self):
        a = self.app
        manual = plt.datos_acs_manual("10.39.36.80", "HWTCDD3061B8", "COPSERVIR LTDA", "58301876")
        a._iniciar_manual(manual, "65300", desde_falla=False)
        a.corriendo = False
        a._reintentar(navegador="edge")
        a._iniciar()
        p = self.pedido()
        self.assertNotIn("manual", p)
        self.assertEqual(p["navegador"], "edge")


if __name__ == "__main__":
    unittest.main()
