import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


DEMO = Path(__file__).resolve().parents[1] / "demo.py"


class DemoOfflineTests(unittest.TestCase):
    def test_cli_isolada_e_repetivel(self):
        with tempfile.TemporaryDirectory() as pasta:
            local = Path(pasta) / "clinica.db"
            local.write_bytes(b"arquivo de controle")
            for tentativa in (1, 2):
                with self.subTest(tentativa=tentativa):
                    resultado = subprocess.run(
                        [sys.executable, "-E", "-S", "-B", "-X", "utf8", str(DEMO)],
                        cwd=pasta,
                        capture_output=True,
                        encoding="utf-8",
                        timeout=15,
                    )
                    self.assertEqual(resultado.returncode, 0, resultado.stderr)
                    linhas = resultado.stdout.splitlines()
                    antes = next(l for l in linhas if l.startswith("Antes (10 livres)"))
                    depois = next(l for l in linhas if l.startswith("Depois (9 livres)"))
                    self.assertIn("10:00", antes)
                    self.assertNotIn("10:00", depois)
                    self.assertIn("08:00", depois)
                    self.assertIn("17:00", depois)
                    self.assertIn("Agendamento confirmado.", resultado.stdout)
                    self.assertIn("Esse horário acabou de ser ocupado.", resultado.stdout)
                    self.assertIn("Reserva mantida para Ana e Luna às 10:00.", resultado.stdout)
                    self.assertEqual(local.read_bytes(), b"arquivo de controle")
                    self.assertEqual(list(Path(pasta).iterdir()), [local])


if __name__ == "__main__":
    unittest.main()
