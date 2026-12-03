"""Os executáveis do pacote (iniciadores em Go) batem com o SHA256SUMS e têm como ser recompilados."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_build():
    spec = importlib.util.spec_from_file_location('launchers_build', ROOT / 'corporate_source' / 'build.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Launchers(unittest.TestCase):
    def test_the_executables_match_the_recorded_checksums(self):
        # Se a TI recompilar os iniciadores, `python corporate_source/build.py` regrava o SHA256SUMS junto.
        self.assertEqual(load_build().check(), [])

    def test_every_executable_has_a_source_to_rebuild_it_from(self):
        build = load_build()
        self.assertTrue((ROOT / 'corporate_source' / 'go.mod').is_file())
        for name, package, _ in build.BUILDS:
            with self.subTest(executable=name):
                self.assertTrue((ROOT / 'corporate_source' / package / 'main.go').is_file())
        self.assertEqual({name for name, _, _ in build.BUILDS} | {target for _, target in build.COPIES},
                         {path.name for path in ROOT.glob('*.exe')})


if __name__ == '__main__':
    unittest.main()
