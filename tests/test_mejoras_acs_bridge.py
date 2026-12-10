# -*- coding: utf-8 -*-
"""Mejoras de diciembre: fallas del ACS documentadas de una en SP, filtro RR/nombre contra el ACS, historial sin
borrar, «Retomando cuenta» (no se le asigna), ausente por uso del computador, respaldo a 2 min, boton «Bridge»
(plantilla del TCO ONNET / INCLA ATP) y la tarjeta de ID de reserva / ID de servicio."""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_mab_"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tests"))
from hac_zac import bridges, estados, presencia, reparto_equipo as R, plantilla as P  # noqa: E402
from hac_zac.servicio import Servicio  # noqa: E402
from test_acs_carpetas import funciones_script  # noqa: E402

with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
    SCRIPT = f.read()

# solicitud ONNET de ejemplo (la que paso Danner) y lo que trae la ONT en el ACS
SOL_ONNET = """++++++SOLICITUD ID: 66893++++++


TIPO SOLICITUD CONFIG:

PROPIEDAD RED: ONNET

SERVICIO SOBRE ATP:
NAP ATP:
DIRECCIÓN CLIENTE:
ID HANDLE:
ID RESERVA ATP:
ID SERVICIO ATP:
SERVICIO SOBRE ONNET:
NAP ONNET: PRUEBA-CTA2-001-01(SS2)
DIRECCIÓN CLIENTE:
PLACE ID: 0
ID RESERVA ONNET: aaaaaaaa-1111-2222-3333-444444444444
ID SERVICIO ONNET: bbbbbbbb-5555-6666-7777-888888888888
NODO: XX0001

CUENTA RR: 87654321.0000000
OT/LLs RR: 400000001
NOMBRE CLIENTE: PEDRO PRUEBA PEREZ LOPEZ
REGIONAL: Occidente
CIUDAD: Ciudad
CÓDIGO SERVICIO: I9F
SERIAL ONT: 00:11:22:33:44:55
MAC ONT:
ANCHO DE BANDA: 950

ALIADO: CONECTAR
TIPO ACTIVIDAD: Brownfield
REQUIERE IP BRIDGE? NO
"""
ACS = """Subscriber info
User name: PEDRO PRUEBA PEREZ LOPEZ
User location: XXX
mycust03: PYME
mycust04: 87654321

Device information
Serial number: ZTEG00000001
Manufacturer: ZTE
Manufacturer OUI: 001122
Product class: F6601P
Hardware version: V1.0
Firmware version: V1.0.0
IP address: 10.0.0.10
Mac address: 00:11:22:33:44:55
"""
OLT = "OH_PRUEBA_I_7360_Ciudad_Nodo_5"


def sol(nombre="DANNER", rr="12345678", red="CLARO"):
    return "SOLICITUD ID: 1\nPROPIEDAD RED: %s\nCUENTA RR: %s.0000000\nNOMBRE CLIENTE: %s\nREGIONAL: Centro\n" \
           "ALIADO: CONECTAR\n" % (red, rr, nombre)


class PruebasFallasACS(unittest.TestCase):
    def test_no_encontrada_por_serial_o_por_mac(self):
        err = P.ACS_NO_ENCONTRADA + "\n\nRR: 1"
        f = P.falla_acs_sp(err, sol(), es_mac=False)
        self.assertEqual((f["observacion"], f["estado"], f["causa"]),
                         ("Datos mal ingresados por el técnico", estados.NO_EXITOSA,
                          "Solicitud con Inconsistencia en Datos"))
        f = P.falla_acs_sp(err, sol(), es_mac=True)
        self.assertEqual(f["observacion"], "Datos mal ingresados por el técnico u ONT mal activada. "
                                           "Se recomienda reiniciar de fábrica la ONT")
        self.assertEqual(f["estado"], estados.NO_EXITOSA)

    def test_sin_datos_del_cliente_es_escalamiento_de_su_red(self):
        for red, causa in (("ONNET", "ONNET ONT No Sincronizada"), ("ATP", "ATP ONT No Sincronizada"),
                           ("CLARO", "Red Propia ONT No Sincronizada")):
            f = P.falla_acs_sp(P.ACS_MAL_APROVISIONADA, sol(red=red))
            self.assertEqual((f["estado"], f["causa"]), (estados.ESCALAMIENTO, causa))
            self.assertEqual(f["observacion"], "ONT mal activada, no se encuentra la información del cliente para "
                                               "hacer el debido proceso")
        from hac_zac import causas          # las causas existen en la tabla del proceso
        self.assertTrue(causas.buscar(estados.ESCALAMIENTO, "ONNET ONT No Sincronizada"))
        self.assertTrue(causas.buscar(estados.NO_EXITOSA, P.CAUSA_DATOS))

    def test_rr_o_nombre_distintos(self):
        f = P.falla_acs_sp(P.ACS_RR_DIFERENTE + "\n\nRR: 1\n\nACS: X / RR 2", sol())
        self.assertEqual((f["observacion"], f["estado"]), (P.OBS_RR, estados.NO_EXITOSA))
        self.assertEqual(P.falla_acs_sp(P.ACS_NOMBRE_DIFERENTE, sol())["observacion"],
                         "Nombre del cliente enviado por el técnico no concuerda con el de ACS")

    def test_otra_falla_no_se_documenta_sola(self):
        self.assertIsNone(P.falla_acs_sp("No se pudo identificar la IP del Capa 3", sol()))

    def test_en_sp_solo_la_observacion(self):
        f = P.falla_acs_sp(P.ACS_NO_ENCONTRADA + "\n\nRR: 12345678\nREGIONAL: Centro\nALIADO: CONECTAR", sol())
        self.assertNotIn("RR", f["observacion"])
        self.assertNotIn("CONECTAR", f["observacion"])
        # para copiar: la observacion + RR / REGIONAL / ALIADO
        self.assertEqual(P.reporte_falla(sol(), P.ACS_NO_ENCONTRADA),
                         P.OBS_SERIAL + "\n\nRR: 12345678\nREGIONAL: Centro\nALIADO: CONECTAR")


class PruebasFiltroScript(unittest.TestCase):
    def setUp(self):
        self.s = funciones_script()

    def no(self, *a):
        return self.s["cliente_no_concuerda"](*a)

    def test_nombre_con_la_primera_palabra(self):
        for en_sol in ("DANNER", "danner", "danner arias", "Dánner Arias"):
            for en_acs in ("DANNER ARIAS", "ARIAS DANNER"):
                self.assertEqual(self.no(sol(en_sol), en_acs, "12345678"), "", (en_sol, en_acs))
        self.assertEqual(self.no(sol("JOSE"), "DANNER ARIAS", "12345678"), self.s["ACS_NOMBRE_DIFERENTE"])
        self.assertEqual(self.no(sol("Jose Perez"), "DANNER ARIAS", "12345678"), self.s["ACS_NOMBRE_DIFERENTE"])

    def test_nombre_flexible_si_esta_relacionado(self):
        ok = self.s["nombres_relacionados"]
        acs = "INSTITUTON EUROCIENCIAS"
        for tecnico in ("INSTITUTONEUROCIENCIASDE", "institutoneurocienciasde", "INSTITUTO NEUROCIENCIAS",
                        "instituto neurociencias", "Instituto de Neurociencias", "INSTITUTO DE NEUROCIENCIAS",
                        "INSTITUTO NEUROCIENCIAS DE COLOMBIA", "INSTITUTO NEUROCIENCIAS SAS",
                        "Instituto Neurociencias S.A.S.", "INSTITUTO NEUROCIÉNCIAS", "instituto neurociéncias",
                        "INSTITUTO NEURO CIENCIAS", "INST NEUROCIENCIAS", "NEUROCIENCIAS", "neurociencias",
                        "INSTITUTO NEUROCIENCIA", "INSTITUTO NEUROSIENCIAS", "INSTITUTO NEUROCIENCAS",
                        "INSTITUTO NEUROCIENCIASS", "INSTITTUTO NEUROCIENCIAS", "INSTITUTONEUROCIEN", "INSTITUTO",
                        "NEUROCIENCIAS INSTITUTO", "INSTITUTO-NEUROCIENCIAS", "I.N. INSTITUTO NEUROCIENCIAS",
                        "  instituto   neurociencias  ", "INSTITUTO NEUROCIENCIAS LTDA", ""):
            self.assertTrue(ok(tecnico, acs), tecnico)
            self.assertTrue(ok(acs, tecnico), "al reves: " + tecnico)
        self.assertEqual(self.no(sol("INSTITUTONEUROCIENCIASDE"), acs, "12345678"), "")
        self.assertEqual(self.no(sol("institutoneurocienciasde"), "instituton eurociencias", "12345678"), "")
        for tecnico, en_acs in (("DANNER ARIAS", "ARIAS DANNER"), ("DANER ARIAS", "DANNER ARIAS"),
                                ("danner", "DANNER ARIAS MUNIVE"), ("DANNER ARIAS MUNIVE", "danner a"),
                                ("MARIA JOSE GOMEZ", "MARIA JOSÉ GÓMEZ"), ("Ñoño Peña", "NONO PENA"),
                                ("CLINICA DEL SUR S.A.S", "CLINICA SUR"), ("FERRETERIA EL TORNILLO", "FERRETERIA"),
                                ("INC", "INSTITUTO NEUROCIENCIAS COLOMBIA"), ("inc", "Instituto de Neurociencias Colombia")):
            self.assertTrue(ok(tecnico, en_acs), (tecnico, en_acs))

    def test_sin_nada_en_comun_no_pasa(self):
        ok = self.s["nombres_relacionados"]
        for tecnico, en_acs in (("JOSE PEREZ", "INSTITUTON EUROCIENCIAS"), ("CLINICA DEL SUR", "INSTITUTON EUROCIENCIAS"),
                                ("JOSE", "DANNER ARIAS"), ("Jose Perez", "DANNER ARIAS"),
                                ("PANADERIA LA ESPIGA", "INSTITUTON EUROCIENCIAS")):
            self.assertFalse(ok(tecnico, en_acs), (tecnico, en_acs))
        self.assertEqual(self.no(sol("JOSE PEREZ"), "INSTITUTON EUROCIENCIAS", "12345678"),
                         self.s["ACS_NOMBRE_DIFERENTE"])

    def test_rr_igual(self):
        self.assertEqual(self.no(sol(rr="12345678"), "DANNER", "12345679"), self.s["ACS_RR_DIFERENTE"])
        self.assertEqual(self.no(sol(rr="12345678"), "DANNER", "12345678.0"), "")

    def test_la_solicitud_de_ejemplo_pasa(self):
        self.assertEqual(self.no(SOL_ONNET, "PEDRO PRUEBA PEREZ LOPEZ", "87654321"), "")

    def test_sin_dato_no_frena(self):
        self.assertEqual(self.no("SOLICITUD ID: 1\n", "DANNER", "1"), "")

    def test_mismos_textos_que_la_ventana(self):
        self.assertEqual((self.s["ACS_RR_DIFERENTE"], self.s["ACS_NOMBRE_DIFERENTE"]),
                         (P.ACS_RR_DIFERENTE, P.ACS_NOMBRE_DIFERENTE))

    def test_se_mira_antes_de_tocar_equipos_y_no_con_datos_a_mano(self):
        cuerpo = SCRIPT[SCRIPT.index("def pedir_datos_ont"):SCRIPT.index("def main_proceso")]
        i = cuerpo.index("cliente_no_concuerda(txt_sol, nombre, rr)")
        self.assertLess(cuerpo.index("falla_acs(ACS_MAL_APROVISIONADA, txt_sol)"), i)
        self.assertIn("if not manual:", cuerpo[i - 200:i])
        self.assertLess(i, cuerpo.index("RES.update({"))


class PruebasHistorial(unittest.TestCase):
    def test_el_historial_no_se_borra(self):
        with open(os.path.join(RAIZ, "hac_zac", "panel.py"), encoding="utf-8") as f:
            src = f.read()
        hist = src[src.index("class PanelHistorial"):src.index("class PanelIPs")]
        self.assertNotIn("Eliminar", hist)
        self.assertNotIn("store.eliminar", hist)

    def test_registro_sin_hora(self):
        with open(os.path.join(RAIZ, "hac_zac_gui.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn('self.txt_log.insert("end", "%s\\n" % l.get("m", ""))', src)


class PruebasSoporte(unittest.TestCase):
    def setUp(self):
        self.eq = tempfile.mkdtemp()
        self.sv = Servicio()
        self.sv.ajustes.update({"pem_nombre": "Ana Rojas", "carpeta_equipo": self.eq})
        self.sv.store.guardar({"id": "65999", "rr": "7654321", "resultado": "Exitosa", "red": "CLARO",
                               "documentada_en": datetime.now().isoformat(timespec="seconds"),
                               "txt_sol": "SOLICITUD ID: 65999"})
        self.key = self.sv.store.clave("65999", "7654321")

    def test_retomando_hasta_documentarla(self):
        self.assertIsNone(self.sv.soporte_abierto())
        self.sv.retomar_soporte(self.key, "El técnico volvió a llamar")
        self.assertEqual(self.sv.soporte_abierto(), {"id": "65999", "rr": "7654321"})
        self.sv.actualizar(self.key, documentada_en=datetime.now().isoformat(timespec="seconds"))
        self.assertIsNone(self.sv.soporte_abierto(), "documentada: vuelve a recibir")

    def test_el_equipo_lo_ve_y_no_se_le_asigna(self):
        ahora = datetime.now()
        presencia.publicar(self.eq, "Ana Rojas", ahora, False, ahora, soporte={"id": "65999", "rr": "7654321"})
        fila = presencia.equipo(self.eq, ahora)[0]
        self.assertEqual(presencia.situacion(fila["estado"], soporte=fila["soporte"]),
                         ("soporte", "↺ Retomando cuenta 7654321"))
        pres = R.presencia_por_nombre(self.eq, ahora)
        self.assertEqual(pres[R._plano("Ana Rojas")], "soporte")
        roster = [{"nombre": "Ana Rojas", "activo": True, "ultimo": ""}]
        item = {"ID": 1, "Created": "2026-12-07T15:00:00Z", "PEM_ASIGNADO": "", "Est_Seg": "Sin Asignar",
                "ActivApoyo": "No", "Observaciones": ""}
        self.assertEqual(R.plan([item], roster, pres, ahora), [], "retomando: no se le asigna")
        self.assertEqual(len(R.plan([item], roster, {R._plano("Ana Rojas"): "en_linea"}, ahora)), 1)


class PruebasAusenteYRespaldo(unittest.TestCase):
    def test_ausente_por_el_computador(self):
        ahora = datetime(2026, 12, 7, 10, 0)
        hace = lambda m: ahora - timedelta(minutes=m)  # noqa: E731
        from unittest import mock
        with mock.patch.object(presencia, "ultimo_uso_pc", return_value=hace(1)):
            # la app lleva 20 min sin tocarse pero el computador se uso hace 1 min: en linea
            self.assertEqual(presencia.estado_propio(presencia.ultima_actividad(hace(20), ahora), False, ahora),
                             "en_linea")
        with mock.patch.object(presencia, "ultimo_uso_pc", return_value=hace(6)):
            self.assertEqual(presencia.estado_propio(presencia.ultima_actividad(hace(20), ahora), False, ahora),
                             "ausente")
        with mock.patch.object(presencia, "ultimo_uso_pc", return_value=None):      # sin Windows: la app
            self.assertEqual(presencia.ultima_actividad(hace(2), ahora), hace(2))

    def test_uso_real_del_pc(self):
        u = presencia.ultimo_uso_pc()
        if u is not None:
            self.assertLessEqual(u, datetime.now() + timedelta(seconds=1))

    def test_respaldo_a_los_2_minutos(self):
        self.assertEqual(R.RESPALDO_MIN, 2)


class PruebasBridge(unittest.TestCase):
    def rec(self, **k):
        r = {"txt_sol": SOL_ONNET, "txt_acs": ACS, "rr": "87654321", "capa2": OLT, "red": "ONNET",
             "ip_ont": "10.0.0.10", "serial": "ZTEG00000001"}
        r.update(k)
        return r

    def test_plantilla_del_tco_con_el_ejemplo(self):
        self.assertEqual(bridges.plantilla_tco(self.rec()), "\n".join([
            "CTA-RR/87654321/CONFIGURACIÓN MODO BRIDGE",
            "",
            "Cuenta RR: 87654321",
            "OT: 400000001",
            "ProductId: bbbbbbbb-5555-6666-7777-888888888888",
            "Serial number : ZTEG00000001",
            "Product class:  F6601P",
            "OLT: " + OLT,
            "IP: 10.0.0.10"]))

    def test_sin_correr_el_script_saca_lo_del_acs(self):
        t = bridges.plantilla_tco({"txt_sol": SOL_ONNET, "txt_acs": ACS})
        self.assertIn("Serial number : ZTEG00000001", t)       # no la MAC que el tecnico puso como serial
        self.assertIn("IP: 10.0.0.10", t)
        self.assertIn("Cuenta RR: 87654321", t)

    def test_red_neutra_e_ids(self):
        self.assertEqual(bridges.ids_red_neutra(self.rec(red="")),
                         {"red": "ONNET", "reserva": "aaaaaaaa-1111-2222-3333-444444444444",
                          "servicio": "bbbbbbbb-5555-6666-7777-888888888888"})
        atp = SOL_ONNET.replace("PROPIEDAD RED: ONNET", "PROPIEDAD RED: ATP").replace(
            "ID RESERVA ATP:", "ID RESERVA ATP: R-ATP-1").replace("ID SERVICIO ATP:", "ID SERVICIO ATP: S-ATP-1")
        self.assertEqual(bridges.ids_red_neutra({"txt_sol": atp}),
                         {"red": "ATP", "reserva": "R-ATP-1", "servicio": "S-ATP-1"})
        self.assertEqual(bridges.ids_red_neutra({"txt_sol": sol(red="CLARO"), "red": "CLARO"})["red"], "")

    def test_enlace_del_tco(self):
        from hac_zac.registro import URL_CASO_BRIDGE
        self.assertEqual(URL_CASO_BRIDGE["ONNET"],
                         ("TCO", "https://oncoprod.service-now.com/customer?id=customer_homepage"))


class PruebasVentana(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        try:
            r = tk.Tk()
            r.destroy()
        except tk.TclError:
            self.skipTest("sin pantalla")
        import hac_zac_gui as G
        from hac_zac import panel
        self.G, self.panel = G, panel
        self.carpeta = tempfile.mkdtemp()
        self.app = self.root = G.App(self.carpeta, demo=True)
        self.app.withdraw()

    def tearDown(self):
        self.app.update()
        self.app.destroy()

    def test_falla_del_acs_en_la_ventana(self):
        from unittest import mock
        a = self.app
        a.t_sol.insert("1.0", SOL_ONNET)
        a._leer_solicitud()
        a.e_valor.delete(0, "end")
        a.e_valor.insert(0, "00:11:22:33:44:55")                  # MAC
        err = P.ACS_NO_ENCONTRADA + "\n\nRR: 87654321\nREGIONAL: Occidente\nALIADO: CONECTAR"
        a.inicio_run = datetime.now().isoformat()
        a._error_fallo = err
        a._falla_acs = P.falla_acs_sp(err, SOL_ONNET, a._es_mac_run())
        a.rec_actual = a._registrar("error", {"solicitud_id": "66893", "txt_sol": SOL_ONNET}, err)
        a._mostrar_fallo(True)
        self.assertIn("No Exitosa", a.b_sp_falla.cget("text"))
        self.assertEqual(a.b_sp_falla.winfo_manager(), "pack")
        a._copiar_reporte_fallo()
        self.assertEqual(a.clipboard_get(), P.OBS_MAC + "\n\nRR: 87654321\nREGIONAL: Occidente\nALIADO: CONECTAR")
        with mock.patch.object(self.G.messagebox, "askokcancel", return_value=True), \
                mock.patch.object(a.v_res, "_justificar_si_hace_falta", return_value=True), \
                mock.patch("hac_zac.cola.pedir_estado_sp") as pedir:
            a._documentar_falla_acs()
        rec = a.sv.store.cargar(a.rec_actual["key"])
        self.assertEqual((rec["resultado"], rec["causa"], rec["observacion"]),
                         (estados.NO_EXITOSA, P.CAUSA_DATOS, P.OBS_MAC))
        self.assertTrue(rec.get("cerrada_en"), "la cuenta queda terminada (y en el Historial)")
        args = pedir.call_args[0]
        self.assertEqual(args[:4], ("66893", estados.NO_EXITOSA, P.CAUSA_DATOS, P.OBS_MAC))

    def test_documentar_sin_datos_del_script(self):
        """Caso real (MAC no encontrada): el script falla en el ACS antes de mandar la solicitud; el error llega
        sin ID ni RR. «Documentar en SP» debe tomar la solicitud de la ventana."""
        from unittest import mock
        a = self.app
        a.t_sol.insert("1.0", SOL_ONNET)
        a._leer_solicitud()
        a.e_valor.delete(0, "end")
        a.e_valor.insert(0, "001122334455")
        err = P.ACS_NO_ENCONTRADA + "\n\nRR: 87654321\nREGIONAL: Occidente\nALIADO: CONECTAR"
        a.inicio_run = datetime.now().isoformat()
        a._error_fallo = err
        a._falla_acs = P.falla_acs_sp(err, SOL_ONNET, a._es_mac_run())
        a.rec_actual = a._registrar("error", {}, err)
        self.assertIsNone(a.rec_actual, "asi llega del script")
        with mock.patch.object(self.G.messagebox, "askokcancel", return_value=True), \
                mock.patch.object(self.G.messagebox, "showinfo") as aviso, \
                mock.patch.object(a.v_res, "_justificar_si_hace_falta", return_value=True), \
                mock.patch("hac_zac.cola.pedir_estado_sp") as pedir:
            a._documentar_falla_acs()
        aviso.assert_not_called()
        rec = a.sv.store.cargar(a.rec_actual["key"])
        self.assertEqual((rec["id"], rec["rr"]), ("66893", "87654321"))
        self.assertEqual((rec["resultado"], rec["causa"]), (estados.NO_EXITOSA, P.CAUSA_DATOS))
        self.assertTrue(rec.get("cerrada_en"))
        self.assertEqual(pedir.call_args[0][:3], ("66893", estados.NO_EXITOSA, P.CAUSA_DATOS))

    def test_no_documenta_con_la_solicitud_anterior(self):
        a = self.app
        a.rec_actual = {"key": "11111", "id": "11111", "rr": "1"}          # la que fallo antes
        a.t_sol.insert("1.0", SOL_ONNET)
        rec = a._registro_de_la_falla()
        self.assertEqual(rec["id"], "66893")

    def test_tarjeta_de_red_neutra(self):
        a = self.app
        rec = a.sv.store.guardar({"key": "66893", "id": "66893", "rr": "87654321", "txt_sol": SOL_ONNET,
                                  "txt_acs": ACS, "red": "ONNET", "capa2": OLT}) or a.sv.store.cargar("66893")
        a.v_res.cargar(a.sv.store.cargar("66893") or {"key": "66893", "txt_sol": SOL_ONNET, "red": "ONNET"})
        a.update()
        self.assertEqual(a.v_res.card_rn.winfo_manager(), "pack")
        self.assertEqual(a.v_res.ent_rn["reserva"].get(), "aaaaaaaa-1111-2222-3333-444444444444")
        a.v_res._copiar_rn("servicio")
        self.assertEqual(a.clipboard_get(), "bbbbbbbb-5555-6666-7777-888888888888")
        a.v_res.cargar({"key": "1", "txt_sol": sol(red="CLARO"), "red": "CLARO"})
        self.assertEqual(a.v_res.card_rn.winfo_manager(), "", "Claro: sin la tarjeta")

    def test_dialogo_bridge_onnet_y_atp(self):
        rec = {"txt_sol": SOL_ONNET, "txt_acs": ACS, "rr": "87654321", "capa2": OLT, "red": "ONNET"}
        d = self.panel.DialogoBridge(self.root, rec, "ONNET", esperar=False)
        self.assertIn("CTA-RR/87654321/CONFIGURACIÓN MODO BRIDGE", d.t.get("1.0", "end"))
        d._aceptar()
        self.assertIsNone(d.resultado, "sin numero no guarda")
        d.e.insert(0, " TCO0012345 ")
        d._aceptar()
        self.assertEqual(d.resultado, "TCO0012345")
        d = self.panel.DialogoBridge(self.root, dict(rec, red="ATP"), "ATP", esperar=False)
        self.assertIsNone(d.t, "ATP: solo el INCLA")
        d.destroy()

    def test_plantilla_sin_mas_con_bridge_y_regenerar(self):
        with open(os.path.join(RAIZ, "hac_zac", "panel.py"), encoding="utf-8") as f:
            src = f.read()
        vista = src[src.index("# ---- plantilla (columna izquierda"):src.index("# ---------------------------------------------------------------- cargar")]
        self.assertNotIn("Más", vista)
        self.assertNotIn("Netcracker", vista)
        self.assertNotIn("otro nombre", vista)
        self.assertIn('"Bridge"', vista)
        self.assertIn("self.b_regenerar.place(", vista)


if __name__ == "__main__":
    unittest.main()
