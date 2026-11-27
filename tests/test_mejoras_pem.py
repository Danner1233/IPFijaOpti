# -*- coding: utf-8 -*-
"""Mejoras de noviembre: descanso configurable, alerta de asignado, documentar obligatorio, soporte, historial por
dias, inicio al A9K largo/normal y Capa 3 a mano."""
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

os.environ["HAC_ZAC_DATOS"] = tempfile.mkdtemp(prefix="hz_mp_")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from hac_zac import cola, panel, panel_centro as PC, reparto_equipo as R, reportes  # noqa: E402
from hac_zac.servicio import Servicio  # noqa: E402

with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
    SRC = f.read()
AHORA = datetime(2026, 11, 26, 10, 0)


def utc(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def libre(i):
    return {"ID": i, "Created": utc(AHORA - timedelta(minutes=30)), "PEM_ASIGNADO": "", "Est_Seg": "Sin Asignar",
            "ActivApoyo": "No", "Observaciones": ""}


def cerrada(pem, hace_s):
    return {"ID": 900, "Created": utc(AHORA - timedelta(minutes=20)), "Modified": utc(AHORA - timedelta(seconds=hace_s)),
            "PEM_ASIGNADO": pem, "Est_Seg": "Exitosa", "ActivApoyo": "No", "Observaciones": ""}


ROSTER = [{"nombre": "Ana", "activo": True, "franja": "", "ultimo": ""}]
PRES = {"ana": "en_linea"}


class PruebasDescanso(unittest.TestCase):
    def test_por_defecto(self):
        self.assertEqual([R.descanso_s(n) for n in (1, 3, 4, 5, 9)], [90, 90, 45, 0, 0])

    def test_cada_pem_escoge_el_suyo(self):
        items = [libre(1), libre(2), cerrada("Ana", 5)]
        self.assertEqual(R.en_descanso(items, ROSTER, AHORA), {"Ana": 85}, "sin escoger: 1 min 30 s")
        por_pem = {"ana": {"pocas": 0, "cuatro": 10, "muchas": 0}}
        self.assertEqual(R.en_descanso(items, ROSTER, AHORA, por_pem=por_pem), {}, "Ana escogio 0: le llega de una")
        self.assertEqual([n for _, n in R.plan(items, ROSTER, PRES, AHORA, por_pem=por_pem)], ["Ana"])
        roster2 = ROSTER + [{"nombre": "Beto", "activo": True, "franja": "", "ultimo": ""}]
        items2 = items + [dict(cerrada("Beto", 5), ID=901)]
        self.assertEqual(R.en_descanso(items2, roster2, AHORA, por_pem=por_pem), {"Beto": 85},
                         "Beto no escogio: usa el de siempre")

    def test_se_publica_en_la_presencia(self):
        from hac_zac import presencia
        c = tempfile.mkdtemp()
        ahora = datetime.now()
        presencia.publicar(c, "Ana", ahora, False, ahora, descanso={"pocas": 30, "cuatro": 15, "muchas": 0})
        presencia.publicar(c, "Beto", ahora, False, ahora)
        self.assertEqual(R.descansos_por_nombre(c), {"ana": {"pocas": 30, "cuatro": 15, "muchas": 0}})

    def test_valores_fuera_de_rango(self):
        with self.assertRaises(ValueError):
            R.validar_ritmo(-1, 0, 0)
        with self.assertRaises(ValueError):
            R.validar_ritmo("abc", 0, 0)
        self.assertEqual(R.validar_ritmo("", "20", 5), {"pocas": 0, "cuatro": 20, "muchas": 5})
        self.assertIsNone(R.normalizar_ritmo({"pocas": "x"}))

    def test_tope_de_90_segundos(self):
        self.assertEqual(R.RITMO_MAX_S, 90)
        self.assertEqual(R.validar_ritmo(90, 90, 90), {"pocas": 90, "cuatro": 90, "muchas": 90})
        for malo in (91, 300):
            with self.assertRaises(ValueError):
                R.validar_ritmo(malo, 0, 0)
        self.assertEqual(R.normalizar_ritmo({"pocas": 300, "cuatro": 10}), {"pocas": 90, "cuatro": 10},
                         "un valor viejo publicado mayor al tope se toma como 90")


class PruebasAlertaYDocumentar(unittest.TestCase):
    def setUp(self):
        cola._escribir("cola.json", {"solicitudes": []})

    def poner(self, id_, estado):
        c = cola._cola()
        c["solicitudes"].append({"id": id_, "estado": estado, "asignado": "Ana Rojas", "recibida": "",
                                 "datos": {"rr": "1"}, "plantilla": "X"})
        cola._escribir("cola.json", c)

    def test_alerta_solo_de_las_nuevas(self):
        avisos = []
        p = types.SimpleNamespace(sv=types.SimpleNamespace(ajustes={"pem_nombre": "Ana Rojas"}),
                                  al_asignar=lambda n: avisos.append([s["id"] for s in n]))
        self.poner("1", "asignada")
        PC.PanelCola._avisar_nuevas(p)
        self.assertEqual(avisos, [], "las que ya estaban al abrir no avisan")
        self.poner("2", "asignada")
        PC.PanelCola._avisar_nuevas(p)
        PC.PanelCola._avisar_nuevas(p)
        self.assertEqual(avisos, [["2"]], "avisa una sola vez")

    def test_no_procesa_otra_sin_documentar(self):
        self.poner("10", "por_documentar")
        self.poner("11", "asignada")
        self.assertEqual(cola.pendiente_de_documentar()["id"], "10")
        self.assertIsNone(cola.pendiente_de_documentar(excepto="10"))
        procesadas = []
        p = types.SimpleNamespace(auto_proc=types.SimpleNamespace(get=lambda: True), ocupado=lambda: False,
                                  procesar=procesadas.append)
        PC.PanelCola._auto_procesar(p)
        self.assertEqual(procesadas, [], "procesar solo no arranca la siguiente")
        self.assertIn("10", PC.texto_documentar("10"))


class PruebasSoporte(unittest.TestCase):
    def setUp(self):
        self.sv = Servicio()
        self.sv.ajustes.update({"pem_nombre": "Ana Rojas", "carpeta_equipo": tempfile.mkdtemp()})
        self.sv.store.guardar({"id": "65999", "rr": "7", "resultado": "No exitosa", "red": "CLARO",
                               "cerrada_en": (datetime.now() - timedelta(hours=3)).isoformat(timespec="seconds"),
                               "reporte_firma": "x", "txt_sol": "SOLICITUD ID: 65999"})
        self.key = self.sv.store.clave("65999", "7")

    def test_dentro_de_24_h(self):
        rec = self.sv.store.cargar(self.key)
        self.assertEqual(self.sv.puede_retomar(rec), (True, ""))
        rec = self.sv.retomar_soporte(self.key, "El técnico volvió a llamar")
        self.assertNotIn("cerrada_en", rec)
        self.assertEqual(rec["soporte_activo"], "El técnico volvió a llamar")
        self.assertEqual(rec["soportes"][0]["resultado_anterior"], "No exitosa")
        filas = reportes.leer(self.sv.ajustes["carpeta_equipo"], "solicitudes", datetime.now())
        self.assertEqual((filas[0]["Registro"], filas[0]["Observación"]),
                         ("Retomada como soporte", "El técnico volvió a llamar"))
        self.assertEqual(reportes.registrar_solicitud(self.sv.ajustes["carpeta_equipo"], "Ana Rojas",
                                                      dict(rec, resultado="Exitosa")), "Soporte")

    def test_mas_de_24_h_no(self):
        rec = dict(self.sv.store.cargar(self.key), cerrada_en=(datetime.now() - timedelta(hours=30)).isoformat())
        ok, motivo = self.sv.puede_retomar(rec)
        self.assertFalse(ok)
        self.assertIn("24 h", motivo)


class PruebasHistorial(unittest.TestCase):
    def test_fecha(self):
        self.assertEqual(panel.fecha_historial({"creada": "2026-11-26T10:00:00"}), "2026-11-26")
        self.assertEqual(panel.fecha_historial({"actualizada": "2026-11-25T09:00:00"}), "2026-11-25")


class PruebasAjustesDescanso(unittest.TestCase):
    def test_guardar_mi_tiempo(self):
        aj, publicado = {}, []
        campos = {"pocas": "0", "cuatro": "30", "muchas": "0"}
        yo = types.SimpleNamespace(sv=types.SimpleNamespace(ajustes=aj), al_descanso=lambda: publicado.append(1),
                                   e_descanso={k: types.SimpleNamespace(get=lambda v=v: v) for k, v in campos.items()},
                                   lbl=types.SimpleNamespace(config=lambda **k: None))
        with mock.patch("hac_zac.servicio.guardar_ajustes"), mock.patch.dict(panel.C, {"ok": "#2f7a45"}):
            panel.PanelAjustes._guardar_descanso(yo)
        self.assertEqual((aj["mi_descanso"], publicado), ({"pocas": 0, "cuatro": 30, "muchas": 0}, [1]))


class PruebasAjustesPersisten(unittest.TestCase):
    def test_no_se_pierden_al_reabrir(self):
        from hac_zac import servicio
        aj = servicio.cargar_ajustes()
        aj.update({"a9k_inicio": "normal", "mi_descanso": {"pocas": 0, "cuatro": 20, "muchas": 0},
                   "admin_respaldo": False})
        servicio.guardar_ajustes(aj)
        otra = servicio.cargar_ajustes()
        self.assertEqual((otra["a9k_inicio"], otra["mi_descanso"]["cuatro"], otra["admin_respaldo"]),
                         ("normal", 20, False))


class PruebasScript(unittest.TestCase):
    def test_inicio_largo_o_normal(self):
        i = SRC.index("def login_a9k():")
        bloque = SRC[i:i + 700]
        self.assertIn('leer_ajuste("a9k_inicio", "largo") == "normal"', bloque)
        self.assertIn("ssh_login(CAPA3_INICIAL, [\"#\"])", bloque)

    def test_capa3_a_mano_si_falla_el_paso_2(self):
        i = SRC.index('UI.paso(2, "Entrando al A9K y descubriendo el Capa 3")')
        bloque = SRC[i:i + 1100]
        for txt in ("descubrir_capa3(ont_ip)", "volver_al_jump_host()", "pedir_capa3_manual(err)", "raise err",
                    "if a9k_ok:\n        salir_a9k()"):
            self.assertIn(txt, bloque)

    def test_ajustes_guarda_el_inicio(self):
        aj = {}
        yo = types.SimpleNamespace(sv=types.SimpleNamespace(ajustes=aj), a9k=types.SimpleNamespace(get=lambda: "normal"),
                                   lbl=types.SimpleNamespace(config=lambda **k: None))
        with mock.patch("hac_zac.servicio.guardar_ajustes"), mock.patch.dict(panel.C, {"ok": "#2f7a45"}):
            panel.PanelAjustes._guardar_a9k(yo)
        self.assertEqual(aj["a9k_inicio"], "normal")


if __name__ == "__main__":
    unittest.main()
