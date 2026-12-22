# -*- coding: utf-8 -*-
"""Al cerrar el A9K el ssh al Capa 3 no se puede perder (se quedaba en el prompt del jump host)."""
import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
    SRC = f.read()
PROMPT = "[usuario@salto ~]$"


class Pantalla:
    """Jump host simulado con reloj propio: mientras el A9K se cierra se traga lo que se escriba."""
    Columns, CurrentRow = 80, 1

    def __init__(self, cierre=0.0, colgado=False, en_a9k=True, tras_clave="<CAPA3-DEMO>", pierde=0):
        self.t, self.cierre, self.colgado, self.tras_clave, self.pierde = 0.0, cierre, colgado, tras_clave, pierde
        self.linea = "A9K#" if en_a9k else PROMPT
        self.eventos, self.enviado, self.lista = [], [], not en_a9k

    def _avanza(self, hasta):
        self.t = hasta

    def Send(self, x):
        self.enviado.append(x)
        if x == "exit\r":
            self.eventos.append((self.t + self.cierre, "Connection to a9k closed.", PROMPT))
        elif x.startswith("ssh "):
            if any(l == PROMPT for _, _, l in self.eventos) or self.pierde:
                self.pierde = max(0, self.pierde - 1)
                return                                                   # se pierde
            self.linea = ""
            if not self.colgado:
                self.eventos.append((self.t + 1, "Enter password:", "Enter password:"))
        elif x == "CLAVE\r":
            self.eventos.append((self.t + 1, self.tras_clave, self.tras_clave))

    def pasar(self, s):
        fin = self.t + s
        for e in [e for e in self.eventos if e[0] <= fin]:
            self.linea = e[2]
            self.eventos.remove(e)
        self.t = fin

    def WaitForStrings(self, textos, s):
        fin = self.t + s
        for e in sorted(self.eventos):
            if e[0] <= fin:
                self.eventos.remove(e)
                self.t, self.linea = e[0], e[2]
                for i, x in enumerate(textos, 1):
                    if x in e[1]:
                        return i
        self.t = fin
        return 0

    def ReadString(self, *a):
        return ""

    def Get(self, *a):
        return self.linea


def script(pantalla):
    class crt:
        Screen = pantalla

        @staticmethod
        def Sleep(ms):
            pantalla.pasar(ms / 1000.0)

    class UI:
        avisos = []

        @classmethod
        def log(cls, m, n="info"):
            cls.avisos.append(m)

    class LoginError(Exception):
        def __init__(self, m, de_red=False):
            Exception.__init__(self, m)
            self.de_red = de_red

    ns = {"crt": crt, "UI": UI, "LoginError": LoginError, "USUARIO": "u", "CLAVE": "CLAVE",
          "cargar_credenciales": lambda: None, "JUMP_PROMPT": [PROMPT]}
    for a, b in (("ESPERA_ECO_S = ", "def enviar_y_leer("), ("def salir_a9k():", "def obtener_interfaz("),
                 ("def _linea_actual():", "MANTENER_VIVA_S = ")):
        exec(SRC[SRC.index(a):SRC.index(b)], ns)
    return ns


class SalidaA9K(unittest.TestCase):
    def ssh(self, p):
        return [x for x in p.enviado if x.startswith("ssh ")]

    def test_a9k_lento_en_cerrar(self):
        for cierre in (0.2, 3, 8, 15):
            p = Pantalla(cierre)
            ns = script(p)
            ns["salir_a9k"]()
            ns["login_capa3"]("192.0.2.1")
            self.assertEqual(p.linea, "<CAPA3-DEMO>")
            self.assertEqual(self.ssh(p), ["ssh u@192.0.2.1\r"])
            self.assertEqual(p.enviado[:2], ["exit\r", "\r"])            # dos Enter

    def test_si_se_pierde_se_escribe_otra_vez(self):
        p = Pantalla(en_a9k=False, pierde=1)
        script(p)["login_capa3"]("192.0.2.1")
        self.assertEqual(p.linea, "<CAPA3-DEMO>")
        self.assertEqual(len(self.ssh(p)), 2)

    def test_equipo_que_no_contesta_no_se_repite(self):
        p = Pantalla(en_a9k=False, colgado=True)
        with self.assertRaises(Exception) as e:
            script(p)["login_capa3"]("192.0.2.1")
        self.assertEqual(len(self.ssh(p)), 1)
        self.assertIn("no llego a pedir la clave", str(e.exception))

    def test_dice_en_que_quedo_despues_de_la_clave(self):
        p = Pantalla(en_a9k=False, tras_clave="Change now? [Y/N]:")
        with self.assertRaises(Exception) as e:
            script(p)["login_capa3"]("192.0.2.1")
        self.assertIn("la clave ya se envio", str(e.exception))
        self.assertIn("Change now?", str(e.exception))
        self.assertEqual(p.enviado.count("CLAVE\r"), 1)


if __name__ == "__main__":
    unittest.main()
