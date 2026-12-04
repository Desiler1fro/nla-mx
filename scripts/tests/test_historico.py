"""
Pruebas de scripts/historico/ (F3): los scripts movidos arrancan desde cualquier directorio actual y
T0 sigue encontrando piloto_m1_v2 en scripts/. Solo --help, sin servicio y sin escribir archivos.

Uso:
    python3 -m unittest discover -s scripts/tests -v
"""

import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HISTORICO = os.path.join(SCRIPTS, "historico")


class Historico(unittest.TestCase):
    def ayuda(self, script, cwd):
        return subprocess.run([sys.executable, "-I", "-B", os.path.join(HISTORICO, script), "--help"], cwd=cwd,
                              capture_output=True, text=True, timeout=60)

    def test_help_desde_otro_directorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            for script in ("piloto_m1.py", "prueba_capa_t0.py"):
                with self.subTest(script=script):
                    r = self.ayuda(script, tmp)
                    self.assertEqual(r.returncode, 0, r.stderr)
                    self.assertIn("usage:", r.stdout)
                    self.assertEqual(os.listdir(tmp), [])

    def test_ya_no_estan_en_scripts_y_los_que_importa_v3_si(self):
        for script in ("piloto_m1.py", "prueba_capa_t0.py"):
            self.assertFalse(os.path.exists(os.path.join(SCRIPTS, script)))
            self.assertTrue(os.path.isfile(os.path.join(HISTORICO, script)))
        for script in ("piloto_m1_v2.py", "prueba_t2_chat.py"):
            self.assertTrue(os.path.isfile(os.path.join(SCRIPTS, script)))
        self.assertTrue(os.path.isfile(os.path.join(HISTORICO, "README.md")))


if __name__ == "__main__":
    unittest.main()
