# -*- coding: utf-8 -*-
"""Pagina de SharePoint en blanco y «Failed to fetch»: el lector se salta el service worker sin cerrar la sesion."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import navegador  # noqa: E402
import sp_lector  # noqa: E402


class ServiceWorker(unittest.TestCase):
    def test_se_salta_antes_de_abrir_la_lista(self):
        d = mock.Mock()
        with mock.patch.object(navegador, "abrir_navegador", return_value=d):
            sp_lector.abrir()
        nombres = [c[0] for c in d.method_calls]
        self.assertLess(nombres.index("execute_cdp_cmd"), nombres.index("get"))
        llamadas = {c.args[0]: c.args[1] for c in d.execute_cdp_cmd.call_args_list}
        self.assertEqual(llamadas["Network.setBypassServiceWorker"], {"bypass": True})
        self.assertNotIn("cookies", llamadas["Storage.clearDataForOrigin"]["storageTypes"])

    def test_si_el_navegador_no_lo_permite_sigue(self):
        d = mock.Mock()
        d.execute_cdp_cmd.side_effect = RuntimeError("unknown command")
        with mock.patch.object(sp_lector._LOG, "warning"):
            self.assertFalse(sp_lector.sin_service_worker(d))


if __name__ == "__main__":
    unittest.main()
