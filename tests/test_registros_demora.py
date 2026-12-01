# -*- coding: utf-8 -*-
"""Registros de demora en la carpeta de cada PEM: 'Demoras del PEM.csv' (justificada como demora del PEM) y
'Justificantes/<solicitud>_<RR>/' con el justificante y las fotos (causa externa)."""
import csv
import io
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_dem_"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from hac_zac import cola, reportes, tiempos  # noqa: E402

AHORA = datetime(2026, 12, 2, 10, 30)


def rec_demorada(red="CLARO", minutos=22, demora=None, **extra):
    r = {"id": "65200", "key": "k65200", "rr": "12345678", "resultado": "Exitosa", "red": red,
         "propiedad_red": red, "asignada_en": (AHORA - timedelta(minutes=minutos)).isoformat(timespec="seconds"),
         "documentada_en": AHORA.isoformat(timespec="seconds"), "demora": demora}
    r.update(extra)
    return r


def filas(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(io.StringIO(f.read()), delimiter=";"))


class Base(unittest.TestCase):
    def setUp(self):
        self.c = tempfile.mkdtemp(prefix="equipo_")
        cola._escribir("reportes_pendientes.json", [])
        cola._escribir("justificantes_pendientes.json", [])
        self.pem = os.path.join(self.c, "reportes", "Danner Arias")

    def demoras(self):
        return os.path.join(self.pem, "2026-12", "Demoras del PEM.csv")

    def just(self, *f):
        return os.path.join(self.pem, "Justificantes", "65200_12345678", *f)


class PruebasDemoraPEM(Base):
    def test_demora_del_pem_queda_con_cuenta_solicitud_y_error(self):
        r = rec_demorada(demora={"tipo": "pem", "observacion": ""})
        self.assertEqual(reportes.registrar_solicitud(self.c, "Danner Arias", r, ahora=AHORA), "Cierre")
        f = filas(self.demoras())
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["Solicitud"], f[0]["Cuenta RR"], f[0]["Error del PEM"]),
                         ("65200", "12345678", tiempos.DEMORA_PEM))
        self.assertEqual((f[0]["Red"], f[0]["Minutos"], f[0]["Límite"]), ("CLARO", "22,0", "15"))
        self.assertFalse(os.path.exists(os.path.join(self.pem, "Justificantes")), "sin justificante")

    def test_con_observacion_la_anota(self):
        r = rec_demorada(demora={"tipo": "pem", "observacion": "Me equivoqué de interfaz"})
        reportes.registrar_solicitud(self.c, "Danner Arias", r, ahora=AHORA)
        self.assertEqual(filas(self.demoras())[0]["Error del PEM"], "Me equivoqué de interfaz")

    def test_correccion_no_repite(self):
        r = rec_demorada(demora={"tipo": "pem"})
        reportes.registrar_solicitud(self.c, "Danner Arias", r, ahora=AHORA)
        r["resultado"] = "No exitosa"
        self.assertEqual(reportes.registrar_solicitud(self.c, "Danner Arias", r, ahora=AHORA), "Corrección")
        self.assertEqual(len(filas(self.demoras())), 1)

    def test_en_tiempo_no_registra(self):
        r = rec_demorada(minutos=10, demora=None)
        reportes.registrar_solicitud(self.c, "Danner Arias", r, ahora=AHORA)
        self.assertFalse(os.path.exists(self.demoras()))
        self.assertFalse(os.path.exists(os.path.join(self.pem, "Justificantes")))

    def test_leer_lo_une(self):
        reportes.registrar_solicitud(self.c, "Danner Arias", rec_demorada(demora={"tipo": "pem"}), ahora=AHORA)
        self.assertEqual(len(reportes.leer(self.c, "demoras_pem", AHORA)), 1)


class PruebasJustificantes(Base):
    def test_fotos_en_su_carpeta_con_justificante(self):
        d = tempfile.mkdtemp()
        fotos = []
        for n in (1, 2):
            fotos.append(os.path.join(d, "f%d.PNG" % n))
            with open(fotos[-1], "wb") as f:
                f.write(b"foto%d" % n)
        r = rec_demorada(demora={"tipo": "fotos", "observacion": "OLT sin gestión", "fotos": fotos})
        reportes.registrar_solicitud(self.c, "Danner Arias", r, ahora=AHORA)
        self.assertEqual(sorted(os.listdir(self.just())), ["Justificante.txt", "foto_1.png", "foto_2.png"])
        with open(self.just("foto_2.png"), "rb") as f:
            self.assertEqual(f.read(), b"foto2")
        with open(self.just("Justificante.txt"), encoding="utf-8") as f:
            t = f.read()
        for s in ("Solicitud: 65200", "Cuenta RR: 12345678", "Red: CLARO (límite 15 min)", "OLT sin gestión",
                  "Fotos: 2", "Minutos: 22,0"):
            self.assertIn(s, t)
        self.assertFalse(os.path.exists(self.demoras()), "no es demora del PEM")

    def test_neutra_con_observacion(self):
        r = rec_demorada(red="ATP", minutos=40, demora={"tipo": "observacion", "observacion": "Técnico sin acceso"})
        reportes.registrar_solicitud(self.c, "Danner Arias", r, ahora=AHORA)
        self.assertEqual(os.listdir(self.just()), ["Justificante.txt"])
        with open(self.just("Justificante.txt"), encoding="utf-8") as f:
            self.assertIn("Red: ATP (límite 30 min)", f.read())

    def test_sin_carpeta_queda_pendiente_y_se_reintenta(self):
        r = rec_demorada(demora={"tipo": "observacion", "observacion": "Sin energía en el nodo"})
        reportes.registrar_solicitud("", "Danner Arias", r, ahora=AHORA)
        self.assertEqual(len(cola._leer("justificantes_pendientes.json", [])), 1)
        reportes.guardar_justificante(self.c, None)
        self.assertTrue(os.path.isfile(self.just("Justificante.txt")))
        self.assertEqual(cola._leer("justificantes_pendientes.json", []), [])

    def test_no_molesta_a_los_reportes(self):
        reportes.registrar_solicitud(self.c, "Danner Arias",
                                     rec_demorada(demora={"tipo": "observacion", "observacion": "x" * 12}), ahora=AHORA)
        self.assertEqual(len(reportes.leer(self.c, "solicitudes", AHORA)), 1)
        self.assertIn("Danner Arias", reportes.resumen_dia(self.c, AHORA))


if __name__ == "__main__":
    unittest.main()
