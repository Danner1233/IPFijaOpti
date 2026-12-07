# -*- coding: utf-8 -*-
"""Fallas del ACS (MAC/serial no encontrada, ONT mal aprovisionada) con RR / REGIONAL / ALIADO, y plantillas
guardadas por resultado en la carpeta del PEM."""
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_acs_"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "tests"))
from hac_zac import plantilla as P, reportes  # noqa: E402
from test_fallo_copiar import SOLICITUD  # noqa: E402

DATOS = "RR: 64767642\nREGIONAL: Occidente\nALIADO: CONECTAR"


def funciones_script():
    """Las funciones del script de SecureCRT (py2.7/py3) sin cargar todo el script."""
    with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
        src = f.read()
    ns = {"re": re}
    i = src.index("def solo_ascii")
    j = src.index("\n\n\n", src.index("return t.encode"))
    exec(src[i:j], ns)
    k = src.index("# Fallas del aplicativo ACS")
    exec(src[k:src.index("def consultar_portal")], ns)
    return ns


class PruebasScript(unittest.TestCase):
    def setUp(self):
        self.s = funciones_script()

    def test_no_encontrada(self):
        self.assertEqual(self.s["falla_acs"](self.s["ACS_NO_ENCONTRADA"], SOLICITUD),
                         "NO SE PUDO SACAR DATOS DEL CLIENTE MAC O SERIAL NO ENCONTRADA\n\n" + DATOS)

    def test_mal_aprovisionada(self):
        self.assertEqual(self.s["falla_acs"](self.s["ACS_MAL_APROVISIONADA"], SOLICITUD),
                         "ONT MAL APROVISIONADA, no se cuenta con los datos al cliente\n\n" + DATOS)

    def test_mismos_textos_que_la_ventana(self):
        self.assertEqual((self.s["ACS_NO_ENCONTRADA"], self.s["ACS_MAL_APROVISIONADA"]),
                         (P.ACS_NO_ENCONTRADA, P.ACS_MAL_APROVISIONADA))
        self.assertEqual(self.s["datos_reporte_sol"](SOLICITUD), P.datos_reporte(SOLICITUD))

    def test_el_script_usa_los_mensajes(self):
        with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertRegex(src, r"except PortalNoEncontrado:\n +raise ProcesoError\(falla_acs\(ACS_NO_ENCONTRADA")
        self.assertIn("raise ProcesoError(falla_acs(ACS_MAL_APROVISIONADA, txt_sol))", src)
        with open(os.path.join(RAIZ, "portal_csr.py"), encoding="utf-8") as f:
            self.assertIn('codigo="no_encontrado"', f.read())


class PruebasVentana(unittest.TestCase):
    def test_copiar_con_motivo(self):
        err = P.ACS_NO_ENCONTRADA + "\n\n" + DATOS
        self.assertEqual(P.motivo_acs(err), P.ACS_NO_ENCONTRADA)
        # lo que se copia: la observacion (no el titulo) + RR / REGIONAL / ALIADO
        self.assertEqual(P.reporte_falla(SOLICITUD, err), P.OBS_SERIAL + "\n\n" + DATOS)
        self.assertEqual(P.reporte_falla(SOLICITUD, err, es_mac=True), P.OBS_MAC + "\n\n" + DATOS)
        self.assertEqual(P.reporte_falla(SOLICITUD, P.ACS_MAL_APROVISIONADA),
                         P.OBS_SIN_CLIENTE + "\n\n" + DATOS)

    def test_otra_falla_solo_los_datos(self):
        self.assertEqual(P.motivo_acs("No se pudo identificar la IP del Capa 3"), "")
        self.assertEqual(P.reporte_falla(SOLICITUD, "No se pudo identificar la IP del Capa 3"), DATOS)


class PruebasIPFijaGeneral(unittest.TestCase):
    def setUp(self):
        self.jonatan = tempfile.mkdtemp()                      # DOCUMENTACIONES_IPFIJA
        self.c = os.path.join(self.jonatan, "AUTOMATISMO 2026")  # carpeta del equipo
        os.makedirs(self.c)
        self.rec = {"id": "65164", "rr": "2637758", "resultado": "Exitosa", "preview": "PLANTILLA\nIP: 1.2.3.4\n",
                    "documentada_en": "2026-11-20T10:00:00"}

    def general(self, *f):
        return os.path.join(self.jonatan, "IP FIJA GENERAL", *f)

    def test_exitosa_directo_sin_subcarpetas(self):
        r = reportes.guardar_plantilla(self.c, "Danner Arias", self.rec)
        self.assertEqual(r, self.general("65164_2637758 - Danner Arias.txt"))
        self.assertEqual(os.listdir(self.general()), ["65164_2637758 - Danner Arias.txt"])
        with open(r, encoding="utf-8-sig") as f:
            self.assertEqual(f.read(), "PLANTILLA\nIP: 1.2.3.4\n")
        self.assertEqual(sorted(os.listdir(self.c)), [], "nada en la carpeta del equipo (ni SOLICITUDES)")

    def test_todos_los_pem_en_la_misma(self):
        reportes.guardar_plantilla(self.c, "Danner Arias", self.rec)
        reportes.guardar_plantilla(self.c, "Juan Gutierrez", dict(self.rec, id="65170", rr="111"))
        self.assertEqual(sorted(os.listdir(self.general())), ["65164_2637758 - Danner Arias.txt",
                                                              "65170_111 - Juan Gutierrez.txt"])

    def test_no_exitosa_y_escalamiento_no_se_guardan(self):
        for est in ("No exitosa", "Escalamiento"):
            self.assertIsNone(reportes.guardar_plantilla(self.c, "Danner Arias", dict(self.rec, resultado=est)))
        self.assertFalse(os.path.exists(self.general()))

    def test_si_deja_de_ser_exitosa_se_quita(self):
        reportes.guardar_plantilla(self.c, "Danner Arias", self.rec)
        reportes.guardar_plantilla(self.c, "Danner Arias", dict(self.rec, resultado="Escalamiento"))
        self.assertEqual(os.listdir(self.general()), [])

    def test_sin_la_carpeta_de_jonatan_no_inventa(self):
        self.assertIsNone(reportes.guardar_plantilla(os.path.join(self.jonatan, "no", "existe"), "D", self.rec))
        self.assertIsNone(reportes.guardar_plantilla("", "D", self.rec))

    def test_no_confunde_los_reportes(self):
        reportes.guardar_plantilla(self.c, "Danner Arias", self.rec)
        self.assertEqual(reportes.leer(self.c, "solicitudes", datetime(2026, 11, 20)), [])


if __name__ == "__main__":
    unittest.main()
