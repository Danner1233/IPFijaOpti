# -*- coding: utf-8 -*-
"""«⚡ Asignarme ya»: el PEM que no quiere descansar entre cuentas lo salta; si no lo pulsa, descansa."""
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_ya_"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hac_zac import cola, presencia as P, reparto_equipo as R  # noqa: E402

AHORA = datetime(2026, 12, 7, 10, 0, 0)
ROSTER = [{"nombre": "Ana", "activo": True, "ultimo": "2026-12-07T08:00:00"},
          {"nombre": "Beto", "activo": True, "ultimo": "2026-12-07T09:00:00"}]
PRES = {"ana": "en_linea", "beto": "en_linea"}


def utc(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def libre(i):
    return {"ID": i, "Created": utc(AHORA - timedelta(minutes=30 - i)), "PEM_ASIGNADO": "", "Est_Seg": "Sin Asignar",
            "ActivApoyo": "No", "Observaciones": ""}


def cerrada(pem, hace_s):
    return {"ID": 900, "Created": utc(AHORA - timedelta(minutes=20)), "Modified": utc(AHORA - timedelta(seconds=hace_s)),
            "PEM_ASIGNADO": pem, "Est_Seg": "Exitosa", "ActivApoyo": "No", "Observaciones": ""}


class Reparto(unittest.TestCase):
    def test_sin_pulsar_descansa(self):
        items = [libre(1), libre(2), cerrada("Ana", 5)]
        self.assertEqual(R.en_descanso(items, ROSTER, AHORA), {"Ana": 85})
        self.assertEqual([n for _, n in R.plan(items, ROSTER, PRES, AHORA)], ["Beto"])

    def test_pulso_asignarme_ya_recibe_de_una(self):
        items = [libre(1), libre(2), cerrada("Ana", 5)]
        self.assertEqual(R.en_descanso(items, ROSTER, AHORA, saltan={"ana"}), {})
        self.assertEqual(sorted(n for _, n in R.plan(items, ROSTER, PRES, AHORA, saltan={"ana"})), ["Ana", "Beto"])


class Local(unittest.TestCase):
    def setUp(self):
        cola._escribir("ultimo_cierre.json", {})
        cola._escribir("sin_descanso.json", {})

    def test_boton_solo_en_el_descanso(self):
        self.assertFalse(P.en_mi_descanso(None, AHORA), "sin cierre no hay descanso")
        P.marcar_cierre(AHORA)
        self.assertTrue(P.en_mi_descanso(None, AHORA + timedelta(seconds=30)))
        self.assertFalse(P.en_mi_descanso(None, AHORA + timedelta(seconds=200)), "ya paso")
        self.assertFalse(P.en_mi_descanso({"pocas": 0, "cuatro": 0, "muchas": 0}, AHORA + timedelta(seconds=5)),
                         "quien escogio 0 nunca descansa: no hay boton")

    def test_vale_hasta_recibir_la_siguiente(self):
        P.marcar_cierre(AHORA)
        P.saltar_descanso(AHORA + timedelta(seconds=10))
        self.assertTrue(P.sin_descanso_vigente("", AHORA + timedelta(seconds=20)))
        self.assertIsNone(P.sin_descanso_vigente("66893", AHORA + timedelta(seconds=20)), "ya recibio")
        self.assertIsNone(P.sin_descanso_vigente("", AHORA + timedelta(seconds=10 + P.SIN_DESCANSO_S)))
        P.marcar_cierre(AHORA + timedelta(minutes=2))
        self.assertIsNone(P.sin_descanso_vigente("", AHORA + timedelta(minutes=2, seconds=5)),
                          "al cerrar la siguiente vuelve a descansar")


class Publicado(unittest.TestCase):
    def setUp(self):
        self.c = tempfile.mkdtemp(prefix="hz_ya_eq_")

    def tearDown(self):
        shutil.rmtree(self.c, ignore_errors=True)

    def test_el_admin_lo_ve(self):
        ahora = datetime.now()
        P.publicar(self.c, "Ana Uno", ahora, False, ahora=ahora, sin_descanso=ahora)
        P.publicar(self.c, "Beto Dos", ahora, False, ahora=ahora)
        self.assertEqual(R.sin_descanso_por_nombre(self.c, ahora), {"ana uno"})

    def test_con_solicitud_no_se_publica(self):
        ahora = datetime.now()
        reg = P.publicar(self.c, "Ana Uno", ahora, False, ahora=ahora, caso="66893", sin_descanso=ahora)
        self.assertNotIn("sin_descanso", reg)
        self.assertEqual(R.sin_descanso_por_nombre(self.c, ahora), set())


class Ventana(unittest.TestCase):
    def test_boton_aparece_y_se_va(self):
        import tkinter as tk
        import hac_zac_gui
        try:
            raiz = tk.Tk()
            raiz.withdraw()
        except tk.TclError:
            self.skipTest("sin pantalla")
        carpeta = tempfile.mkdtemp(prefix="hz_ya_app_")
        a = hac_zac_gui.App(carpeta, demo=True)
        try:
            a._ver_asignarme_ya(True)
            a.update_idletasks()
            self.assertTrue(a.b_ya.winfo_manager())
            self.assertIn("Asignarme ya", a.b_ya.cget("text"))
            a._ver_asignarme_ya(False)
            self.assertFalse(a.b_ya.winfo_manager())
        finally:
            a.destroy()
            raiz.destroy()
            shutil.rmtree(carpeta, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
