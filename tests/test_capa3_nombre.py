# -*- coding: utf-8 -*-
"""El Capa 3 a mano acepta la IP o el nombre del equipo, y se vuelve a pedir si no contesta."""
import os
import re
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
    SRC = f.read()


def cargar(respuestas):
    class UI:
        avisos = []

        @classmethod
        def preguntar_texto(cls, msg, aviso=None):
            cls.avisos.append(aviso)
            return respuestas.pop(0)
    ns = {"re": re, "UI": UI}
    exec(SRC[SRC.index("def ip_valida("):SRC.index("def cargar_historial(")], ns)
    exec(SRC[SRC.index("def equipo_valido("):SRC.index("def salir_a9k(")], ns)
    return ns


class Capa3Nombre(unittest.TestCase):
    def test_acepta_ip_y_nombres(self):
        v = cargar([])["equipo_valido"]
        for x in ("192.0.2.10", "THBHPATIOBONITO", "thbh-patio_bonito.2", "9KDEMO"):
            self.assertTrue(v(x), x)

    def test_no_acepta_ip_mala_ni_comandos(self):
        v = cargar([])["equipo_valido"]
        for x in ("", None, "192.0.2", "192.0.2.300", "UNO DOS", "A;exit", "A|B", "$(x)", "-oProxy=x", "A\nB", "A\n",
                  u"PE\u00d1A"):
            self.assertFalse(v(x), x)

    def test_vuelve_a_preguntar_y_limpia_el_prompt(self):
        ns = cargar(["PATIO BONITO", " <THBHPATIOBONITO> "])
        self.assertEqual(ns["pedir_capa3_manual"]("falla"), "THBHPATIOBONITO")
        self.assertIn("sin espacios", ns["UI"].avisos[1])
        self.assertIsNone(cargar([None])["pedir_capa3_manual"]("falla"))

    def entrar(self, a9k_ok, fallas, respuestas, de_red=True):
        class LoginError(Exception):
            pass
        usados = []

        def login(x):
            usados.append(x)
            if x in fallas:
                e = LoginError("no contesta")
                e.de_red = de_red
                raise e
        ns = {"LoginError": LoginError, "login_capa3": login, "volver_al_jump_host": lambda: None,
              "pedir_capa3_manual": lambda e: respuestas.pop(0), "RES": {}}
        i = SRC.index("    while True:\n        try:\n            login_capa3(ip_capa3)")
        cuerpo = SRC[i:SRC.index("    # 6. PROCESO ORIGINAL", i)]
        exec("def f(ip_capa3, a9k_ok):\n" + cuerpo, ns)
        ns["f"]("MALO", a9k_ok)
        return usados, ns["RES"], LoginError

    def test_nombre_mal_escrito_se_pide_otra_vez(self):
        usados, res, _ = self.entrar(False, ["MALO"], ["THBHPATIOBONITO"])
        self.assertEqual(usados, ["MALO", "THBHPATIOBONITO"])
        self.assertEqual(res["capa3"], "THBHPATIOBONITO")

    def test_si_vino_del_a9k_o_es_la_clave_no_insiste(self):
        with self.assertRaises(Exception):
            self.entrar(True, ["MALO"], [])
        with self.assertRaisesRegex(Exception, "no contesta"):
            self.entrar(False, ["MALO"], ["OTRO"], de_red=False)


if __name__ == "__main__":
    unittest.main()
