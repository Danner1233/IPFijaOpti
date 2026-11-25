# -*- coding: utf-8 -*-
"""Paso 2: el A9K se entra SIEMPRE con los algoritmos viejos (comando que funciona en la red)."""
import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(RAIZ, "SCRIPT_HAC_ZAC_UNIFICADO.py"), encoding="utf-8") as f:
    SRC = f.read()


class PruebasA9K(unittest.TestCase):
    def test_comando_por_defecto_exacto(self):
        ns = {"CAPA3_INICIAL": "A9KTRIARA2"}
        exec(SRC[SRC.index("SSH_A9K = ("):SRC.index("def login_a9k():")], ns)
        self.assertEqual(ns["comando_a9k"]("46356324"),
                         "OPENSSL_ENABLE_SHA1_SIGNATURES=1 ssh -o KexAlgorithms=+diffie-hellman-group1-sha1,"
                         "diffie-hellman-group14-sha1 -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa"
                         " -o Ciphers=+aes128-cbc,3des-cbc 46356324@A9KTRIARA2")

    def test_login_a9k_lo_usa_con_el_usuario_de_ajustes(self):
        i = SRC.index("def login_a9k():")
        self.assertIn("ssh_login(CAPA3_INICIAL, [\"#\"], comando=comando_a9k(USUARIO))", SRC[i:i + 400])

    def test_sin_usuario_fijo_en_el_codigo(self):
        for u in ("46356324", "46347705"):
            self.assertNotIn(u, SRC)

    def test_falla_rapido_y_no_se_queda_en_el_bgp(self):
        self.assertIn('"Unable to negotiate"', SRC)
        self.assertIn("prompt_a9k_completo, 90", SRC)


if __name__ == "__main__":
    unittest.main()
