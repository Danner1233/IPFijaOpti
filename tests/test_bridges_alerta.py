# -*- coding: utf-8 -*-
"""Casos bridge TCO/INCLA compartidos, No exitosa / Escalamiento sin .txt y alerta al admin por cuenta demorada."""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_bri_"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from hac_zac import bridges, estados, plantilla as pl, presencia, solicitudes  # noqa: E402

AHORA = datetime(2026, 12, 2, 10, 0)


def datos(numero="INCLA-1001", red="ATP", **extra):
    d = {"numero": numero, "red": red, "solicitud": "65300", "rr": "12345678", "serial": "HWTC12345678",
         "mac": "", "ont": "CLIENTE_DEMO_12345678_BRIDGE", "ip": "10.1.1.10", "ip_bridge": "10.1.1.11",
         "direccionamiento": "IP: 10.1.1.10\nBRIDGE: 10.1.1.11", "creado_por": "Danner Arias"}
    d.update(extra)
    return d


class PruebasBridges(unittest.TestCase):
    def setUp(self):
        self.c = tempfile.mkdtemp(prefix="equipo_")

    def test_registra_con_quien_lo_creo(self):
        r = bridges.registrar(self.c, datos(), AHORA)
        self.assertEqual((r["tipo"], r["numero"], r["estado"], r["creado_por"]),
                         ("INCLA", "INCLA-1001", bridges.PENDIENTE, "Danner Arias"))
        self.assertTrue(os.path.isfile(os.path.join(self.c, "bridges", "INCLA_INCLA-1001.json")))

    def test_onnet_es_tco_y_claro_no_aplica(self):
        self.assertEqual(bridges.registrar(self.c, datos("777", "ONNET"))["tipo"], "TCO")
        with self.assertRaises(ValueError):
            bridges.registrar(self.c, datos("888", "CLARO"))
        with self.assertRaises(ValueError):
            bridges.registrar("", datos())
        with self.assertRaises(ValueError):
            bridges.registrar(self.c, datos(" "))

    def test_filtros(self):
        bridges.registrar(self.c, datos("A1"), AHORA)
        bridges.registrar(self.c, datos("T1", "ONNET", solicitud="65400", rr="999", creado_por="Juan"), AHORA)
        self.assertEqual(len(bridges.listar(self.c)), 2)
        self.assertEqual([r["numero"] for r in bridges.listar(self.c, red="ONNET")], ["T1"])
        self.assertEqual([r["numero"] for r in bridges.listar(self.c, texto="65400")], ["T1"])
        self.assertEqual([r["numero"] for r in bridges.listar(self.c, texto="hwtc")], ["A1", "T1"])
        self.assertEqual([r["numero"] for r in bridges.listar(self.c, texto="juan")], ["T1"])

    def test_resolver_y_reabrir(self):
        bridges.registrar(self.c, datos(), AHORA)
        a = bridges.listar(self.c)[0]["_archivo"]
        r = bridges.cambiar_estado(self.c, a, True, "Laura", AHORA + timedelta(days=3))
        self.assertEqual((r["estado"], r["resuelto_por"]), (bridges.RESUELTO, "Laura"))
        self.assertEqual(bridges.listar(self.c, bridges.PENDIENTE), [])
        self.assertEqual(bridges.dias(bridges.listar(self.c)[0]), 3)
        bridges.cambiar_estado(self.c, a, False, "Laura")
        self.assertEqual(len(bridges.listar(self.c, bridges.PENDIENTE)), 1)

    def test_volver_a_registrar_no_pierde_creador_ni_estado(self):
        bridges.registrar(self.c, datos(), AHORA)
        bridges.cambiar_estado(self.c, "INCLA_INCLA-1001.json", True, "Laura")
        r = bridges.registrar(self.c, datos(creado_por="Otro", serial=""), AHORA + timedelta(hours=1))
        self.assertEqual((r["creado_por"], r["estado"], r["serial"]), ("Danner Arias", bridges.RESUELTO,
                                                                       "HWTC12345678"))

    def test_dias_pendiente(self):
        bridges.registrar(self.c, datos(), AHORA)
        self.assertEqual(bridges.dias(bridges.listar(self.c)[0], AHORA + timedelta(days=2, hours=1)), 2)

    def test_datos_de_la_solicitud(self):
        rec = {"id": "65300", "rr": "12345678", "red": "ATP", "cliente": "Cliente Demo", "serial": "HWTC1",
               "mac": "aa:bb", "txt_sol": ""}
        d = pl.DatosPlantilla(ip="10.1.1.10", mascara="255.255.255.0", gateway="10.1.1.1", ip_bridge="10.1.1.11",
                              mascara_bridge="255.255.255.0", gateway_bridge="10.1.1.1")
        x = bridges.datos_de_solicitud(rec, d, "INCLA-5", "Danner Arias")
        self.assertEqual((x["ont"], x["serial"], x["mac"], x["ip_bridge"]),
                         ("CLIENTE_DEMO_12345678_BRIDGE", "HWTC1", "aa:bb", "10.1.1.11"))
        self.assertIn("10.1.1.11", x["direccionamiento"])


class PruebasNoSeGuardan(unittest.TestCase):
    def test_se_guarda(self):
        self.assertTrue(estados.se_guarda("Exitosa"))
        self.assertTrue(estados.se_guarda(""))
        self.assertFalse(estados.se_guarda("No exitosa"))
        self.assertFalse(estados.se_guarda("Escalamiento"))

    def test_historial_no_las_cuenta_sin_guardar(self):
        for r in ("No exitosa", "Escalamiento"):
            self.assertIsNone(solicitudes.plantilla_guardada({"preview": "PLANTILLA", "resultado": r}))
        self.assertIs(solicitudes.plantilla_guardada({"preview": "PLANTILLA", "resultado": "Exitosa"}), False)


class PruebasAlertaDemora(unittest.TestCase):
    def fila(self, minutos, limite=15, caso="65990", estado="en_linea"):
        return {"nombre": "Carlos", "estado": estado, "caso": caso,
                "tiempo": {"desde": (AHORA - timedelta(minutes=minutos)).isoformat(), "limite": limite, "red": "CLARO"}}

    def test_demora(self):
        d = presencia.demora(self.fila(18), AHORA)
        self.assertTrue(d["excedido"])
        self.assertEqual(d["texto"], "18/15 min ⚠")
        self.assertFalse(presencia.demora(self.fila(20, 30), AHORA)["excedido"])
        self.assertIsNone(presencia.demora({"caso": "", "tiempo": {}}, AHORA))

    def test_avisa_una_sola_vez_por_solicitud(self):
        ya = set()
        self.assertEqual(len(presencia.nuevas_demoras([self.fila(18)], ya, AHORA)), 1)
        self.assertEqual(presencia.nuevas_demoras([self.fila(19)], ya, AHORA), [])
        self.assertEqual(len(presencia.nuevas_demoras([self.fila(18, caso="65991")], ya, AHORA)), 1)
        self.assertEqual(presencia.nuevas_demoras([self.fila(5, caso="1")], ya, AHORA), [])
        self.assertEqual(presencia.nuevas_demoras([self.fila(50, caso="2", estado="desconectado")], ya, AHORA), [])

    def test_publicar_y_leer_el_tiempo(self):
        c = tempfile.mkdtemp()
        t = {"desde": (AHORA - timedelta(minutes=40)).isoformat(), "limite": 30, "red": "ATP"}
        presencia.publicar(c, "Carlos", AHORA, True, AHORA, caso="65990", tiempo=t)
        f = presencia.equipo(c, AHORA)[0]
        self.assertEqual(f["tiempo"]["limite"], 30)
        d = presencia.demora(f, AHORA)
        self.assertEqual(d["texto"], "40/30 min ⚠")
        self.assertIn("⏱ 40/30 min ⚠", presencia.situacion(f["estado"], f["caso"], tiempo=d)[1])

    def test_sin_caso_no_publica_tiempo(self):
        c = tempfile.mkdtemp()
        presencia.publicar(c, "Carlos", AHORA, False, AHORA, tiempo={"desde": AHORA.isoformat(), "limite": 15})
        self.assertIsNone(presencia.equipo(c, AHORA)[0]["tiempo"])


class PruebasPestana(unittest.TestCase):
    def test_pestana_bridges_se_arma(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("sin pantalla")
        root.withdraw()
        try:
            from hac_zac import panel, panel_bridges
            from hac_zac_gui import C, FONT

            def boton(p, texto, cmd, primario=False, ancho=10):
                return tk.Button(p, text=texto, command=cmd)
            panel.configurar(C, FONT, boton)
            c = tempfile.mkdtemp()
            bridges.registrar(c, datos())

            class Sv:
                ajustes = {"carpeta_equipo": c, "pem_nombre": "Laura"}
            v = panel_bridges.PanelBridges(root, Sv())
            v.pack()
            root.update()
            self.assertEqual(len(v.t.get_children()), 1)
            v.t.selection_set(v.t.get_children()[0])
            v._detalle()
            self.assertEqual(v.campos["serial"].get(), "HWTC12345678")
            v.cb_red.set("ONNET")
            v.refrescar()
            self.assertEqual(len(v.t.get_children()), 0)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
