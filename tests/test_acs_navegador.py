# -*- coding: utf-8 -*-
"""El ACS se cae a veces solo en Chrome y la app decia «MAC o serial no encontrada» aunque existia:
automatico = Chrome y, si no encuentra o falla, Edge; ajuste «Navegador del ACS»; «Reintentar con otro navegador»."""
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_acsnav_"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import navegador  # noqa: E402
import portal_csr as P  # noqa: E402

NO_ESTA = "El portal no devolvio el dispositivo (no existe o no cargo)."


def falso(respuestas):
    """_consultar_en simulado: por navegador, una excepcion o el dict del dispositivo."""
    llamadas = []

    def f(nav, *a):
        llamadas.append(nav)
        r = respuestas[nav]
        if isinstance(r, BaseException):
            raise r
        return dict(r)
    return f, llamadas


class PruebasLector(unittest.TestCase):
    def consultar(self, respuestas, navegador="auto"):
        f, llamadas = falso(respuestas)
        with mock.patch.object(P, "_consultar_en", f), mock.patch("builtins.print"):
            try:
                return P.consultar("serial", "X", "u", "k", navegador=navegador), llamadas
            except P.PortalError as e:
                return e, llamadas

    def test_orden(self):
        self.assertEqual(P.orden_navegadores("auto"), ("chrome", "edge"))
        self.assertEqual(P.orden_navegadores(""), ("chrome", "edge"))
        self.assertEqual(P.orden_navegadores("raro"), ("chrome", "edge"))
        self.assertEqual(P.orden_navegadores("EDGE"), ("edge",))
        self.assertEqual(P.orden_navegadores("firefox"), ("firefox",))

    def test_chrome_no_encuentra_y_edge_si(self):
        r, ll = self.consultar({"chrome": P.PortalError(NO_ESTA, "no_encontrado"), "edge": {"ip": "10.1.1.1"}})
        self.assertEqual(ll, ["chrome", "edge"])
        self.assertEqual((r["ip"], r["navegador"]), ("10.1.1.1", "edge"))
        self.assertIn("Chrome", r["avisos"][0])

    def test_chrome_bien_no_prueba_edge(self):
        r, ll = self.consultar({"chrome": {"ip": "10.1.1.1"}, "edge": AssertionError("no debia")})
        self.assertEqual((ll, r["navegador"]), (["chrome"], "chrome"))
        self.assertNotIn("avisos", r)

    def test_no_esta_en_ninguno(self):
        e, ll = self.consultar({"chrome": P.PortalError(NO_ESTA, "no_encontrado"),
                                "edge": P.PortalError(NO_ESTA, "no_encontrado")})
        self.assertEqual(ll, ["chrome", "edge"])
        self.assertEqual(e.codigo, "no_encontrado")             # el script lo muestra como MAC/serial no encontrada
        self.assertIn("probado en Chrome y Edge", str(e))

    def test_chrome_no_abre_y_edge_si(self):
        r, ll = self.consultar({"chrome": SystemExit("No se pudo abrir ningun navegador"), "edge": {"ip": "1.1.1.1"}})
        self.assertEqual(r["navegador"], "edge")

    def test_clave_rechazada_no_se_repite(self):
        e, ll = self.consultar({"chrome": P.PortalError("No se pudo iniciar sesion. Clave invalida", "clave"),
                                "edge": AssertionError("no debia")})
        self.assertEqual((ll, e.codigo), (["chrome"], "clave"))

    def test_elegido_a_mano_solo_ese(self):
        e, ll = self.consultar({"edge": P.PortalError(NO_ESTA, "no_encontrado")}, navegador="edge")
        self.assertEqual((ll, e.codigo), (["edge"], "no_encontrado"))
        self.assertNotIn("probado en", str(e))
        r, ll = self.consultar({"firefox": {"ip": "1.1.1.1"}}, navegador="firefox")
        self.assertEqual(r["navegador"], "firefox")

    def test_dos_errores_distintos_se_juntan(self):
        e, ll = self.consultar({"chrome": P.PortalError(NO_ESTA, "no_encontrado"), "edge": RuntimeError("timeout")})
        self.assertIn("Chrome:", str(e))
        self.assertIn("Edge: timeout", str(e))
        self.assertEqual(e.codigo, "")                        # Edge fallo por otra cosa: no se afirma «no encontrada»

    def test_linea_de_comandos(self):
        with mock.patch.object(P, "consultar", return_value={"ip": "1"}) as c, \
                mock.patch.object(sys, "argv", ["portal_csr.py", "--modo", "mac", "--valor", "x", "--json",
                                                "--navegador", "edge"]), mock.patch("builtins.print"):
            P.main()
        self.assertEqual(c.call_args.kwargs["navegador"], "edge")


class PruebasAbrir(unittest.TestCase):
    def test_edge_directo(self):
        from selenium import webdriver
        with mock.patch.object(webdriver, "Edge", return_value="EDGE") as edge, \
                mock.patch.object(webdriver, "Chrome", side_effect=AssertionError("no debia")):
            d = navegador.abrir_navegador(tempfile.mkdtemp(), log=lambda m: None, navegador="edge")
        self.assertEqual(d, "EDGE")
        self.assertTrue(edge.called)

    def test_firefox_no_instalado(self):
        from selenium import webdriver
        with mock.patch.object(webdriver, "Firefox", side_effect=Exception("binary not found")):
            with self.assertRaises(RuntimeError) as c:
                navegador.abrir_navegador(tempfile.mkdtemp(), log=lambda m: None, navegador="firefox")
        self.assertIn("instalado", str(c.exception))


class PruebasScriptYVentana(unittest.TestCase):
    def fuente(self, n):
        with open(os.path.join(RAIZ, n), encoding="utf-8") as f:
            return f.read()

    def test_script_pasa_el_navegador(self):
        s = self.fuente("SCRIPT_HAC_ZAC_UNIFICADO.py")
        self.assertIn('"--navegador", navegador]', s)
        self.assertIn('nav = navegador_acs(solo_ascii(sol.get("navegador", "") or ""))', s)
        self.assertIn('leer_ajuste("navegador_acs", "auto")', s)
        lista = re.search(r"NAVEGADORES_ACS = \(([^)]*)\)", s).group(1)
        from hac_zac.panel import PanelAjustes
        self.assertEqual(set(re.findall(r'"(\w+)"', lista)), {v for v, _ in PanelAjustes.NAVEGADORES_ACS})

    def test_ajuste_por_defecto_y_se_conserva(self):
        from hac_zac import servicio
        self.assertEqual(servicio.AJUSTES_DEFECTO["navegador_acs"], "auto")
        aj = dict(servicio.cargar_ajustes(), navegador_acs="edge")
        servicio.guardar_ajustes(aj)
        self.assertEqual(servicio.cargar_ajustes()["navegador_acs"], "edge")

    def test_navegador_pedido_solo_para_esa_solicitud(self):
        import hac_zac_gui as G
        self.assertEqual(G.navegador_pedido(("edge", "65300"), "65300"), "edge")
        self.assertEqual(G.navegador_pedido(("edge", "65300"), "65301"), "")
        self.assertEqual(G.navegador_pedido(None, "65300"), "")

    def test_reintentar_en_otro_navegador_lo_envia_al_script(self):
        import tkinter as tk
        try:
            r = tk.Tk()
            r.destroy()
        except tk.TclError:
            self.skipTest("sin pantalla")
        import hac_zac_gui as G
        carpeta = tempfile.mkdtemp()
        app = G.App(carpeta, demo=True)
        app.withdraw()
        try:
            app.t_sol.insert("1.0", "++++++SOLICITUD ID: 65300++++++\nCUENTA RR: 12345678\nSERIAL ONT: HWTC1234\n"
                                    "ANCHO DE BANDA: 300\nREQUIERE IP BRIDGE? NO\n")
            with mock.patch.object(app, "_plantilla_guardada_o_preguntar", return_value=True), \
                    mock.patch("hac_zac.cola.pendiente_de_documentar", return_value=None):
                app._reintentar(navegador="edge")
                app._iniciar()
            with open(os.path.join(carpeta, "solicitud.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["navegador"], "edge")
            self.assertIsNotNone(app.b_otro_nav)
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
