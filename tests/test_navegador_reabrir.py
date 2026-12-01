# -*- coding: utf-8 -*-
"""Si Chrome se cierra o se cae, los lectores lo vuelven a abrir (antes repetian 'invalid session id' cada 6 s
para siempre), y el buscador de Outlook espera la pantalla de carga antes del clic."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("HAC_ZAC_DATOS", tempfile.mkdtemp(prefix="hz_nav_"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import navegador  # noqa: E402


class InvalidSessionIdException(Exception):
    pass


class PruebasSesionMuerta(unittest.TestCase):
    def test_reconoce_navegador_cerrado(self):
        self.assertTrue(navegador.sesion_muerta(InvalidSessionIdException("x")))
        for t in ("Message: invalid session id", "invalid session id: session deleted as the browser has closed "
                  "the connection", "no such window: target window already closed", "chrome not reachable",
                  "HTTPConnectionPool(host='localhost', port=1): Max retries exceeded"):
            self.assertTrue(navegador.sesion_muerta(Exception(t)), t)

    def test_otros_errores_no(self):
        for t in ("element click intercepted", "timeout", "stale element reference", "412 Precondition Failed"):
            self.assertFalse(navegador.sesion_muerta(Exception(t)), t)

    def test_cerrar_sin_error(self):
        class D:
            def quit(self):
                raise RuntimeError("ya estaba cerrado")
        navegador.cerrar_sin_error(D())


class PruebasLectores(unittest.TestCase):
    def fuente(self, nombre):
        with open(os.path.join(RAIZ, nombre), encoding="utf-8") as f:
            return f.read()

    def test_los_dos_lectores_reabren(self):
        for n in ("sp_lector.py", "correo_lector.py"):
            s = self.fuente(n)
            self.assertIn("if sesion_muerta(e):", s, n)
            self.assertIn("d = iniciar()", s, n)

    def test_busqueda_no_se_traga_el_cierre(self):
        s = self.fuente("correo_lector.py")
        i = s.index("_buscar_rr(driver, rr)\n        except Exception as e:")
        self.assertIn("raise", s[i:i + 300])


class PruebasClicOutlook(unittest.TestCase):
    def test_tapado_por_la_carga_usa_javascript(self):
        import correo_lector

        class Caja:
            def click(self):
                raise Exception("element click intercepted: Other element would receive the click: "
                                "<div id=\"loadingScreen\">")

        class Driver:
            def __init__(self):
                self.js = []

            def execute_script(self, js, *a):
                self.js.append(js)
                return False                       # la pantalla de carga ya no esta

        d = Driver()
        correo_lector._clic_caja(d, Caja())
        self.assertTrue(any("focus" in j for j in d.js))

    def test_otro_error_se_reporta(self):
        import correo_lector

        class Caja:
            def click(self):
                raise Exception("stale element reference")

        class Driver:
            def execute_script(self, js, *a):
                return False
        with self.assertRaises(Exception):
            correo_lector._clic_caja(Driver(), Caja())


if __name__ == "__main__":
    unittest.main()
