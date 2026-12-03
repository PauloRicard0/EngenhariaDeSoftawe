"""A versão do pacote mora só em release.json; o restante do código a lê de lá."""
import json
import re
import unittest
from pathlib import Path

import network_diagnostics
import storage
import update_center

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'vendor', 'dados', '__pycache__', 'node_modules', 'corporate_source', 'tests'}


class Release(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / 'release.json').read_text(encoding='utf-8'))

    def test_the_manifest_is_valid_for_the_update_center(self):
        # release() confere formato, protocolo e se o esquema declarado é o do código (storage.SCHEMA_VERSION).
        self.assertEqual(update_center.release(ROOT), self.manifest)
        self.assertRegex(self.manifest['version'], r'^\d+\.\d+\.\d+$')
        self.assertEqual(self.manifest['schema'], storage.SCHEMA_VERSION)

    def test_the_readers_return_the_manifest_version(self):
        self.assertEqual(update_center.packaged_version(), self.manifest['version'])
        self.assertEqual(network_diagnostics.packaged_version(), self.manifest['version'])

    def test_no_module_repeats_the_version_number(self):
        version = re.escape(self.manifest['version'])
        pattern = re.compile(rf'(?<![\d.]){version}(?![\d]|\.\d)')
        repeated = [str(path.relative_to(ROOT)) for path in ROOT.rglob('*.py')
                    if not SKIP & set(path.relative_to(ROOT).parts) and pattern.search(path.read_text(encoding='utf-8'))]
        self.assertEqual(repeated, [], 'Leia a versão de release.json (update_center.packaged_version), não a copie para o código.')


if __name__ == '__main__':
    unittest.main()
